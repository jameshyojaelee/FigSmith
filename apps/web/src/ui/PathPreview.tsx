// Live client-side SVG preview of Bio-Brush geometry (same primitives the canvas paints).
import type { LocalPath } from "../bio/primitives";
import type { Cmd } from "../scene/types";

export function d(cmds: Cmd[]): string {
  return cmds.map((c) => (c[0] === "Z" ? "Z" : c[0] + c.slice(1).map((v) => (v as number).toFixed(2)).join(" "))).join("");
}

export function PathPreview({ paths, viewBox, width = 64, height = 40, clip }: { paths: LocalPath[]; viewBox: [number, number, number, number]; width?: number; height?: number; clip?: { clip: [number, number][]; paths: LocalPath[] } }) {
  const id = `pc${Math.abs(hash(JSON.stringify(viewBox) + paths.length))}`;
  return (
    <svg className="preview" width={width} height={height} viewBox={viewBox.join(" ")} aria-hidden>
      {clip && (
        <>
          <clipPath id={id}>
            <polygon points={clip.clip.map((p) => p.join(",")).join(" ")} />
          </clipPath>
          <g clipPath={`url(#${id})`}>
            {clip.paths.map((p, i) => (
              <path key={i} d={d(p.path)} fill={p.fill ?? "none"} />
            ))}
          </g>
        </>
      )}
      {paths.map((p, i) => (
        <path key={i} d={d(p.path)} fill={p.fill ?? "none"} stroke={p.stroke ?? "none"} strokeWidth={p.strokePt * 0.3528} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={p.dash?.map((x) => x * 0.3528).join(" ")} />
      ))}
    </svg>
  );
}
function hash(s: string) {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0;
  return h;
}
