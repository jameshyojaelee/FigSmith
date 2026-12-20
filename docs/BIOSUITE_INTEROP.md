# Bio for Humanity Suite Interoperability (`:47861`)

FigSmith is the **5th open-source instrument** in the **Bio for Humanity** local workbench suite, assembling live-linked publication plates from your upstream analysis apps without static screenshot copy-paste or manual re-alignment when a gate, dose-response curve, plasmid annotation, or Western blot crop changes.

---

## 1. Suite Loopback Port Map & Discovery (`Ruling R-06`)

All suite traffic binds strictly to loopback (`127.0.0.1` / `[::1]`) — zero cloud relays and zero wildcard listeners.

| App | Role in Manuscript Pipeline | Loopback Port | Discovery File (`0600`) | Selector `kind` | Permitted Rendition |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **`pStash`** | Plasmid maps & sequence annotations | `47821` | `~/.pstash/ws-bridge.json` (`port`, `token`, `pid`) | `map` | Sanitized SVG |
| **`FlowCyto`** | Single-cell `.fcs` gating & dot plots | `47831` | `~/.flowcyto/desktop-runtime.json` | `gate` | Sanitized SVG |
| **`SigCurve`** | 4PL curves, SuperPlots & plate tables | `47841` | `~/.sigcurve/desktop-runtime.json` | `plot`, `plate` | Sanitized SVG (`plot`) or canonical plate JSON (`plate`) |
| **`Pixelogy`** | Blots, microscopy, IHC & integrity scan (`FIG-013`) | `47851` | `~/.pixelogy/desktop-runtime.json` | `panel` | Lossless PNG (with `µm/px` calibration) or vector-only SVG |
| **`FigSmith`** | **Manuscript plates, schematics & preflight** | **`47861`** *(CLI fallback `47862`)* | **`~/.figsmith/desktop-runtime.json`** | — *(consumer & push target)* | `.figsmith`, `.figsmithz`, SVG, PDF, PNG, TIFF |

### Discovery File Invariants (`apps/desktop/src-tauri/src/bridge.rs`)
- Desktop creates `~/.figsmith/` with `0700` permissions and writes `~/.figsmith/desktop-runtime.json` via atomic create-new (`0600`) + `fsync` + rename, refusing symlinks and foreign ownership.
- If `:47861` is already occupied by a running Desktop instance, a secondary process falls back to an ephemeral loopback port (`127.0.0.1:0`) without clobbering the active `desktop-runtime.json`; headless CLI reserves `:47862`.
- On exit, `desktop-runtime.json` is removed **only** if both `pid` and `handoffToken` still match the owning process.
- Peer discovery verifies file ownership, non-zero PID, and literal loopback host + expected port (`127.0.0.1:<port>` or `[::1]:<port>`), rejecting userinfo (`@`), query strings, fragments, redirects, and DNS names.

---

## 2. Single-Port Multiplexed Protocol (`127.0.0.1:47861`)

FigSmith Desktop multiplexes three surfaces on **one port (`:47861`)**:

1. **`GET /api/biosuite/status`** — Returns `{ "app": "figsmith", "version": 1, "protocols": ["figsmith-panel-push-v1"] }`.
2. **`POST /api/biosuite/push`** — Accepts `figsmith-panel-push-v1` payloads pushed from sibling apps (inserting or updating a `LinkedPanelNode` / `MicroplateNode` against `baseRev`) and returns `Ack` (`inserted` / `updated` / `unchanged`).
   - **Replay Safety:** Replaying an identical `requestId` + payload SHA-256 within a session returns the cached `200` `Ack` without a duplicate write; a different payload under the same `requestId` fails with `409 Conflict`.
3. **`POST /mcp` & `GET /ws`** — Streamable HTTP MCP JSON-RPC 2.0 and RFC 6455 WebSocket bridge (`BridgeEvent` notifications: `changed`, `agent_activity`; capped at `16` concurrent WS clients, `5 s` handshake timeout, `60 s` idle read timeout).

