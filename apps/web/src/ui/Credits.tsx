// Credits: every applicable license, copy-paste Methods / figure-legend text (R-17).
import { ClipboardCopy, Scale } from "lucide-react";
import { creditsInUse, legendCredits } from "../audit/presentation";
import * as A from "../state/actions";
import { useDoc, useStudio } from "../state/studio";
import { LicensePill } from "./LeftDock";

export function Credits() {
  const d = useDoc().doc;
  const open = useStudio((s) => s.creditsOpen);
  const credits = creditsInUse(d);
  return (
    <div className="section" id="credits" aria-label="Credits">
      <h3><Scale size={16} /> Credits <span className="pill">{credits.length}</span></h3>
      {credits.length === 0 ? (
        <div className="hint">No placed assets require credit.</div>
      ) : (
        <>
          <details open={open}>
            <summary className="hint">Asset ledger (hidden and nested placements included)</summary>
            {credits.map((c) => (
              <div key={c.id} className="card" style={{ marginTop: 6 }}>
                <div className="row" style={{ marginTop: 0 }}><b className="grow" style={{ fontSize: 12, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{c.title}</b><LicensePill spdx={c.spdx} /></div>
                <div className="hint">{c.author} · {c.source}</div>
                {c.source_url && <div className="hint" style={{ wordBreak: "break-all" }}>{c.source_url}</div>}
                <div className="hint">Changes: {c.modifications_history.join(" → ")}</div>
              </div>
            ))}
          </details>
          <div className="card" style={{ marginTop: 8, fontSize: 12, lineHeight: "17px" }}>{legendCredits(d)}</div>
          <div className="grid2" style={{ marginTop: 8 }}>
            <button className="btn sm outline" onClick={() => void A.copyCredits("legend")}><ClipboardCopy size={12} /> Legend text</button>
            <button className="btn sm outline" onClick={() => void A.copyCredits("ledger")}><ClipboardCopy size={12} /> Methods ledger</button>
          </div>
          <div className="hint" style={{ marginTop: 6 }}>Credits are embedded in SVG metadata and written to a companion ATTRIBUTION.md on export. Copying never marks publication compliance.</div>
        </>
      )}
    </div>
  );
}
