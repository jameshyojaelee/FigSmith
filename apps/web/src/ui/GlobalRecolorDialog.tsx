// Global Recolor Artwork & Palette Harmonize Dialog (Editorial Terracotta & Warm Stone).
// Lists every distinct effective document color with usage counts, CMYK readouts,
// out-of-gamut badges, 1-click Palette Harmonize, CMYK Gamut Snap, and per-swatch remap pickers.
import { AlertTriangle, Palette as PaletteIcon, RotateCcw, Sparkles, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { rgbToCmyk, simulateCmykSoftProof } from "../color/cmyk";
import { PALETTE_LABEL } from "../scene/registry";
import type { FigSmithDocV1, Hex, Id } from "../scene/types";
import * as A from "../state/actions";
import { extractDocumentColors } from "../state/proActions";

export interface GlobalRecolorDialogProps {
  open: boolean;
  onClose: () => void;
  doc: FigSmithDocV1;
  scopeNodeIds?: Id[];
}

export function GlobalRecolorDialog({ open, onClose, doc, scopeNodeIds }: GlobalRecolorDialogProps) {
  const entries = useMemo(() => extractDocumentColors(doc, scopeNodeIds), [doc, scopeNodeIds]);
  const [remaps, setRemaps] = useState<Record<Hex, Hex>>({});

  const closeButtonRef = useRef<HTMLButtonElement | null>(null);

  // Opening only: a parent re-render passes a new onClose, which must neither wipe pending
  // swatches nor pull focus back from the color being edited.
  useEffect(() => {
    if (!open) return;
    setRemaps({});
    const opener = document.activeElement as HTMLElement | null;
    closeButtonRef.current?.focus({ preventScroll: true });
    return () => opener?.focus?.({ preventScroll: true });
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        onClose();
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [open, onClose]);

  if (!open) return null;

  const paletteName = PALETTE_LABEL[doc.theme.paletteId] ?? doc.theme.paletteId;
  const outOfGamutEntries = entries
    .map((e) => ({ entry: e, proof: simulateCmykSoftProof(e.hex) }))
    .filter((x) => x.proof.outOfGamut);

  const pendingChanges = Object.entries(remaps).filter(([src, dst]) => src.toUpperCase() !== dst.toUpperCase());

  const applyRemaps = () => {
    if (pendingChanges.length === 0) return;
    const map: Record<Hex, Hex> = {};
    for (const [src, dst] of pendingChanges) {
      map[src.toUpperCase()] = dst.toUpperCase();
    }
    if (A.globalRecolor(map, scopeNodeIds, "Global Recolor Artwork")) {
      setRemaps({});
      onClose();
    }
  };

  const snapAllOutOfGamut = () => {
    const map: Record<Hex, Hex> = {};
    for (const { entry, proof } of outOfGamutEntries) {
      map[entry.hex] = proof.proofHex;
    }
    if (Object.keys(map).length > 0 && A.globalRecolor(map, scopeNodeIds, "Snap Colors to CMYK Gamut")) {
      setRemaps({});
    }
  };

  return (
    <div className="curtain" onClick={onClose}>
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-label="Global Recolor Artwork"
        data-modal-open="true"
        data-testid="global-recolor-dialog"
        style={{ width: "min(540px, 94vw)", maxHeight: "86dvh", background: "var(--panel)", border: "1px solid var(--rim)" }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sheet-title" style={{ padding: "14px 16px" }}>
          <PaletteIcon size={16} style={{ color: "var(--accent-text)" }} />
          <div style={{ minWidth: 0 }}>
            <h3 style={{ fontSize: 14.5 }}>Global Recolor Artwork</h3>
            <small className="muted">
              {scopeNodeIds?.length ? `Selection (${scopeNodeIds.length} objects)` : "Entire figure & symbols"} · {entries.length} distinct color
              {entries.length === 1 ? "" : "s"}
            </small>
          </div>
          <button
            ref={closeButtonRef}
            type="button"
            className="icon sm"
            aria-label="Close Global Recolor"
            data-testid="global-recolor-close"
            onClick={onClose}
          >
            <X size={15} />
          </button>
        </div>

        <div className="modal-body scroll stack" style={{ padding: "12px 16px", gap: 10 }}>
          {/* Quick Harmonize & CMYK Press Gamut Actions */}
          <div className="row" style={{ gap: 6, flexWrap: "wrap" }}>
            <button
              type="button"
              className="primary sm grow"
              data-testid="recolor-harmonize-btn"
              disabled={entries.length === 0}
              onClick={() => {
                A.harmonizeColorsToActivePalette(scopeNodeIds);
                setRemaps({});
              }}
            >
              <Sparkles size={13} />
              Harmonize to {paletteName}
            </button>
            {outOfGamutEntries.length > 0 && (
              <button
                type="button"
                className="secondary sm"
                data-testid="recolor-snap-cmyk-btn"
                onClick={snapAllOutOfGamut}
              >
                <AlertTriangle size={13} style={{ color: "var(--amber)" }} />
                Snap {outOfGamutEntries.length} to CMYK
              </button>
            )}
          </div>

          {entries.length === 0 ? (
            <small className="muted" style={{ padding: "16px 0", textAlign: "center" }}>
              No editable colors found in scope.
            </small>
          ) : (
            <div className="stack" style={{ gap: 6 }} data-testid="recolor-swatch-list">
              {entries.map((entry) => {
                const targetHex = (remaps[entry.hex] ?? entry.hex).toUpperCase();
                const changed = targetHex !== entry.hex.toUpperCase();
                const cmyk = rgbToCmyk(targetHex);
                const proof = simulateCmykSoftProof(targetHex);
                return (
                  <div
                    key={entry.hex}
                    data-testid={`recolor-row-${entry.hex.slice(1)}`}
                    className="row"
                    style={{
                      padding: "7px 10px",
                      borderRadius: 6,
                      background: "var(--lift)",
                      border: `1px solid ${changed ? "var(--accent-border)" : "var(--line)"}`,
                      gap: 8,
                    }}
                  >
                    <span
                      style={{
                        width: 20,
                        height: 20,
                        borderRadius: 4,
                        background: entry.hex,
                        border: "1px solid var(--rim)",
                        flex: "none",
                      }}
                      title={`Original: ${entry.hex}`}
                    />
                    <span className="muted" style={{ fontSize: 11 }}>
                      →
                    </span>
                    <input
                      type="color"
                      className="hex-color-input"
                      aria-label={`Remap ${entry.hex}`}
                      data-testid={`recolor-picker-${entry.hex.slice(1)}`}
                      value={targetHex.toLowerCase()}
                      onChange={(e) =>
                        setRemaps((prev) => ({
                          ...prev,
                          [entry.hex]: e.target.value.toUpperCase(),
                        }))
                      }
                    />
                    <div className="grow" style={{ minWidth: 0 }}>
                      <div className="row" style={{ justifyContent: "flex-start", gap: 6 }}>
                        <span className="mono" style={{ fontSize: 11.5, color: "var(--text)" }}>
                          {targetHex}
                        </span>
                        <span className="tag mono">{entry.count}×</span>
                        {proof.outOfGamut && (
                          <button
                            type="button"
                            className="secondary xs"
                            style={{ padding: "0 5px", height: 18, fontSize: 10, color: "var(--amber)" }}
                            title={`Out of CMYK gamut (ΔE ${proof.deltaE.toFixed(2)}) — click to snap to ${proof.proofHex}`}
                            onClick={() =>
                              setRemaps((prev) => ({
                                ...prev,
                                [entry.hex]: proof.proofHex,
                              }))
                            }
                          >
                            CMYK Snap
                          </button>
                        )}
                      </div>
                      <small className="mono muted" style={{ fontSize: 10 }}>
                        C{Math.round(cmyk.c)} M{Math.round(cmyk.m)} Y{Math.round(cmyk.y)} K{Math.round(cmyk.k)}
                      </small>
                    </div>
                    {changed && (
                      <button
                        type="button"
                        className="icon xs"
                        title="Reset color"
                        aria-label={`Reset ${entry.hex}`}
                        onClick={() =>
                          setRemaps((prev) => {
                            const next = { ...prev };
                            delete next[entry.hex];
                            return next;
                          })
                        }
                      >
                        <RotateCcw size={12} />
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="modal-footer" style={{ justifyContent: "space-between", padding: "10px 16px" }}>
          <button
            type="button"
            className="secondary sm"
            disabled={pendingChanges.length === 0}
            onClick={() => setRemaps({})}
          >
            Reset All
          </button>
          <div className="row" style={{ gap: 6 }}>
            <button type="button" className="secondary sm" onClick={onClose}>
              Cancel
            </button>
            <button
              type="button"
              className="primary sm"
              data-testid="recolor-apply-btn"
              disabled={pendingChanges.length === 0}
              onClick={applyRemaps}
            >
              Apply ({pendingChanges.length})
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
