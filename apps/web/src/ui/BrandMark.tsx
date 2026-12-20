import { useId } from "react";

/**
 * FigSmith flagship vector brand emblem (assets/brand/figsmith-mark.svg).
 * Two faceted emerald Bezier curves embracing a central nucleus/anchor node.
 * Uses unique per-instance SVG gradient IDs so multiple mounts never collide.
 */
export function FigSmithMark({
  size = 20,
  className = "mark-dot",
}: {
  size?: number;
  className?: string;
}) {
  const uid = useId().replace(/:/g, "");
  const arcId = `fs-arc-${uid}`;
  const cutId = `fs-cut-${uid}`;
  const nodeId = `fs-node-${uid}`;

  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      className={className}
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <linearGradient id={arcId} gradientUnits="userSpaceOnUse" x1="3" y1="14" x2="15" y2="1">
          <stop stopColor="#0AAC80" />
          <stop offset=".6" stopColor="#34D399" />
          <stop offset="1" stopColor="#6EE7B7" />
        </linearGradient>
        <linearGradient id={cutId} gradientUnits="userSpaceOnUse" x1="6" y1="11" x2="22" y2="2">
          <stop stopColor="#00946E" />
          <stop offset=".67" stopColor="#08B17F" />
          <stop offset="1" stopColor="#10B981" />
        </linearGradient>
        <linearGradient id={nodeId} x2=".35" y2="1">
          <stop stopColor="#4EE7AC" />
          <stop offset="1" stopColor="#10B981" />
        </linearGradient>
      </defs>
      <g fill={`url(#${arcId})`}>
        <path d="M1 16C1 7.7 5.7 2 14 2H22L16.25 7.75H12C6 7.75 3 11 1 16Z" />
        <path fill={`url(#${cutId})`} d="M1 16Q5 3 22 2L16.25 7.75H12C6 7.75 3 11 1 16Z" />
        <g transform="rotate(180 12 12)">
          <path d="M1 16C1 7.7 5.7 2 14 2H22L16.25 7.75H12C6 7.75 3 11 1 16Z" />
          <path fill={`url(#${cutId})`} d="M1 16Q5 3 22 2L16.25 7.75H12C6 7.75 3 11 1 16Z" />
        </g>
      </g>
      <circle cx="12" cy="12" r="2.55" fill={`url(#${nodeId})`} />
    </svg>
  );
}
