// Floating 264 px AssetPreview card (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §5).
// Opens 250 ms after hover or immediately on keyboard focus, portaled & clamped 12 px from edges.
// Displays source, author, license, and public tags only — never hidden search aliases.
import { useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  iconSvgUrl,
  LICENSE_LABEL,
  useSvgHydrationVersion,
  ZERO_ATTRIBUTION,
  type CatalogIcon,
} from "../catalog/catalog";

export type PreviewAnchor = {
  icon: CatalogIcon;
  rect: DOMRect;
};

export function AssetPreview({
  anchor,
  onPointerEnter,
  onPointerLeave,
}: {
  anchor: PreviewAnchor | null;
  onPointerEnter?: () => void;
  onPointerLeave?: () => void;
}) {
  useSvgHydrationVersion();
  const cardRef = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ left: number; top: number }>({ left: 12, top: 12 });

  useLayoutEffect(() => {
    if (!anchor) return;
    const cardW = 264;
    const cardH = cardRef.current?.offsetHeight ?? 296;
    const margin = 12;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const { rect } = anchor;

    let left = rect.right + 10;
    if (left + cardW + margin > vw) {
      left = rect.left - cardW - 10;
    }
    left = Math.max(margin, Math.min(left, vw - cardW - margin));

    let top = rect.top - 12;
    if (top + cardH + margin > vh) {
      top = vh - cardH - margin;
    }
    top = Math.max(margin, top);

    setPos({ left, top });
  }, [anchor]);

  if (!anchor) return null;
  const { icon } = anchor;
  const src = iconSvgUrl(icon.id);
  const spdxClass = icon.spdx === "CC-BY-3.0" ? "tag amber" : ZERO_ATTRIBUTION.has(icon.spdx) ? "tag green" : "tag";
  const publicTags = icon.publicTags.slice(0, 6);

  return createPortal(
    <div
      ref={cardRef}
      className="asset-preview"
      role="region"
      aria-label={`Preview: ${icon.title}`}
      data-testid="asset-preview-card"
      style={{
        position: "fixed",
        left: pos.left,
        top: pos.top,
        width: 264,
        zIndex: 95,
      }}
      onMouseEnter={onPointerEnter}
      onMouseLeave={onPointerLeave}
    >
      <div className="asset-preview-well">
        {src ? (
          <img src={src} alt={icon.title} decoding="async" />
        ) : (
          <div className="asset-shimmer" aria-label="Loading vector artwork" />
        )}
      </div>
      <div className="asset-preview-title">{icon.title}</div>
      <small className="asset-preview-meta">
        {icon.author} · {icon.source}
      </small>
      <div className="asset-preview-pills">
        <span className={spdxClass}>{LICENSE_LABEL[icon.spdx]}</span>
        {icon.ports.length > 0 && (
          <span className="tag mono">ports {icon.ports.map((p) => p.name).join(" ")}</span>
        )}
      </div>
      {publicTags.length > 0 && (
        <div className="asset-preview-tags" data-testid="asset-preview-tags">
          {publicTags.map((tag) => (
            <span key={tag} className="asset-tag">
              {tag}
            </span>
          ))}
        </div>
      )}
    </div>,
    document.body,
  );
}
