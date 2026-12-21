// In-App Animated Video Export Modal (.mp4, .webp, .gif, .webm, .zip PNG sequence).
// Probes Desktop FFmpeg capabilities via probeVideoExportCapabilities() and shows an honest
// encoder badge (Desktop FFmpeg BT.709 vs Built-in Encoder). Zero native <select> elements!
import { AlertTriangle, CheckCircle2, Cpu, Download, Film, Loader2, ShieldCheck, Sparkles, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { creditsInUse } from "../audit/presentation";
import { downloadBlob, env, type MotionExportCapabilities } from "../bridge/platform";
import { validateMotionLocal } from "../motion/evaluator";
import { exportMotionVideo, probeVideoExportCapabilities } from "../motion/exporter";
import { generateMotionRecipe } from "../motion/recipes";
import {
  MOTION_PRESETS,
  MOTION_PRESET_LIST,
  type ExportProgress,
  type ExportVideoFormat,
  type MotionPreset,
  type VideoExportConfig,
} from "../motion/types";
import { mediaFor } from "../state/actions";
import { docStore, studio, toast, useDoc, useStudio } from "../state/studio";
import { Picker, type PickerOption } from "./Picker";

const FORMAT_OPTIONS: { id: ExportVideoFormat; label: string; ext: string; defaultFps: 15 | 24 | 30 | 60; desc: string }[] = [
  { id: "mp4", label: "MP4", ext: ".mp4", defaultFps: 30, desc: "H.264 video for X/Twitter, Journals, Keynote & PowerPoint" },
  { id: "webp", label: "WebP", ext: ".webp", defaultFps: 15, desc: "Crisp animated vector WebP for GitHub README & web" },
  { id: "gif", label: "GIF", ext: ".gif", defaultFps: 15, desc: "Universal 256-color dithered GIF89a (works everywhere)" },
  { id: "webm", label: "WebM", ext: ".webm", defaultFps: 30, desc: "VP9 web video with small file size" },
  { id: "png-zip", label: "PNG ZIP", ext: ".zip", defaultFps: 30, desc: "Lossless numbered PNG sequence + encode_mp4.sh + ATTRIBUTION.md" },
];

const FPS_CHOICES: (15 | 24 | 30 | 60)[] = [15, 24, 30, 60];
const QUALITY_CHOICES: { id: VideoExportConfig["quality"]; label: string; desc: string }[] = [
  { id: "draft", label: "Draft", desc: "Fast 1× render" },
  { id: "publication", label: "Publication", desc: "2× supersampled crisp edges" },
  { id: "master", label: "Master", desc: "Highest bitrate 2× supersampled" },
];

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MB`;
}

function backendLabel(backend: ExportProgress["backend"]): string {
  switch (backend) {
    case "desktop-ffmpeg":
      return "Desktop FFmpeg (BT.709)";
    case "webcodecs-mp4":
      return "Built-in Hardware Encoder (WebCodecs MP4)";
    case "webcodecs-webm":
      return "Built-in Hardware Encoder (WebCodecs WebM)";
    case "mediarecorder":
      return "Built-in Encoder (MediaRecorder)";
    case "pure-webp":
      return "Built-in Encoder (Animated WebP)";
    case "pure-gif":
      return "Built-in Encoder (GIF89a)";
    case "png-zip":
      return "Built-in Lossless PNG Sequence (ZIP)";
  }
}

export function MotionExportDialog() {
  const open = useStudio((s) => s.motionExportOpen);
  const renderStyle = useStudio((s) => s.renderStyle);
  const snap = useDoc();
  const doc = snap.doc;

  const [caps, setCaps] = useState<MotionExportCapabilities | null>(null);
  const [probing, setProbing] = useState(false);
  const [format, setFormat] = useState<ExportVideoFormat>("mp4");
  const [preset, setPreset] = useState<MotionPreset>(doc.motion?.preset ?? "tweet-16x9");
  const [fps, setFps] = useState<15 | 24 | 30 | 60>(30);
  const [quality, setQuality] = useState<VideoExportConfig["quality"]>("publication");
  const [includeCreditSlate, setIncludeCreditSlate] = useState(true);

  const [exporting, setExporting] = useState(false);
  const [progress, setProgress] = useState<ExportProgress | null>(null);
  const [result, setResult] = useState<{
    savedPath: string | null;
    byteLen: number;
    backend: ExportProgress["backend"];
    attributionFile?: string;
    attributionMarkdown?: string;
  } | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  // Sync defaults and probe native FFmpeg capabilities ONCE when dialog opens (never reset mid-export!)
  useEffect(() => {
    if (!open) return;
    setResult(null);
    setErrorMsg(null);
    setProgress(null);
    const curPreset = docStore.doc.motion?.preset;
    if (curPreset) {
      setPreset(curPreset);
    }
    let cancelled = false;
    setProbing(true);
    void probeVideoExportCapabilities()
      .then((c) => {
        if (!cancelled) setCaps(c);
      })
      .catch(() => {
        if (!cancelled) setCaps(null);
      })
      .finally(() => {
        if (!cancelled) setProbing(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open]);

  // Escape closes cleanly when not actively encoding
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !exporting && !document.querySelector('[data-picker-open="true"]')) {
        e.preventDefault();
        e.stopPropagation();
        studio.set({ motionExportOpen: false });
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [open, exporting]);

  const presetOptions = useMemo<PickerOption<MotionPreset>[]>(
    () =>
      MOTION_PRESET_LIST.map((spec) => ({
        value: spec.preset,
        label: spec.label,
        badge: `${spec.widthPx}×${spec.heightPx}`,
        subtitle: `${spec.fps} fps default · ${spec.defaultBackdrop} backdrop`,
      })),
    [],
  );

  const credits = useMemo(() => creditsInUse(doc), [doc]);
  const requiresAttribution = useMemo(
    () =>
      credits.some(
        (c) => c.spdx !== "CC0-1.0" && c.spdx !== "PDM-1.0" && c.spdx !== "US-Gov-PD",
      ),
    [credits],
  );
  const validation = useMemo(() => (doc.motion ? validateMotionLocal(doc) : null), [doc]);
  const blockingErrors = useMemo(
    () => (validation?.issues ?? []).filter((iss) => iss.severity === "error"),
    [validation],
  );
  const warnings = useMemo(
    () => (validation?.issues ?? []).filter((iss) => iss.severity !== "error"),
    [validation],
  );

  if (!open) return null;

  const spec = MOTION_PRESETS[preset];
  const durationS = doc.motion?.durationS ?? spec.defaultDurationS;
  const totalFrames = Math.max(1, Math.round(durationS * fps));
  const ffmpegForFormat =
    Boolean(caps?.ffmpegAvailable) &&
    ((format === "mp4" && caps?.encoders.h264) ||
      (format === "webp" && caps?.encoders.webp) ||
      (format === "gif" && caps?.encoders.gif) ||
      (format === "webm" && caps?.encoders.webm));

  const encoderBadgeText = probing
    ? "Probing encoder…"
    : format === "png-zip"
      ? "Built-in Lossless ZIP"
      : ffmpegForFormat
        ? "Desktop FFmpeg (BT.709)"
        : "Built-in Encoder";

  const closeDialog = () => {
    if (exporting) return;
    studio.set({ motionExportOpen: false });
  };

  const handleSelectFormat = (nextFmt: ExportVideoFormat) => {
    setFormat(nextFmt);
    const meta = FORMAT_OPTIONS.find((f) => f.id === nextFmt);
    if (meta) setFps(meta.defaultFps);
  };

  const handleExport = async () => {
    setExporting(true);
    setResult(null);
    setErrorMsg(null);
    const ctrl = new AbortController();
    abortRef.current = ctrl;

    try {
      let targetDoc = docStore.doc;
      if (!targetDoc.motion) {
        const generated = generateMotionRecipe(targetDoc, "pathway", { preset });
        const committed = docStore.commit([{ op: "motion", motion: generated }], "Auto-Animate for Export");
        if (committed.ok) {
          targetDoc = docStore.doc;
        } else {
          targetDoc = { ...targetDoc, motion: generated };
        }
      }

      const cfg: VideoExportConfig = {
        format,
        preset,
        fps,
        quality,
        includeCreditSlate: requiresAttribution ? true : includeCreditSlate,
      };

      const out = await exportMotionVideo(targetDoc, cfg, {
        mediaFor,
        renderStyle,
        onProgress: (p) => setProgress(p),
        signal: ctrl.signal,
      });

      if (ctrl.signal.aborted) {
        setErrorMsg("Export cancelled.");
      } else if (out.savedPath === null && out.byteLen === 0) {
        setErrorMsg("Save cancelled.");
      } else {
        setResult(out);
        toast(`Exported ${format.toUpperCase()} (${formatBytes(out.byteLen)}) via ${backendLabel(out.backend)}.`);
      }
    } catch (e) {
      if (ctrl.signal.aborted || (e as Error).name === "AbortError") {
        setErrorMsg("Export cancelled.");
      } else {
        const msg = (e as Error).message || String(e);
        setErrorMsg(msg);
        toast(`Video export failed: ${msg}`, "error");
      }
    } finally {
      abortRef.current = null;
      setExporting(false);
    }
  };

  const handleCancelExport = () => {
    abortRef.current?.abort();
  };

  const pct = Math.max(0, Math.min(100, Math.round(progress?.pct ?? 0)));

  return (
    <div className="curtain" onClick={closeDialog}>
      <div
        className="modal motion-export-dialog"
        role="dialog"
        aria-modal="true"
        aria-label="Export Animated Video"
        data-modal-open="true"
        data-testid="motion-export-dialog"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sheet-title">
          <Film size={16} />
          <h3>Export Animated Video</h3>
          <span
            className={`tag ${ffmpegForFormat ? "green" : ""}`}
            data-testid="motion-encoder-badge"
            title={caps?.ffmpegVersion ?? "Zero-dependency built-in deterministic encoder"}
          >
            <Cpu size={11} />
            {encoderBadgeText}
          </span>
          <button
            type="button"
            className="icon sm"
            aria-label="Close export dialog"
            disabled={exporting}
            onClick={closeDialog}
          >
            <X size={15} />
          </button>
        </div>

        <div className="modal-body scroll stack">
          {!doc.motion && (
            <div className="card motion-export-notice">
              <div className="row">
                <Sparkles size={14} className="green" />
                <span className="grow">
                  No timeline authored yet — exporting will auto-generate a deterministic <strong>Pathway Walkthrough</strong>.
                </span>
              </div>
            </div>
          )}

          {/* Format selector */}
          <div className="pb-group">
            <div className="pb-label-row">
              <span className="pb-label">Format</span>
              <small>{FORMAT_OPTIONS.find((f) => f.id === format)?.desc}</small>
            </div>
            <div className="segment" role="radiogroup" aria-label="Video export format" data-testid="export-format-segment">
              {FORMAT_OPTIONS.map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  role="radio"
                  aria-checked={format === opt.id}
                  data-testid={`export-format-${opt.id}`}
                  className={format === opt.id ? "active" : ""}
                  disabled={exporting}
                  onClick={() => handleSelectFormat(opt.id)}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          {/* Resolution / Aspect Preset Picker */}
          <div className="pb-group">
            <div className="pb-label-row">
              <span className="pb-label">Resolution &amp; Framing Preset</span>
              <span className="mono muted">
                {spec.widthPx}×{spec.heightPx} px
              </span>
            </div>
            <Picker
              ariaLabel="Export resolution preset"
              triggerTestId="export-preset-picker"
              value={preset}
              options={presetOptions}
              disabled={exporting}
              onChange={setPreset}
            />
          </div>

          {/* FPS + Quality split */}
          <div className="grid2">
            <div>
              <div className="pb-label-row">
                <span className="pb-label">Frame Rate</span>
                <span className="mono muted">{totalFrames} frames</span>
              </div>
              <div className="segment" role="radiogroup" aria-label="Frame rate" data-testid="export-fps-segment">
                {FPS_CHOICES.map((f) => (
                  <button
                    key={f}
                    type="button"
                    role="radio"
                    aria-checked={fps === f}
                    data-testid={`export-fps-${f}`}
                    className={fps === f ? "active" : ""}
                    disabled={exporting}
                    onClick={() => setFps(f)}
                  >
                    {f}
                  </button>
                ))}
              </div>
              <small className="motion-export-sub">{(1000 / fps).toFixed(1)} ms / frame</small>
            </div>

            <div>
              <div className="pb-label-row">
                <span className="pb-label">Quality</span>
                <span className="mono muted">{quality === "draft" ? "1×" : "2× SS"}</span>
              </div>
              <div className="segment" role="radiogroup" aria-label="Export quality" data-testid="export-quality-segment">
                {QUALITY_CHOICES.map((q) => (
                  <button
                    key={q.id}
                    type="button"
                    role="radio"
                    aria-checked={quality === q.id}
                    data-testid={`export-quality-${q.id}`}
                    className={quality === q.id ? "active" : ""}
                    disabled={exporting}
                    onClick={() => setQuality(q.id)}
                  >
                    {q.label}
                  </button>
                ))}
              </div>
              <small className="motion-export-sub">{QUALITY_CHOICES.find((q) => q.id === quality)?.desc}</small>
            </div>
          </div>

          {/* Credit Slate Toggle (full WCAG AA contrast when locked ON for CC-BY attribution!) */}
          <div className={`card ${requiresAttribution ? "motion-credit-locked-card" : ""}`}>
            {requiresAttribution ? (
              <div
                role="switch"
                aria-checked="true"
                aria-disabled="true"
                aria-label="End Credit and Attribution Slate (required and locked on)"
                data-testid="export-credit-slate-toggle"
                className="toggle-switch locked-toggle-row"
              >
                <div className="grow" style={{ minWidth: 0, paddingRight: 10 }}>
                  <div className="row" style={{ justifyContent: "flex-start", gap: 6 }}>
                    <strong>End Credit &amp; Attribution Slate</strong>
                    <span className="tag green" data-testid="export-credit-locked-badge">
                      Required · Locked ON
                    </span>
                  </div>
                  <small style={{ marginTop: 3 }}>
                    Mandatory for {credits.filter((c) => c.spdx !== "CC0-1.0" && c.spdx !== "PDM-1.0" && c.spdx !== "US-Gov-PD").length} CC-BY asset(s) · companion ATTRIBUTION.md included
                  </small>
                </div>
                <span className="switch-track locked-on" aria-hidden="true">
                  <i />
                </span>
              </div>
            ) : (
              <button
                type="button"
                role="switch"
                aria-checked={includeCreditSlate}
                data-testid="export-credit-slate-toggle"
                className="toggle-switch"
                disabled={exporting}
                onClick={() => setIncludeCreditSlate((v) => !v)}
              >
                <span className="grow" style={{ minWidth: 0, paddingRight: 10 }}>
                  <strong>End Credit &amp; Attribution Slate</strong>
                  <small>Appends FigSmith / Open BioSuite credit card on final beat</small>
                </span>
                <span className="switch-track">
                  <i />
                </span>
              </button>
            )}
          </div>

          {/* Summary & Optional Validation Notices */}
          <div className="motion-export-meta mono">
            <span>{durationS.toFixed(1)} s</span>
            <span>·</span>
            <span>{fps} fps</span>
            <span>·</span>
            <span>{totalFrames} exact frames</span>
            <span>·</span>
            <span>{doc.motion?.seamlessLoop ? "Seamless Loop" : "Play Once"}</span>
          </div>

          {env.isTauri && caps && !caps.ffmpegAvailable && format !== "png-zip" && (
            <small className="muted">
              Using built-in zero-dependency encoder. For hardware BT.709 H.264 in Desktop, install FFmpeg (<code>brew install ffmpeg</code>).
            </small>
          )}

          {blockingErrors.length > 0 && (
            <div className="card motion-export-errors" data-testid="motion-export-validation-errors">
              <div className="row" style={{ gap: 6, justifyContent: "flex-start" }}>
                <AlertTriangle size={13} className="danger" />
                <strong className="danger">
                  Export blocked ({blockingErrors.length} error{blockingErrors.length === 1 ? "" : "s"})
                </strong>
              </div>
              {blockingErrors.slice(0, 4).map((iss, i) => (
                <small key={i} className="danger">
                  • [{iss.code}] {iss.message}
                </small>
              ))}
            </div>
          )}

          {warnings.length > 0 && (
            <div className="card motion-export-issues">
              <div className="row" style={{ gap: 6, justifyContent: "flex-start" }}>
                <AlertTriangle size={13} className="amber" />
                <strong>{warnings.length} timeline notice(s)</strong>
              </div>
              {warnings.slice(0, 3).map((iss, i) => (
                <small key={i}>• {iss.message}</small>
              ))}
            </div>
          )}

          {/* Live Progress Bar */}
          {exporting && (
            <div className="card stack" style={{ gap: 8 }} data-testid="motion-export-progress">
              <div className="row">
                <span className="row" style={{ gap: 6 }}>
                  <Loader2 size={13} className="spin green" />
                  <strong style={{ textTransform: "capitalize" }}>{progress?.phase ?? "preparing"}…</strong>
                </span>
                <span className="mono muted">
                  {progress ? `${progress.frame} / ${progress.totalFrames} (${pct}%)` : "0%"}
                </span>
              </div>
              <div className="update-progress-track">
                <div className="update-progress-fill" style={{ width: `${pct}%` }} />
              </div>
              {progress && (
                <div className="row">
                  <small>{backendLabel(progress.backend)}</small>
                  {progress.etaSec !== null && <small className="mono">ETA {Math.ceil(progress.etaSec)}s</small>}
                </div>
              )}
            </div>
          )}

          {/* Completion Banner */}
          {result && !exporting && (
            <div className="card motion-export-done" data-testid="motion-export-complete">
              <div className="row" style={{ gap: 8, justifyContent: "flex-start" }}>
                <CheckCircle2 size={16} className="green" />
                <div className="grow" style={{ minWidth: 0 }}>
                  <strong className="truncate" style={{ display: "block" }}>
                    Export complete · {formatBytes(result.byteLen)}
                  </strong>
                  <small className="mono truncate">
                    {result.savedPath ?? `${doc.title}.${format === "png-zip" ? "zip" : format}`} · {backendLabel(result.backend)}
                  </small>
                  {result.attributionFile ? (
                    <small className="green">
                      <ShieldCheck size={11} style={{ display: "inline", marginRight: 4 }} />
                      Saved companion {result.attributionFile}
                    </small>
                  ) : result.attributionMarkdown ? (
                    <div className="row" style={{ marginTop: 6, justifyContent: "flex-start", gap: 8 }}>
                      <small className="amber">CC-BY credits ready:</small>
                      <button
                        type="button"
                        className="secondary xs"
                        data-testid="motion-export-download-attribution"
                        onClick={() => {
                          const blob = new Blob([result.attributionMarkdown!], { type: "text/markdown;charset=utf-8" });
                          const base = (result.savedPath ?? doc.title).replace(/\.[^.]+$/, "");
                          downloadBlob(blob, `${base}.ATTRIBUTION.md`);
                        }}
                      >
                        <Download size={11} />
                        Download ATTRIBUTION.md
                      </button>
                    </div>
                  ) : null}
                </div>
              </div>
            </div>
          )}

          {errorMsg && !exporting && (
            <small className="danger" data-testid="motion-export-error">
              {errorMsg}
            </small>
          )}
        </div>

        <div className="modal-footer">
          <small className="grow muted" data-testid="motion-export-footer-note">
            {ffmpegForFormat || format === "gif" || format === "webp" || format === "png-zip"
              ? "Frame-exact offline render · 0 dropped frames"
              : "Real-time browser capture · install FFmpeg in Desktop for frame-exact BT.709"}
          </small>
          {exporting ? (
            <button
              type="button"
              className="secondary sm"
              data-testid="motion-export-cancel-btn"
              onClick={handleCancelExport}
            >
              Cancel Export
            </button>
          ) : (
            <>
              <button type="button" className="secondary sm" onClick={closeDialog}>
                {result ? "Done" : "Close"}
              </button>
              <button
                type="button"
                className="primary sm"
                data-testid="motion-export-run-btn"
                disabled={blockingErrors.length > 0}
                onClick={() => void handleExport()}
              >
                <Film size={13} />
                {result ? "Export Again" : `Export ${FORMAT_OPTIONS.find((f) => f.id === format)?.label ?? ""}`}
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
