/**
 * FigSmith flagship vector brand emblem — Icon C (Drafting Pen Nib + Bezier Arc).
 * Warm espresso rounded tile (#1D1B18, #332F2A rim) containing a crisp ivory drafting
 * pen nib, editorial terracotta nucleus dot (#DE7454), slate-cobalt Bezier control arc
 * (#6794B8), and crisp ferrule bar — razor-sharp at 22–28 px on Light & Dark titlebars.
 */
export function FigSmithMark({
  size = 24,
  className = "brand-emblem",
}: {
  size?: number;
  className?: string;
}) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={size}
      height={size}
      viewBox="0 0 64 64"
      className={className}
      aria-hidden="true"
      focusable="false"
    >
      <rect x="2" y="2" width="60" height="60" rx="14" fill="#1D1B18" stroke="#332F2A" strokeWidth="2" />
      <g fill="none">
        <path
          d="M12.5 19.5C18 12.6 24.5 9.6 32 9.6C39.5 9.6 46 12.6 51.5 19.5"
          stroke="#6794B8"
          strokeWidth="2.7"
          strokeLinecap="round"
        />
        <circle cx="12.5" cy="19.5" r="3.2" fill="#6794B8" />
        <circle cx="51.5" cy="19.5" r="3.2" fill="#6794B8" />
        <path
          d="M32 13.5L47.5 34.5L40.5 48.5H23.5L16.5 34.5Z"
          fill="#DE7454"
          fillOpacity="0.2"
          stroke="#F4F1EA"
          strokeWidth="3.2"
          strokeLinejoin="round"
        />
        <line x1="32" y1="14.6" x2="32" y2="30" stroke="#F4F1EA" strokeWidth="2.5" strokeLinecap="round" />
        <circle cx="32" cy="35.5" r="5.8" fill="#DE7454" />
        <line x1="22" y1="53.5" x2="42" y2="53.5" stroke="#F4F1EA" strokeWidth="3.2" strokeLinecap="round" />
      </g>
    </svg>
  );
}
