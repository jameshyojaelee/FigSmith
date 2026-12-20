// Single live inline scientific text editor (Layer 3). IME-aware: commits on blur
// only after composition ends. Mod+I italic, Mod+B bold, Mod+. superscript,
// Mod+, subscript; Greek/math strip; Arimo + STIX Two Math at true print size.
import { useEffect, useRef } from "react";
import { env } from "../bridge/platform";
import { PT_TO_MM } from "../scene/registry";
import { worldMatrix } from "../scene/geometry";
import type { Paint, Run, TextNode } from "../scene/types";
import { commit } from "../state/actions";
import { docStore, studio } from "../state/studio";

const GREEK = ["α", "β", "γ", "δ", "Δ", "ε", "κ", "λ", "µ", "π", "σ", "τ", "Ω", "→", "⊣", "⇌", "±", "×", "°", "≤", "≥"];

function esc(s: string) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
export function runsToHtml(runs: Run[]): string {
  return runs
    .map((r) => {
      let h = esc(r.text).replace(/\n/g, "<br>");
      if (r.baseline === "super") h = `<sup>${h}</sup>`;
      if (r.baseline === "sub") h = `<sub>${h}</sub>`;
      if (r.italic) h = `<i>${h}</i>`;
      if (r.bold) h = `<b>${h}</b>`;
      return h;
    })
    .join("");
}

/** Parse the editor DOM back into canonical runs (merging identical styles). */
export function domToRuns(root: HTMLElement, ink: Paint): Run[] {
  const out: Run[] = [];
  const push = (text: string, st: { bold: boolean; italic: boolean; baseline: Run["baseline"] }) => {
    if (!text) return;
    const last = out[out.length - 1];
    if (last && last.bold === st.bold && last.italic === st.italic && last.baseline === st.baseline) last.text += text;
    else out.push({ text, bold: st.bold, italic: st.italic, baseline: st.baseline, ink });
  };
  const walk = (node: Node, st: { bold: boolean; italic: boolean; baseline: Run["baseline"] }, first: boolean) => {
    if (node.nodeType === Node.TEXT_NODE) return push((node.textContent ?? "").replace(/ /g, " "), st);
    if (!(node instanceof HTMLElement)) return;
    const tag = node.tagName;
    if (tag === "BR") return push("\n", st);
    const fw = node.style.fontWeight;
    const next = {
      bold: st.bold || tag === "B" || tag === "STRONG" || fw === "bold" || Number(fw) >= 600,
      italic: st.italic || tag === "I" || tag === "EM" || node.style.fontStyle === "italic",
      baseline: tag === "SUP" ? ("super" as const) : tag === "SUB" ? ("sub" as const) : st.baseline,
    };
    if ((tag === "DIV" || tag === "P") && !first) push("\n", st);
    let i = 0;
    node.childNodes.forEach((c) => walk(c, next, i++ === 0));
  };
  let i = 0;
  root.childNodes.forEach((c) => walk(c, { bold: false, italic: false, baseline: "normal" }, i++ === 0));
  // Trim a single trailing LF browsers append.
  const last = out[out.length - 1];
  if (last && last.text.endsWith("\n")) {
    last.text = last.text.slice(0, -1);
    if (!last.text) out.pop();
  }
  return out;
}

export function TextEditor({ node, toScreen, pxPerMm }: { node: TextNode; toScreen: (p: [number, number]) => [number, number]; pxPerMm: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const composing = useRef(false);
  const done = useRef(false);
  const m = worldMatrix(docStore.doc, node.id);
  const [x, y] = toScreen([m[4], m[5]]);
  const fontPx = node.fontPt * PT_TO_MM * pxPerMm * Math.hypot(m[0], m[1]);

  useEffect(() => {
    const el = ref.current!;
    el.innerHTML = runsToHtml(node.runs);
    el.focus();
    const range = document.createRange();
    range.selectNodeContents(el);
    const sel = window.getSelection();
    sel?.removeAllRanges();
    sel?.addRange(range);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [node.id]);

  const finish = (save: boolean) => {
    if (done.current) return;
    done.current = true;
    const el = ref.current;
    if (save && el) {
      const runs = domToRuns(el, node.runs[0]?.ink ?? "#000000");
      if (!runs.some((r) => r.text.trim())) commit([{ op: "remove", nodeId: node.id }], "Delete empty text");
      else if (JSON.stringify(runs) !== JSON.stringify(node.runs)) commit([{ op: "put", node: { ...node, runs } }], "Edit text");
    }
    studio.set({ editingText: null });
  };

  const onKey = (e: React.KeyboardEvent) => {
    e.stopPropagation();
    if (composing.current) return;
    const mod = env.isMac ? e.metaKey : e.ctrlKey;
    if (e.key === "Escape") {
      e.preventDefault();
      finish(false);
    } else if (mod && e.key === "Enter") {
      e.preventDefault();
      finish(true);
    } else if (mod && (e.key === "i" || e.key === "I")) {
      e.preventDefault();
      document.execCommand("italic");
    } else if (mod && (e.key === "b" || e.key === "B")) {
      e.preventDefault();
      document.execCommand("bold");
    } else if (mod && e.key === ".") {
      e.preventDefault();
      document.execCommand("superscript");
    } else if (mod && e.key === ",") {
      e.preventDefault();
      document.execCommand("subscript");
    }
  };

  return (
    <>
      <div
        ref={ref}
        className="text-editor"
        contentEditable
        suppressContentEditableWarning
        role="textbox"
        aria-multiline
        aria-label="Edit label"
        spellCheck={false}
        style={{ left: node.align === "left" ? x - 4 : node.align === "center" ? x : undefined, right: node.align === "right" ? `calc(100% - ${x + 4}px)` : undefined, top: y - fontPx * 0.95, fontSize: fontPx, lineHeight: 1.2, transform: node.align === "center" ? "translateX(-50%)" : undefined }}
        onPointerDown={(e) => e.stopPropagation()}
        onKeyDown={onKey}
        onCompositionStart={() => (composing.current = true)}
        onCompositionEnd={() => (composing.current = false)}
        onBlur={(e) => {
          if ((e.relatedTarget as HTMLElement | null)?.closest?.(".greek-strip")) return;
          if (!composing.current) finish(true);
        }}
      />
      <div className="greek-strip" style={{ left: Math.max(8, x - 4), top: y + fontPx * 0.6 + 8 }} onPointerDown={(e) => e.preventDefault()}>
        {GREEK.map((g) => (
          <button key={g} tabIndex={-1} onClick={() => document.execCommand("insertText", false, g)} title={`Insert ${g}`}>
            {g}
          </button>
        ))}
        <button tabIndex={-1} title="Italic (gene names) · Mod+I" onClick={() => document.execCommand("italic")}><i>I</i></button>
        <button tabIndex={-1} title="Superscript · Mod+." onClick={() => document.execCommand("superscript")}>x²</button>
        <button tabIndex={-1} title="Subscript · Mod+," onClick={() => document.execCommand("subscript")}>x₂</button>
      </div>
    </>
  );
}