Advertising upstream producers expose `POST /api/biosuite/pull` accepting `biosuite-panel-pull-v1` (`{ requestId, selector, render }`) and returning a `Transfer` envelope containing `Evidence` (`sourceSha256`, `rawInputSha256s`, `reproScriptSha256`, `appVersion`, `modality`, `audit`, `media`) plus strict padded base64 `bodyBase64`.

### Pre-Auth Admission & Payload Caps
Every request to `:47861` (including `/ws` upgrades) passes four gates in strict order:
1. **Loopback Peer Check:** Non-loopback TCP peers are dropped immediately.
2. **Pre-Auth `Host` & `Origin` Firewall (`403` before reading body):** Requires a single `Host` equal to `127.0.0.1:<port>`, `localhost:<port>`, or `[::1]:<port>`, and either no `Origin` or an exact allowlisted desktop/loopback origin (rejects `null`, duplicates, userinfo, and suffix lookalikes such as `localhost.evil.com`).
3. **Constant-Time Bearer Auth (`401`):** Constant-time comparison of `Authorization: Bearer <handoffToken>`. Credentials are never exposed to the web renderer, URLs, logs, or `.figsmith` files.
4. **Pre-Allocation Size Caps (`413`):** Ordinary JSON capped at `4 MiB`; `/api/biosuite/push` metadata capped at `4 MiB`, decoded media at `32 MiB`, and total base64-encoded request at `47 MiB`.

---

## 3. The 3-Tier Live Refresh Cascade (`SCENE_SCHEMA_V1.md §6`)

When you click **Refresh All** (or an agent calls `refresh_linked_panels`), FigSmith refreshes each bound `LinkedPanelNode` and `MicroplateNode` using a deterministic 3-tier cascade — preserving panel frame bounds, panel letters, scale bars, and annotations while appending new `Evidence` to `Source.history`:

1. **Tier 1 — Live Authenticated Loopback (`live`):** If the upstream sibling app is running, verified via its `0600` runtime file, and advertises `biosuite-panel-pull-v1`, FigSmith pulls a fresh rendition directly at the figure's exact target physical size (`widthMm`, `heightMm`, `dpi`, `preset`).
2. **Tier 2 — Local Allowlisted CLI (`cli`):** If the desktop app is closed (or does not advertise `biosuite-panel-pull-v1` — e.g., legacy WS-only bridges), FigSmith invokes a locally configured allowlisted sibling CLI via direct `argv` execution (**zero shell expansion**) to re-render the granted source file cleanly.
3. **Tier 3 — Verified Offline Cache (`cached` / `stale` / `missing`):** In headless/offline environments or Browser Web Studio (which always uses Tier 3), FigSmith retains the verified SHA-256 cached rendition in `.figsmith-cache/<sha256>` (or embedded inside `.figsmithz`) and reports `cached` (source hash unchanged), `stale` (`FIG-011` `SOURCE_MODIFIED_STALE` when the source file changed), or `missing` (`MISSING_MEDIA` when bytes are absent).

**Integrity Stop Rule:** Availability failures fall back cleanly from Tier 1 → Tier 2 → Tier 3, whereas **integrity or policy failures** (tampered SHA-256 digest `HASH_MISMATCH_TAMPERED`, failed SVG firewall, invalid calibration, or Privacy Shield restriction) stop immediately and quarantine the rendition rather than silently falling back. Files are never silently mutated on open.

---

## 4. End-to-End Provenance & `Pixelogy` Integrity Integration

- **SHA-256 Evidence Chain:** Every linked panel records `sourceSha256`, `rawInputSha256s`, optional `reproScriptSha256`, `appVersion`, `modality`, `umPerPx` calibration (required to attach a `ScaleBarNode`), and upstream audit findings (`FIG-012`).
- **Local Manuscript Duplication & Splice Screening (`FIG-013`):** During Reviewer #2 preflight, FigSmith delegates raster panels locally to `Pixelogy`'s Manuscript Integrity Scanner (cross-panel, rotated/flipped/cropped duplicates and blot-splice seams) without uploading unpublished figures to any remote server. If the full local scanner engine is unavailable, `FIG-013` explicitly reports `status: "incomplete"` (`reason: "missing_engine"`) — never falsely displaying as passed.
