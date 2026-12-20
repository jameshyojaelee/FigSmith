// Signed In-App Auto-Updater Dialog (Tauri v2 tauri-plugin-updater + Privacy Shield R-18).
import { ArrowDownToLine, CheckCircle2, RefreshCw, ShieldAlert, ShieldCheck, X } from "lucide-react";
import { useEffect } from "react";
import { env } from "../bridge/platform";
import { runUpdateCheck, runUpdateInstall, studio, useStudio } from "../state/studio";

function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MiB`;
}

export function UpdateDialog() {
  const open = useStudio((s) => s.updateDialogOpen);
  const info = useStudio((s) => s.appUpdate);
  const checking = useStudio((s) => s.updateChecking);
  const installing = useStudio((s) => s.updateInstalling);
  const progress = useStudio((s) => s.updateProgress);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !installing) {
        e.preventDefault();
        studio.set({ updateDialogOpen: false });
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [open, installing]);

  if (!open) return null;

  const pct =
    progress && progress.totalBytes && progress.totalBytes > 0
      ? Math.min(100, Math.round((progress.downloadedBytes / progress.totalBytes) * 100))
      : null;

  return (
    <div
      className="curtain"
      onClick={() => {
        if (!installing) studio.set({ updateDialogOpen: false });
      }}
    >
      <div
        className="modal update-dialog"
        role="dialog"
        aria-modal="true"
        aria-label="FigSmith Software Update"
        data-modal-open="true"
        data-testid="update-dialog"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-head">
          <div className="row" style={{ gap: 8 }}>
            <ArrowDownToLine size={16} />
            <strong>Software Update</strong>
            <span className="tag">
              <ShieldCheck size={11} /> Ed25519 Signed
            </span>
          </div>
          <button
            type="button"
            className="icon sm"
            aria-label="Close update dialog"
            disabled={installing}
            onClick={() => studio.set({ updateDialogOpen: false })}
          >
            <X size={15} />
          </button>
        </div>

        <div className="modal-body stack" style={{ gap: 12 }}>
          {!env.isTauri ? (
            <>
              <p style={{ margin: 0 }}>
                You are running <strong>FigSmith Web Studio</strong>, which always loads the latest build on reload.
              </p>
              <small className="muted">
                Desktop in-app updates (macOS, Windows, Linux) verify Ed25519 signatures automatically from GitHub Releases.
              </small>
            </>
          ) : checking ? (
            <div className="row" style={{ gap: 10, padding: "8px 0" }}>
              <RefreshCw size={16} className="spin" />
              <span>Checking GitHub Releases for signed updates…</span>
            </div>
          ) : info?.status === "update_available" ? (
            <>
              <div className="card" style={{ padding: "10px 12px" }}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <strong>New version available</strong>
                  <span className="mono tag green">
                    v{info.currentVersion} → v{info.latestVersion}
                  </span>
                </div>
                {info.pubDate && (
                  <small className="muted" style={{ display: "block", marginTop: 4 }}>
                    Published {info.pubDate}
                  </small>
                )}
              </div>

              {info.releaseNotes && (
                <pre className="ai-output" style={{ maxHeight: 160, margin: 0 }}>
                  {info.releaseNotes}
                </pre>
              )}

              {installing && (
                <div className="stack" style={{ gap: 6 }}>
                  <div className="row" style={{ justifyContent: "space-between", fontSize: 12 }}>
                    <span>
                      {progress?.phase === "finished"
                        ? "Verifying signature & restarting…"
                        : "Downloading signed update…"}
                    </span>
                    <span className="mono muted">
                      {progress
                        ? progress.totalBytes
                          ? `${formatBytes(progress.downloadedBytes)} / ${formatBytes(progress.totalBytes)} (${pct ?? 0}%)`
                          : formatBytes(progress.downloadedBytes)
                        : "Starting…"}
                    </span>
                  </div>
                  <div className="update-progress-track">
                    <div
                      className="update-progress-fill"
                      style={{ width: `${progress?.phase === "finished" ? 100 : pct ?? 18}%` }}
                    />
                  </div>
                </div>
              )}

              <div className="row" style={{ justifyContent: "flex-end", gap: 8, marginTop: 4 }}>
                <button
                  type="button"
                  className="secondary"
                  disabled={installing}
                  onClick={() => studio.set({ updateDialogOpen: false })}
                >
                  Later
                </button>
                <button
                  type="button"
                  className="primary"
                  data-testid="install-update-btn"
                  disabled={installing}
                  onClick={() => void runUpdateInstall()}
                >
                  <ArrowDownToLine size={14} />
                  {installing ? "Installing…" : "Download & Restart"}
                </button>
              </div>
            </>
          ) : info?.status === "blocked_airgap" ? (
            <div className="card" style={{ padding: "12px" }}>
              <div className="row" style={{ gap: 8 }}>
                <ShieldAlert size={16} />
                <strong>Blocked by Air-Gapped Privacy Shield</strong>
              </div>
              <small style={{ display: "block", marginTop: 6 }}>
                {info.error ??
                  "Air-Gapped Local-Only mode blocks all outbound network requests. Switch Privacy Shield to Open Local or Metrics Only to check for updates."}
              </small>
            </div>
          ) : info?.status === "up_to_date" ? (
            <div className="card" style={{ padding: "12px" }}>
              <div className="row" style={{ gap: 8 }}>
                <CheckCircle2 size={16} style={{ color: "var(--accent, #34d399)" }} />
                <strong>FigSmith v{info.currentVersion} is up to date</strong>
              </div>
              <small className="muted" style={{ display: "block", marginTop: 6 }}>
                Checked signed release channel at GitHub Releases.
              </small>
            </div>
          ) : info?.status === "no_release_yet" ? (
            <div className="card" style={{ padding: "12px" }}>
              <strong>Running local build v{info.currentVersion}</strong>
              <small className="muted" style={{ display: "block", marginTop: 6 }}>
                No signed <code>latest.json</code> release manifest has been published to GitHub Releases yet. Once a tagged release (`v*`) is published with <code>TAURI_SIGNING_PRIVATE_KEY</code>, updates will appear here automatically.
              </small>
            </div>
          ) : info?.status === "error" ? (
            <div className="card" style={{ padding: "12px" }}>
              <strong>Could not check for updates</strong>
              <small className="danger" style={{ display: "block", marginTop: 6 }}>
                {info.error}
              </small>
            </div>
          ) : (
            <div className="card" style={{ padding: "12px" }}>
              <strong>FigSmith Desktop v0.1.0</strong>
              <small className="muted" style={{ display: "block", marginTop: 6 }}>
                Checks cryptographic Ed25519-signed bundles from GitHub Releases.
              </small>
            </div>
          )}

          {env.isTauri && info?.status !== "update_available" && (
            <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
              <button
                type="button"
                className="secondary"
                disabled={checking}
                onClick={() => void runUpdateCheck({ silent: false })}
              >
                <RefreshCw size={13} />
                Check Again
              </button>
              <button
                type="button"
                className="primary"
                onClick={() => studio.set({ updateDialogOpen: false })}
              >
                Done
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
