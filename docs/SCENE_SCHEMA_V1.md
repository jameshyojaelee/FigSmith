# FigSmith scene schema v1

**Implementation contract · figsmith-v1.0.0**

This specification and the [SVG contract](SVG_STYLE_CONTRACT.md) define the binding FigSmith V1 interfaces. It makes no claim that sibling apps already implement them.

| Owner | Single responsibility at the boundary |
|---|---|
| figsmith-core | Validate, canonically encode, transact, resolve assets, index world bounds, shape text, run FIG rules and produce the ordered display list |
| figsmith-bio | Expand typed primitives into physical paths, ports, bounds and labels. No file, font, network or random state |
| figsmith-pdf | Lower the shared usvg 0.51 tree and glyph runs directly to krilla 0.8.2. Preserve editable embedded text, Unicode mapping and lossless imagery |
| figsmith-export | Lower the same snapshot to SVG, PDF, PNG or TIFF. Verify encoded output and embed credits. No screenshots |
| figsmith-wasm and apps/web | Dedicated worker owns the web scene. TypeScript presents the display list, captures gestures and sends typed transactions |
| Desktop and figsmith-cli | Native owner per open document, same core. One Rust MCP registry via rmcp for stdio and HTTP. Desktop workers mirror accepted snapshots. No second writer or npm implementation |

## 1. Encoding and identity

Types in all TypeScript blocks form one module. Every field is required, even when nullable. Records are closed except explicit maps. Literals are exact, case sensitive. An intersection merges disjoint keys into one flat object. Unknown version, tag, field, duplicate object key, invalid scalar, missing field or invalid reference rejects the transaction before mutation. No implicit repair, coercion, version downgrade or default fill on read.

- UTF-8, first byte `{`, no BOM, LF, two spaces per level, one final LF. Sort keys recursively by unsigned UTF-8 bytes. Keep array order. One member or array element per line, including nested objects, empty objects/arrays on one line, one space after colon. Strings are Unicode scalar sequences, no normalization. Escape quote and backslash, use JSON short escapes for BS, TAB, LF, FF and CR, lowercase four-digit Unicode escapes for remaining C0 controls, otherwise literal UTF-8.
- Persist decimal values as JSON numbers. Mm, pt and degrees use ≤3 fractional places, other non-integers ≤6. Use shortest fixed decimal without redundant zeros, no exponent or negative zero. On input reject excess precision. At a computed edit boundary round once to nearest, ties away from zero. Rust uses checked scaled integers for persistence, f64 for geometry. Browser sends numbers, only Rust writes files. Integers fit 0..2147483647 unless narrowed. All finite. Absolute geometry ≤100000 mm, lengths positive except explicit zero insets, bleed, margins, gaps and radii. Unit interval includes both endpoints. Hash means 64 lowercase hex digits of SHA-256 over exact bytes.
- Coordinates in mm from top left, x right, y down, clockwise degrees in [−180,180). 1 pt = 25.4/72 mm. Accumulate transforms at full precision. IDs match `^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$`. Document, node and layer identities are stable. No array index as an identifier. Colors are opaque sRGB `#RRGGBB` uppercase. Opacity is separate. No script, arbitrary CSS, path commands from agents or executable URLs.
- Rust maps strings to validated newtypes, fixed tuples to tuples, arrays to Vec, maps to BTreeMap. Use `#[serde(rename_all="camelCase", deny_unknown_fields)]` on closed records, explicit renames for exceptions. Use internally tagged enums with explicit variant names and complete variant fields. Validate required nullable keys before Option deserialization. Reject duplicate keys in the streaming parser before building a map. Do not combine serde flatten and deny_unknown_fields. TS must validate runtime JSON against identical shapes and semantic constraints before use.
- Runtime revision starts at 0 on open. Each changing atomic commit, including undo/redo, increments once. Compare document ID and revision before writing. Stale writes return REVISION_CONFLICT with current revision. No-op writes leave revision unchanged. Never serialize revision, digest of self, camera, mode, caches, audit, clocks or edit counters into the scene. A one-run label edit changes only its text line.

### Native adapter boundaries

| Internal representation | Wire conversion |
|---|---|
| [Core header](../crates/figsmith-core/src/lib.rs) and [WASM build info](../crates/figsmith-wasm/src/lib.rs) | Build metadata schema_version is the bare semver 1.0.0. The file DTO writes schemaVersion = `"figsmith-v" + SCENE_SCHEMA_VERSION`. Validate the prefix and version before constructing the internal header. Do not serialize the header stub as a scene |
| [Membrane geometry](../crates/figsmith-bio/src/membrane.rs) | For pixel-space evaluation use k = 96/25.4 px/mm. Multiply spine points and dock distances by k. Set half_thickness = k × thicknessMm / 2, head_radius = k × headRadiusMm and pitch_factor = spacingMm / (2 × headRadiusMm). Freeze tail_sway 0.28, unsaturated_fraction 0, seed 0x5EEDB10, lumen_fill/core_band/tails true and specular false. Divide resulting geometry by k before world placement |
| [Export enum](../crates/figsmith-export/src/lib.rs) | External svg, pdf, png, tiff map to Svg, Pdf, Png, TiffPlosPace respectively. Do not expose the internal snake_case TIFF spelling. Use the same lossless encoder for other TIFF targets with preset-specific validation |
| [PDF metadata](../crates/figsmith-pdf/src/metadata.rs) | Credit.id → asset_id, spdx → license_spdx, modifications_history → modifications, source_url → Some(source_url), title and author unchanged. Preserve notice text separately in description. document_sha256 is the digest of canonical file bytes |

## 2. Document and journal registry

```ts
export {}
type Id = string
type Hash = string
type Hex = string
type Int = number
type Mm = number
type Pt = number
type Unit = number
type Point = [Mm,Mm]
type Box = {x:Mm, y:Mm, w:Mm, h:Mm}
type Size = [Int,Int]
type Preset = "nature-1col"|"nature-2col"|"science-1col"|"science-compact-1col"|
  "science-2col"|"science-3col"|"cell-1col"|"cell-2col"|"cell-graphical-abstract"|
  "elsevier-graphical-abstract"|"pnas"|"elife"|"plos-pace"|"nih-r01"|"biorxiv"|"poster-48x36"
type Artboard = {unit:"mm", widthMm:Mm, heightMm:Mm, bleedMm:Mm, backgroundHex:"#FFFFFF"|"#0F172A"}
type JournalSpec = {
  id:Preset, widthMm:Mm, maxHeightMm:Mm, safeHeightMm:Mm, targetPx:Size|null,
  minFontPt:Pt, bodyPt:Pt, labelPt:Pt, labelCase:"lower"|"upper",
  minDpi:Int, targetDpi:Int, maxDpi:Int|null, maxBytes:Int|null
}
type Palette = "editorial"|"classic"|"nature-pastel"|"cell-vibrant"|"okabe-ito"|"monochrome"|"dark-presentation"
type Theme = {paletteId:Palette, slots:[Hex,Hex,Hex,Hex,Hex,Hex], stroke:Hex}
type Paint = Hex|"slot1"|"slot2"|"slot3"|"slot4"|"slot5"|"slot6"|"stroke"
type Layer = {id:Id, name:string, visible:boolean, locked:boolean, roots:Id[]}
type FigSmithDocV1 = {
  schemaVersion:"figsmith-v1.0.0", documentId:Id, title:string, journalPreset:Preset,
  artboard:Artboard, theme:Theme, layers:Layer[], nodes:Record<Id,SceneNode>,
  attribution:Record<Id,Credit>, provenance:Record<Id,Source>,
  captionPanelRefs:string[]|null
}
```

Preset ID selects exactly one immutable V1 JournalSpec in core. Exporter, Inspector, CLI and audit all consume this registry. Values are product defaults derived from the Phase-0 matrix, not assertions of current journal acceptance. Safe height defaults to maximum. Label is Arimo bold. DPI min/target/max defaults to 300/600/null and maxBytes to null. Only the two pixel presets have targetPx. Derive mm from targetPx at 300 DPI, round to three decimals, always output the exact requested pixel grid. For other raster outputs round mm × DPI / 25.4 to the nearest positive integer. Preset defaults use zero bleed and white.

| IDs in order | Width mm | Max / safe height mm | Min / body pt | Label | Exceptions |
|---|---|---|---|---|---|
| nature-1col, nature-2col | 89, 183 | 247 / 170 | 5 / 7 | lower 8 | none |
| science-1col, science-compact-1col, science-2col, science-3col | 57, 55, 121, 184 | 225 / 220 | 5 / 7 | upper 9 | none |
| cell-1col, cell-2col | 85, 174 | 234 / 200 | 6 / 7 | upper 12 | none |
| cell-graphical-abstract | 101.6 | 101.6 | 6 / 7 | upper 12 | 1200×1200, target 300 |
| elsevier-graphical-abstract | 112.437 | 44.958 | 6 / 7 | upper 10 | 1328×531, target 300 |
| pnas | 178 | 225 | 6 / 8 | upper 10 | none |
| elife | 180 | 200 | 6 / 7 | upper 10 | none |
| plos-pace | 132.1 | 222.3 | 8 / 10 | upper 10 | 300/600/600, 10000000 bytes |
| nih-r01 | 190.5 | 254 | 6 / 9 | upper 10 | target 300, monochrome check |
| biorxiv | 180 | 230 | 6 / 7 | lower 9 | none |
| poster-48x36 | 1219.2 | 914.4 | 18 / 30 | upper 36 | 150/300/300, fixed height |

Theme slots resolve in order. Persist resolved colors for offline reopening. Palette registry rows below use six slot RGB triples in hex followed by stroke. Original Artist Style is an icon state. Do not serialize Rust enum ordinals or recolor protected assets.

| Palette | Slots 1 to 6 | Stroke |
|---|---|---|
| editorial | 47A3B8 5B8CD6 E06A65 E89C52 5EB386 8B7ACC | 233044 |
| classic | 67B7D1 87CFA4 E98B89 F2BE68 A694D6 D778A1 | 233044 |
| nature-pastel | 6BA3BE E58E73 88B992 9A8CC4 E6C27A D48CA4 | 233044 |
| cell-vibrant | 0077BB EE7733 009988 CC3311 663399 33BBEE | 172033 |
| okabe-ito | 0072B2 E69F00 009E73 CC79A7 56B4E9 D55E00 | 111827 |
| monochrome | 475569 64748B 94A3B8 CBD5E1 334155 E2E8F0 | 111827 |
| dark-presentation | 60C1D6 78AAF0 F0827D F4B06A 73CB9D A899E6 | E2E8F0 |

## 3. Exactly eleven scene node variants

```ts
type Base = {id:Id, name:string, visible:boolean, locked:boolean, opacity:Unit, creditIds:Id[]}
type Pose = {originMm:Point, rotationDeg:number, scale:number}
type Spine = {start:Point, segments:{c1:Point,c2:Point,end:Point}[], closed:boolean}
type Endpoint = {nodeId:Id, port:Id}
type Run = {text:string, bold:boolean, italic:boolean, baseline:"normal"|"sub"|"super", ink:Paint}
type IconNode = Base & Pose & {type:"icon", iconId:Id, widthMm:Mm, style:"studio"|"original",
  overrides:Partial<Record<"slot1"|"slot2"|"slot3"|"slot4"|"slot5"|"slot6"|"stroke",Hex>>}
type Dock = {iconId:Id, t:Unit, gapMm:Mm, side:"left"|"right"}
type ParametricMembraneNode = Base & Pose & {type:"parametric_membrane", spine:Spine,
  thicknessMm:Mm, headRadiusMm:Mm, spacingMm:Mm, head:Paint, tail:Paint, docks:Dock[]}
type ParametricDnaNode = Base & Pose & {type:"parametric_dna", spine:Spine,
  pitchMm:Mm, amplitudeMm:Mm, phaseDeg:130, bpPerTurn:10.5, rungs:boolean, strands:[Paint,Paint]}
type Well = {value:number|null, status:"ok"|"missing"|"overflow"|"undetermined", fill:Paint|null}
type ColorRamp = {low:Hex, high:Hex, min?:number, max?:number}
type MicroplateNode = Base & Pose & {type:"microplate", format:6|12|24|48|96|384,
  widthMm:Mm, wells:Well[], sourceId:Id|null,
  colorEncoding?:"categorical"|"continuous", colorRamp?:ColorRamp}
type LabwareNode = Base & Pose & {type:"labware", kind:"tube"|"flask"|"beaker"|"syringe"|"dish",
  widthMm:Mm, heightMm:Mm, fraction:Unit, liquid:Paint}
type ConnectorNode = Base & {type:"connector", from:Endpoint, to:Endpoint,
  kind:"activation"|"inhibition"|"catalysis"|"transport"|"binding"|"bidirectional",
  route:"straight"|"orthogonal"|"curve", stroke:Paint, strokePt:Pt}
type TextNode = Base & Pose & {type:"text", runs:Run[], fontPt:Pt, align:"left"|"center"|"right"}
type ShapeNode = Base & Pose & {type:"shape", kind:"rect"|"ellipse"|"line", widthMm:Mm,
  heightMm:Mm, radiusMm:Mm, fill:Paint|null, stroke:Paint|null, strokePt:Pt}
type LinkedPanelNode = Base & Pose & {type:"linked_panel", sourceId:Id, widthMm:Mm, heightMm:Mm}
type Panel = {frame:Box, letter:string, labelPt:Pt, offsetMm:Point}
type GroupNode = Base & Pose & {type:"group", children:Id[], panel:Panel|null}
type ScaleBarNode = Base & {type:"scale_bar", panelId:Id, lengthUm:number, unit:"nm"|"µm"|"mm",
  corner:"tl"|"tr"|"bl"|"br", insetMm:Point, ink:Paint, strokePt:Pt, fontPt:Pt}
type SceneNode = IconNode|ParametricMembraneNode|ParametricDnaNode|MicroplateNode|LabwareNode|
  ConnectorNode|TextNode|ShapeNode|LinkedPanelNode|GroupNode|ScaleBarNode
```

- Map key equals node id. At least one layer. Each node occurs once in roots or children, never both. Walk layers, roots and children back to front, depth first, max depth 64. Reject cycles, dangling refs, duplicate IDs and dependency cycles. Inherit visibility by AND, lock by OR, opacity via isolated group compositing. Lock blocks edits, including indirect movement. Resolve dependencies before painting. No scene ordering from map iteration.
- Pose maps local to parent as translate(originMm) × clockwise rotate × positive uniform scale. Origin is top left except the first text baseline at its alignment anchor and explicit spine coordinates relative to origin. World transform is parent × child. Grouping preserves world geometry. Panel frames are non-nested groups, clip children to frame and paint badge last at frame top left + offset. Row-major order by world top, left, ID. Labels use a..z, aa.. or uppercase equivalents. Panel resize changes frame and child positions, compensating type to preserve nominal print pt. No implicit font shrink.
- Spine has 1..256 cubic segments and positive arc length. Closed paths repeat start at last end. Use arc length for spacing. Membrane thickness 0.5..12, head radius 0.1..2, spacing 0.2..6 mm, diameter ≤ thickness and spacing. Dock.iconId refers to an **icon node ID** with membrane_mid port in the same parent, at most one dock per icon. Center a 0.1..20 mm exclusion gap on t × length, wrap closed curves, reject overlapping or out-of-range gaps. Align membrane_mid to that point and extracellular direction to the chosen normal (left = [−dy,dx] for unit tangent, matching SpineFrame.normal). Derive pose on every edit. Detach bakes current pose. DNA is open with pitch 1..40 mm and amplitude 0.1..10 mm. Phase at distance s is 360s/pitch in degrees, second strand adds 130°, rungs every pitch/10.5.
- Plate aspect 127.76/85.48. Grid rows × cols in format order are 2×3, 3×4, 4×6, 6×8, 8×12, 16×24. Exactly format wells, row-major from A1. Only ok carries a number. Missing is blank, overflow hatched, undetermined crossed. Null fill uses slot1 for ok. Bound data require a SigCurve plate snapshot matching format and wells. Fraction is normalized fill or syringe plunger travel. Shapes use local box, line runs between opposite corners and may have one zero dimension. Radius only for rectangles, ≤ half shorter side. Require visible stroke or fill.
- Text uses explicit LF breaks, no auto-wrap. At least one nonempty run. Line advance 1.2 em. Sub/super scale 0.7 with baseline shifts +0.2/−0.35 em. Shape with bundled Arimo faces then STIX Two Math Regular via harfrust. Core supplies resolved positions to every renderer.
- Connector and bar geometry derives in world coordinates, with no independent pose. Anchor only to visible geometry of non-connector, non-bar siblings. Standard ports north/east/south/west at edge centers, icon ports from manifest. Straight joins endpoints, orthogonal uses a midpoint-x dogleg, curve uses outward-normal cubic controls at one third endpoint distance. Tips in kind order are arrow, bar, open circle, dashed arrow, plain and two arrows. Bars require a calibrated PNG panel sibling. Width in local mm = lengthUm / umPerPx × panel.widthMm / nativePx[0]. Transform with panel, reject overflow and format converted value with unit. Do not assume calibration from print DPI.

## 4. Attribution, source snapshots and R-03 storage

```ts
type License = "CC0-1.0"|"PDM-1.0"|"US-Gov-PD"|"MIT"|"BSD-2-Clause"|"BSD-3-Clause"|"CC-BY-3.0"|"CC-BY-4.0"
type Credit = {
  id:Id, title:string, source:string, source_url:string, author:string, spdx:License,
  zero_attribution_eligible:boolean, normalization_tier:"HarmonizeFull"|"HarmonizePreserveShading"|
    "CompositeMultiSlot"|"PreserveVerbatimSanitized",
  sha256_raw:Hash, sha256_norm:Hash, sha256_verbatim:Hash, modifications_history:string[],
  tags:string[], viewBox:[number,number], ports:{name:Id,x:number,y:number}[], notice:string
}
type App = "pstash"|"flowcyto"|"sigcurve"|"pixelogy"
type Selector = {app:App|"local", file:string, kind:"map"|"gate"|"plot"|"plate"|"panel"|"image", key:Id}
type Media = {mime:"image/svg+xml"|"image/png"|"application/json", sha256:Hash,
  bytes:Int, nativePx:Size|null, umPerPx:number|null, embeddedBarVerified:boolean}
type Evidence = {sourceSha256:Hash, rawInputSha256s:Hash[], reproScriptSha256:Hash|null,
  appVersion:string, modality:"plot"|"map"|"plate"|"blot"|"fluorescence"|"brightfield"|"histology"|"em"|"spatial_if"|"other",
  audit:{code:Id,severity:"error"|"warning"}[]|null, media:Media}
type RenderSpec = {preset:Preset, widthMm:Mm, heightMm:Mm, dpi:Int, format:"svg"|"png"|"plate"}
type Source = {selector:Selector, render:RenderSpec, history:Evidence[]}
```

**Credit ledger.** Preserve manifest snake_case exactly. Join iconId to Credit.id and require it in creditIds. Also carry template credits on derived placements. Arrays of IDs, tags and raw hashes that represent sets are unique and sorted. Copy vetted source fields, map tier → normalization_tier and anchor_ports → ports in canonical viewBox coordinates. Record sanitized original and normalized hashes separately. Preserve copyright and license notices. Recompute eligibility using the first three licenses only. US-Gov-PD requires verified NIH Collection 1, HRA remains CC-BY-4.0. Enforce the SVG firewall, R-16 downgrade and trademark gate on every intake. Require silhouette IoU ≥0.94 for a harmonized rendition even when strokes were lifted. Fall back to the sanitized original on a failed check. An untrusted manifest alone cannot establish eligibility.

Retain the entire upstream modifications_history prefix. Append a description on committed derivative changes, never rewrite or truncate history. Undo of artwork appends the inverse indication. The current ledger contains referenced records only. Removing the last use removes that entry from the live set, undo retains its history. Deduplicate by ID, reject conflicting immutable metadata. For each nonzero-credit asset in ID order emit one LF-terminated line `title | author | source_url | spdx | notice | changes`, joining history with ` → `. Require license URL in notice for BY. Preserve all notices in SVG metadata, PDF XMP and accompanying ATTRIBUTION.md. A placed CC-BY-3.0 asset forces the persistent banner even when hidden.

**Provenance.** Source key is document-local. One nonempty ordered history per binding. Source IDs match the owning node. Bound plate refresh updates both wells and evidence in one transaction. Last entry drives the figure. Append on changed evidence only, append prior evidence to undo refresh. Null audit means unavailable. Empty audit means checked without outstanding findings. Match app/kind in registry below. Local/image covers imported raster snapshots. File is a workspace-relative UTF-8 path with slash separators. Reject drive/absolute paths, backslashes, empty, dot or parent components, NUL, symlinks and root escapes. Resolve only within explicitly granted workspace. Never auto-open a bundle's source path. Source hash covers unmodified file bytes. Media hash covers the full-resolution sanitized SVG, lossless PNG or canonical JSON plate object `{format,wells}`. PNG requires positive nativePx, optional positive calibration in µm per rendered source pixel. Other formats use null for both. Embedded bar requires verified upstream evidence. Thumbnail bytes cannot substitute for source-quality media.

**Plain file.** Sniff bytes before extension. All blobs including PNG/PDF and all caches >32 KiB stay outside JSON. Resolve by exact digest from installed verified packs or gitignored `.figsmith-cache/<sha256>` without extension. Missing bytes leave geometry intact and mark unavailable. Hash mismatches quarantine the rendition and block export. Write sidecars first, atomically replace the document last.

**Portable ZIP.** Magic `PK\x03\x04`. Emit lexically sorted regular entries, stored method, 1980-01-01 00:00:00, no comments, encryption, duplicates or extra fields. Paths below are literal except digest placeholders.

| Entry | Required content |
|---|---|
| `scene.figsmith` | Identical canonical bytes |
| `icons/<sha256>.svg` | Every referenced sanitized original and normalized variant, deduplicated |
| `assets/<sha256>` | Every referenced media blob, including retained history. Never implicitly include raw acquisition files |
| `preview/thumbnail.png` | sRGB preview, longest edge 512 px |
| `preview/preview.pdf` | Full-page PDF at artboard size, with credits |

Reject unexpected, absolute, traversal, case-colliding or linked entries, mismatched local/central headers, failed CRCs or digest failures. Bound reads to 32768 entries, 2 GiB total, 32 MiB per scene or media object, 2 MiB per SVG, 128 MiB preview PDF. Check decoded pixel area ≤64 megapixels per image before allocation. Validate before extraction. Re-sanitize vectors and validate licenses offline. Reject incomplete bundle creation. Reopen without network, source files, packs or sidecars and reproduce the same scene. Previews are untrusted and never authoritative.

## 5. Hybrid Tri-Layer Canvas RPC

One Dedicated Worker per web document. One request and one terminal response per positive request ID. For desktop, the native owner performs commits, then sends the accepted snapshot to the worker. The worker cannot write over a newer revision. All wire metadata is JSON. Worker messages use structured clone `{json:string,buffers:ArrayBuffer[]}` with a transfer list in the exact array order. ArrayBuffer never appears inside JSON. No shared WASM memory references survive a call.

```ts
type Failure = {code:"INVALID_INPUT"|"UNSUPPORTED_VERSION"|"REVISION_CONFLICT"|"NOT_FOUND"|
  "LOCKED"|"FORBIDDEN"|"UNAVAILABLE"|"HASH_MISMATCH"|"AUDIT_BLOCKED"|"CANCELLED"|
  "PRIVACY_PIXEL_REDACTED"|"PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED"|"LIMIT"|"IO",
  pointer:string, currentRev:Int|null}
type Stamp = {v:1, id:Int, documentId:Id, rev:Int, cacheEpoch:Int}
type BlobRef = {index:Int, bytes:Int, sha256:Hash, mime:string}
type Target = {format:"svg"|"pdf"|"png"|"tiff", dpi:Int|null}
type Edit = {op:"bind", node:LinkedPanelNode|MicroplateNode, source:Source}|{op:"put", node:SceneNode}|{op:"remove", nodeId:Id}|
  {op:"layers", layers:Layer[]}|{op:"layout", preset:Preset, artboard:Artboard}|
  {op:"theme", theme:Theme}|{op:"title", title:string}|{op:"caption", refs:string[]|null}
type Camera = {world:Box, cssPx:Size, dpr:number}
type Cmd = ["M"|"L",number,number]|["C",number,number,number,number,number,number]|["Z"]
type Draw = {op:"push",opacity:Unit,clip:Point[]|null}|{op:"pop"}|
  {op:"path",id:Id,path:Cmd[],fill:Hex|null,stroke:Hex|null,strokePt:Pt}|
  {op:"sprite",id:Id,key:Hash,box:Box,rotationDeg:number,lod:Int}|
  {op:"tile",id:Id,key:Hash,box:Box,rotationDeg:number,level:Int,x:Int,y:Int}
type Frame = {draw:Draw[],ports:{id:Id,name:Id,point:Point}[],baselines:{id:Id,at:Point}[]}
type Empty = Record<string,never>
type WorkerOps = {
  open:[{file:BlobRef,assets:BlobRef[]},{document:FigSmithDocV1}]
  link:[{nodeId:Id,source:Source,media:BlobRef},{changed:Id[]}]
  asset:[{blob:BlobRef},{stored:Hash}]
  edit:[{edits:Edit[],preview:boolean},{changed:Id[],frame:Frame|null}]
  frame:[{camera:Camera,selected:Id[]},Frame]
  hit:[{at:Point,toleranceMm:Mm},{ids:Id[]}]
  decode:[{key:Hash},{blob:BlobRef}]
  search:[{query:string,zeroOnly:boolean,limit:Int},{items:Hit[]}]
  audit:[{target:Target},Report]
  export:[{target:Target,allowWarnings:boolean},{file:BlobRef,report:Report}]
  save:[{portable:boolean},{file:BlobRef}]
  cancel:[{requestId:Int},{cancelled:boolean}]
  close:[Empty,Empty]
}
type RequestV1 = {[K in keyof WorkerOps]:Stamp & {method:K,params:WorkerOps[K][0]}}[keyof WorkerOps]
type ResponseV1 = {[K in keyof WorkerOps]:Stamp & {method:K} &
  ({ok:true,result:WorkerOps[K][1]}|{ok:false,error:Failure})}[keyof WorkerOps]
```

Rust serde envelope for a frame request follows. Apply the same pattern to each method. The corresponding TS request below is a positive fixture. Responses echo method, id, documentId and epoch, returning the **resulting** revision in rev. Revision and epoch metadata use integers. Numeric precision rules in §1 apply to persisted edits, not transient f64 camera or draw values. The failure pointer is a JSON Pointer or empty string. Errors never echo paths or user data.

```rust
#[derive(serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct RequestV1 {
    v: u8, id: u32, document_id: String, rev: u32, cache_epoch: u32,
    method: Method, params: Params,
}
#[derive(serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "snake_case")]
enum Method { Open, Link, Asset, Edit, Frame, Hit, Decode, Search, Audit, Export, Save, Cancel, Close }
type Params = serde_json::Value; // after duplicate-key guard, decode by Method into a closed DTO
#[derive(serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct FrameParams { camera: Camera, selected: Vec<String> }
#[derive(serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Camera { world: WorldBox, css_px: [u32; 2], dpr: f64 }
#[derive(serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct WorldBox { x: f64, y: f64, w: f64, h: f64 }
```

```json
{"v":1,"id":7,"documentId":"fig1","rev":3,"cacheEpoch":4,"method":"frame","params":{"camera":{"world":{"x":0,"y":0,"w":213,"h":207},"cssPx":[852,828],"dpr":2},"selected":[]}}
```

1. **Core.** Open checks documentId and rev 0, validates assets by hash and builds rstar. BlobRef.index is zero-based, unique and exhaustive. MIME follows media or export format, application/json for plain scenes and application/zip for bundles. Verify bytes and digest before use. Link hydrates a prevalidated node binding from the trusted local adapter only. During insertion stage the matching node and source in a single edit using bind after staging all digest-checked media with asset. Serialize writes, validate entire candidate, reject locked or forged source/credit changes. Resolve new icon credits in core. Edit preview uses the last camera and returns a transient frame without commit. Require a frame request first. Commit returns sorted changed node IDs and null frame. Hit returns frontmost first. Cancel wins only before commit, emits CANCELLED on the original ID. Close drains and releases all resources. Restart session before counter overflow.
2. **Canvas2D.** Camera maps world box to CSS rectangle with equal scales and positive DPR. Backing size is rounded CSS × DPR. Core emits ordered world-mm paths (nonzero fill, round joins/caps), isolated balanced pushes/pops with optional polygon clip and rotated rectangles around their top-left. Paint paper first. Sprite key hashes canonical JSON of [rendered content hash, resolved palette hash, lod]. LOD is next power of two of longest on-screen backing edge clamped to 64..1024. Tile key hashes [media hash,level,x,y], 256 px square tiles, clipped edge tiles, zero-based indices, level 0 full resolution, halve per level. Decode only advertised keys. Return sanitized SVG or PNG bytes via transfer, or desktop GET `figasset://localhost/<key>` scoped to that document. Interactive WASM omits resvg. Use prepared SVG paths and browser decode, lazy-load raster export.
3. **Lifetime.** On supersession increment cacheEpoch, ignore outdated frames and immediately close every stale decode, including late createImageBitmap resolution. Limit to four in flight, reserve bytes before decode, evict LRU first. Charge width × height × 4 bytes, cap WebKit including WKWebView at 96 MiB, others 128 MiB. Close on eviction, invalidation and teardown. Reuse nearest LOD during pan and pinch, request final LOD after 50 ms settle. Stop rAF when clean. OPFS sync handles only in worker, fallback IndexedDB then memory.
4. **Overlay.** Keep roughly 5–30 DOM/SVG controls and one live editor. Use frame baselines and ports at the same camera and version, never DOM text measurements for export. Send whole affected node on commit. On stale edits refetch the authoritative snapshot and offer retry.

## 6. BioSuite loopback v1

R-06 multiplexes `/ws`, Streamable HTTP `/mcp` and `/api/biosuite/*` on **127.0.0.1:47861**. Only a headless instance may use 47862 when Desktop holds 47861. No port scan or wildcard bind. Headless never overwrites Desktop discovery. Desktop writes `~/.figsmith/desktop-runtime.json` under 0700 parent via owner-only 0600 create-new, fsync and rename (Windows owner ACL). Refuse symlinks and foreign ownership. Rotate token at launch. Remove only a matching PID and token on exit.

```ts
type Privacy = "open_local_default"|"metrics_only_redaction"|"airgapped_local_only"
type Runtime = {version:1,app:"figsmith",appVersion:string,pid:Int,startedAt:string,
  wsUrl:"ws://127.0.0.1:47861/ws",mcpHttpUrl:"http://127.0.0.1:47861/mcp",
  handoffToken:Hash,privacyMode:Privacy,protocols:string[]}
type Pull = {protocol:"biosuite-panel-pull-v1",requestId:Id,selector:Selector,render:RenderSpec}
type Transfer = {requestId:Id,selector:Selector,render:RenderSpec,evidence:Evidence,bodyBase64:string}
type Push = {protocol:"figsmith-panel-push-v1",requestId:Id,documentId:Id,baseRev:Int,
  nodeId:Id,layerId:Id,originMm:Point,panel:Transfer}
type Ack = {requestId:Id,documentId:Id,rev:Int,nodeId:Id,status:"inserted"|"updated"|"unchanged"}
type BridgeEvent = {v:1,event:"changed",documentId:Id,rev:Int,changed:Id[]}|
  {v:1,event:"agent_activity",documentId:Id,rev:Int,tool:string,state:"started"|"committed"|"failed"}
```

startedAt is UTC RFC3339 seconds ending Z. handoffToken is 32 random OS bytes encoded as lowercase hex, never a scene digest. protocols lists supported protocol literals sorted. FigSmith advertises push. A producer advertises pull only after implementing it. Peer discovery must verify owner, live PID and literal loopback host plus expected port. Reject userinfo, query, fragment, proxying, redirects and DNS resolution.

| Producer and selector kind | Port | Discovery adapter | Permitted rendition |
|---|---:|---|---|
| pstash / map | 47821 | ~/.pstash/ws-bridge.json with port, token, pid | SVG |
| flowcyto / gate | 47831 | ~/.flowcyto/desktop-runtime.json if present, require authenticated capability | SVG |
| sigcurve / plot or plate | 47841 | ~/.sigcurve/desktop-runtime.json with version "1", pid, wsUrl, handoffToken | SVG or plate JSON respectively |
| pixelogy / panel | 47851 | ~/.pixelogy/desktop-runtime.json with version 1, pid, wsUrl, handoffToken and protocols | PNG or sanitized vector-only SVG |
| local / image | none | explicit local file grant | PNG |

**Admission before parsing.** Require loopback peer. Before auth or reading bodies validate single Host exactly 127.0.0.1, localhost or [::1] with actual port. Origin absent or exactly tauri://localhost, http://tauri.localhost, https://tauri.localhost or HTTP loopback literal/localhost with optional numeric valid port. Reject malformed, duplicate, null or suffix-lookalike headers with 403. Require constant-time comparison of Authorization Bearer token for all endpoints including WS upgrade (401 on failure). Use native transport for authenticated WS. Never put credentials in renderer, URL, log or project. No wildcard CORS. Use no-store and Vary Origin. Cap WS clients at 16, handshake 5 s, idle reads 60 s, ordinary JSON 4 MiB. For Transfer or Push separately cap metadata at 4 MiB, decoded media at 32 MiB and total encoded request at 47 MiB, strict padded standard base64. Reject oversized messages with 413 before allocation.

**Exchange.** All HTTP JSON uses UTF-8. GET `/api/biosuite/status` returns `{app:App|"figsmith",version:1,protocols:string[]}`. POST `/api/biosuite/pull` on an advertising producer takes Pull and returns Transfer. POST `/api/biosuite/push` on FigSmith takes Push and returns Ack. Success 200. Failures use `{error:Failure}` with 400 invalid, 403 denied, 404 missing, 409 stale or conflicting replay, 422 failed validation, 503 unavailable. On WS send the same protocol-tagged JSON requests in text frames and reply `{requestId,ok:true,result}` or `{requestId,ok:false,error}` with the same result/error types. BridgeEvent is server-only, no payload bytes. A revision gap requires resync.

Check echoed selector, dimensions, format, IDs, source hash against the granted file, decoded size, media hash, signature bytes, pixel limits and SVG firewall before committing. New push inserts into the named layer at origin with requested size. Existing node must match binding and layer, preserve its geometry, order, labels and callouts. Replace only evidence through append. Never accept path authority from a sender. First insertion requires a local grant. Replay identical requestId and payload within session returns cached ack without a second write. Different payload with same ID conflicts.

**Refresh.** Try authenticated capability first, then a locally configured allowlisted CLI with verified render capability using argv without a shell, then verified cache. Availability failures allow fallback. Integrity or policy failures stop. To adapt legacy producers, a trusted native adapter may implement the pull interface locally using a verified CLI. A port, old WS handshake or analysis-only CLI does not imply plot support. For example, FlowCyto's legacy canvas WS alone cannot satisfy pull. Tier 3 retains previous hashes and reports cached or stale, missing bytes report missing. Web Studio uses tier 3. Report each requested binding in ID order, preserve failed nodes, commit validated changes once against baseRev. No silent update on file open.

## 7. MCP registry, 38 tools (29 V1 static + 6 Motion Studio + 3 V4 authoring)

R-14 limits the research catalog. These are the only V1 tool names. Publish each `inputSchema` as the object at `inputs[name]` with the registry's `$schema` and `$defs` copied onto it. The container is a registry, not itself an input schema. All inputs are closed JSON Schema 2020-12 objects. Also enforce §§1–6 and the semantic constraints below. No unvalidated SVG, arbitrary patches, URLs, freehand path tool, PDB, slide export, shell tool or policy setter.

### Inputs

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$defs": {
    "id": {"type":"string","pattern":"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$"},
    "rev": {"type":"integer","minimum":0,"maximum":2147483647},
    "mm": {"type":"number","minimum":0.001,"maximum":100000},
    "pt": {"type":"number","minimum":0.001,"maximum":10000},
    "point": {"type":"array","items":{"type":"number","minimum":-100000,"maximum":100000},"minItems":2,"maxItems":2},
    "paint": {"type":"string","pattern":"^(#[0-9A-F]{6}|slot[1-6]|stroke)$"},
    "file": {"type":"string","minLength":1,"maxLength":1024,"pattern":"^(?:vault://)?(?!/)(?!.*(?:^|/)\\.{1,2}(?:/|$))(?!.*//)(?!.*\\/$)[^:\\\\\\x00]+$"},
    "preset": {"enum":["nature-1col","nature-2col","science-1col","science-compact-1col","science-2col","science-3col","cell-1col","cell-2col","cell-graphical-abstract","elsevier-graphical-abstract","pnas","elife","plos-pace","nih-r01","biorxiv","poster-48x36"]},
    "preflightPreset": {"enum":["nature-1col","nature-1.5col","nature-2col","science-1col","science-compact-1col","science-1.5col","science-2col","science-3col","science-double","cell-1col","cell-1.5col","cell-2col","cell-graphical-abstract","plos-1col","plos-1.5col","plos-2col","plos-pace","elsevier-graphical-abstract","pnas","pnas-1col","pnas-2col","elife","elife-1col","elife-2col","nih-r01","nih-r01-half","nih-r01-full","biorxiv","biorxiv-1col","biorxiv-2col","poster-48x36"]},
    "spine": {"type":"object","properties":{"start":{"$ref":"#/$defs/point"},"segments":{"type":"array","items":{"type":"object","properties":{"c1":{"$ref":"#/$defs/point"},"c2":{"$ref":"#/$defs/point"},"end":{"$ref":"#/$defs/point"}},"required":["c1","c2","end"],"additionalProperties":false},"minItems":1,"maxItems":256},"closed":{"type":"boolean"}},"required":["start","segments","closed"],"additionalProperties":false},
    "endpoint": {"type":"object","properties":{"nodeId":{"$ref":"#/$defs/id"},"port":{"$ref":"#/$defs/id"}},"required":["nodeId","port"],"additionalProperties":false},
    "run": {"type":"object","properties":{"text":{"type":"string","minLength":1,"maxLength":4096},"bold":{"type":"boolean"},"italic":{"type":"boolean"},"baseline":{"enum":["normal","sub","super"]},"ink":{"$ref":"#/$defs/paint"}},"required":["text","bold","italic","baseline","ink"],"additionalProperties":false},
    "selector": {"type":"object","properties":{"app":{"type":"string","pattern":"^[a-z0-9][a-z0-9-]{0,63}$"},"file":{"$ref":"#/$defs/file"},"kind":{"enum":["map","gate","plot","plate","panel","image"]},"key":{"$ref":"#/$defs/id"},"artifactId":{"$ref":"#/$defs/id"}},"required":["app","file","kind","key"],"additionalProperties":false},
    "target": {"oneOf":[{"type":"object","properties":{"format":{"enum":["svg","pdf"]},"dpi":{"type":"null"}},"required":["format","dpi"],"additionalProperties":false},{"type":"object","properties":{"format":{"enum":["png","tiff"]},"dpi":{"type":"integer","minimum":1,"maximum":2400}},"required":["format","dpi"],"additionalProperties":false}]},
    "well": {"type":"object","properties":{"value":{"anyOf":[{"type":"number","minimum":-1000000000,"maximum":1000000000},{"type":"null"}]},"status":{"enum":["ok","missing","overflow","undetermined"]},"fill":{"anyOf":[{"$ref":"#/$defs/paint"},{"type":"null"}]}},"required":["value","status","fill"],"additionalProperties":false},
    "motionPreset": {"enum":["tweet-16x9","social-square-1x1","reel-9x16","journal-abstract-16x9","talk-slide-16x9"]},
    "motionBackdrop": {"enum":["paper","obsidian","warm-desk"]},
    "motionEasing": {"enum":["linear","ease_out","ease_in_out","spring"]},
    "motionCamera": {"type":"array","prefixItems":[{"type":"number","minimum":-100000,"maximum":100000},{"type":"number","minimum":-100000,"maximum":100000},{"type":"number","minimum":1,"maximum":8}],"minItems":3,"maxItems":3},
    "motionCitation": {"type":"object","properties":{"title":{"anyOf":[{"type":"string","maxLength":240},{"type":"null"}]},"doi":{"anyOf":[{"type":"string","maxLength":255},{"type":"null"}]}},"required":["title","doi"],"additionalProperties":false},
    "motionSpotlight": {"type":"object","properties":{"nodeIds":{"type":"array","items":{"$ref":"#/$defs/id"},"minItems":1,"maxItems":256,"uniqueItems":true},"dimOpacity":{"type":"number","minimum":0.1,"maximum":1}},"required":["nodeIds","dimOpacity"],"additionalProperties":false},
    "motionBeat": {"type":"object","properties":{"id":{"$ref":"#/$defs/id"},"title":{"type":"string","maxLength":80},"caption":{"type":"string","maxLength":180},"startS":{"type":"number","minimum":0,"maximum":120},"endS":{"type":"number","minimum":0.001,"maximum":120},"camera":{"anyOf":[{"$ref":"#/$defs/motionCamera"},{"type":"null"}]},"spotlight":{"anyOf":[{"$ref":"#/$defs/motionSpotlight"},{"type":"null"}]}},"required":["id","title","caption","startS","endS","camera","spotlight"],"additionalProperties":false},
    "clipRevealDirection": {"enum":["left_to_right","right_to_left","bottom_to_top","top_to_bottom"]},
    "motionAction": {"oneOf":[{"type":"object","properties":{"kind":{"const":"reveal"},"startS":{"type":"number","minimum":0,"maximum":120},"durationS":{"type":"number","minimum":0.001,"maximum":120},"easing":{"$ref":"#/$defs/motionEasing"}},"required":["kind","startS","durationS","easing"],"additionalProperties":false},{"type":"object","properties":{"kind":{"const":"fade_in"},"startS":{"type":"number","minimum":0,"maximum":120},"durationS":{"type":"number","minimum":0.001,"maximum":120},"easing":{"$ref":"#/$defs/motionEasing"},"staggerS":{"type":"number","minimum":0,"maximum":30}},"required":["kind","startS","durationS","easing"],"additionalProperties":false},{"type":"object","properties":{"kind":{"const":"fade_out"},"startS":{"type":"number","minimum":0,"maximum":120},"durationS":{"type":"number","minimum":0.001,"maximum":120},"easing":{"$ref":"#/$defs/motionEasing"},"toOpacity":{"type":"number","minimum":0,"maximum":1},"scaleEnd":{"type":"number","minimum":0.05,"maximum":2},"holdEnd":{"type":"boolean"},"staggerS":{"type":"number","minimum":0,"maximum":30}},"required":["kind","startS","durationS","easing"],"additionalProperties":false},{"type":"object","properties":{"kind":{"const":"move_to"},"startS":{"type":"number","minimum":0,"maximum":120},"durationS":{"type":"number","minimum":0.001,"maximum":120},"easing":{"$ref":"#/$defs/motionEasing"},"dxMm":{"type":"number","minimum":-500,"maximum":500},"dyMm":{"type":"number","minimum":-500,"maximum":500},"fromDxMm":{"type":"number","minimum":-500,"maximum":500},"fromDyMm":{"type":"number","minimum":-500,"maximum":500},"arcMm":{"type":"number","minimum":-500,"maximum":500},"holdEnd":{"type":"boolean"},"staggerS":{"type":"number","minimum":0,"maximum":30}},"required":["kind","startS","durationS","easing","dxMm","dyMm"],"additionalProperties":false},{"type":"object","properties":{"kind":{"const":"clip_reveal"},"startS":{"type":"number","minimum":0,"maximum":120},"durationS":{"type":"number","minimum":0.001,"maximum":120},"easing":{"$ref":"#/$defs/motionEasing"},"direction":{"$ref":"#/$defs/clipRevealDirection"},"staggerS":{"type":"number","minimum":0,"maximum":30}},"required":["kind","startS","durationS","easing"],"additionalProperties":false},{"type":"object","properties":{"kind":{"const":"draw_connector"},"startS":{"type":"number","minimum":0,"maximum":120},"durationS":{"type":"number","minimum":0.001,"maximum":120},"easing":{"$ref":"#/$defs/motionEasing"}},"required":["kind","startS","durationS","easing"],"additionalProperties":false},{"type":"object","properties":{"kind":{"const":"scale_pop"},"startS":{"type":"number","minimum":0,"maximum":120},"durationS":{"type":"number","minimum":0.001,"maximum":120},"easing":{"$ref":"#/$defs/motionEasing"},"fromScale":{"type":"number","minimum":0.05,"maximum":4},"staggerS":{"type":"number","minimum":0,"maximum":30}},"required":["kind","startS","durationS","easing","fromScale"],"additionalProperties":false},{"type":"object","properties":{"kind":{"const":"slide_in"},"startS":{"type":"number","minimum":0,"maximum":120},"durationS":{"type":"number","minimum":0.001,"maximum":120},"easing":{"$ref":"#/$defs/motionEasing"},"offsetMm":{"$ref":"#/$defs/point"}},"required":["kind","startS","durationS","easing","offsetMm"],"additionalProperties":false},{"type":"object","properties":{"kind":{"const":"pulse_highlight"},"startS":{"type":"number","minimum":0,"maximum":120},"durationS":{"type":"number","minimum":0.001,"maximum":120},"easing":{"$ref":"#/$defs/motionEasing"},"strength":{"type":"number","minimum":0,"maximum":1},"staggerS":{"type":"number","minimum":0,"maximum":30}},"required":["kind","startS","durationS","easing","strength"],"additionalProperties":false},{"type":"object","properties":{"kind":{"const":"focus_spotlight"},"startS":{"type":"number","minimum":0,"maximum":120},"durationS":{"type":"number","minimum":0.001,"maximum":120},"easing":{"$ref":"#/$defs/motionEasing"},"dimOpacity":{"type":"number","minimum":0.1,"maximum":1}},"required":["kind","startS","durationS","easing","dimOpacity"],"additionalProperties":false},{"type":"object","properties":{"kind":{"const":"style_toggle"},"startS":{"type":"number","minimum":0,"maximum":120},"durationS":{"type":"number","minimum":0.001,"maximum":120},"easing":{"$ref":"#/$defs/motionEasing"},"to":{"enum":["editorial","studio"]}},"required":["kind","startS","durationS","easing","to"],"additionalProperties":false},{"type":"object","properties":{"kind":{"const":"caption_type"},"startS":{"type":"number","minimum":0,"maximum":120},"durationS":{"type":"number","minimum":0.001,"maximum":120},"easing":{"$ref":"#/$defs/motionEasing"},"beatId":{"$ref":"#/$defs/id"}},"required":["kind","startS","durationS","easing","beatId"],"additionalProperties":false},{"type":"object","properties":{"kind":{"const":"camera_move"},"startS":{"type":"number","minimum":0,"maximum":120},"durationS":{"type":"number","minimum":0.001,"maximum":120},"easing":{"$ref":"#/$defs/motionEasing"},"camera":{"$ref":"#/$defs/motionCamera"}},"required":["kind","startS","durationS","easing","camera"],"additionalProperties":false}]},
    "nodeTrack": {"type":"object","properties":{"nodeId":{"$ref":"#/$defs/id"},"targets":{"type":"array","items":{"$ref":"#/$defs/id"},"minItems":1,"maxItems":128,"uniqueItems":true},"staggerS":{"type":"number","minimum":0,"maximum":30},"actions":{"type":"array","items":{"$ref":"#/$defs/motionAction"},"minItems":1,"maxItems":128}},"required":["actions"],"additionalProperties":false}
  },
  "inputs": {
    "search_icons": {"type":"object","properties":{"query":{"type":"string","minLength":1,"maxLength":4096},"zeroOnly":{"type":"boolean"},"limit":{"type":"integer","minimum":1,"maximum":50}},"required":["query","zeroOnly","limit"],"additionalProperties":false},
    "list_journal_presets": {"type":"object","properties":{},"required":[],"additionalProperties":false},
    "create_journal_plate": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"title":{"type":"string","minLength":1,"maxLength":4096},"preset":{"$ref":"#/$defs/preset"},"heightMm":{"$ref":"#/$defs/mm"},"rows":{"type":"integer","minimum":1,"maximum":16},"cols":{"type":"integer","minimum":1,"maximum":16},"marginMm":{"type":"number","minimum":0,"maximum":100},"gapMm":{"type":"number","minimum":0,"maximum":100}},"required":["documentId","title","preset","heightMm","rows","cols","marginMm","gapMm"],"additionalProperties":false},
    "open_document": {"type":"object","properties":{"file":{"$ref":"#/$defs/file"}},"required":["file"],"additionalProperties":false},
    "get_scene_summary": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"}},"required":["documentId","rev"],"additionalProperties":false},
    "save_document": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"file":{"$ref":"#/$defs/file"},"portable":{"type":"boolean"}},"required":["documentId","rev","file","portable"],"additionalProperties":false},
    "place_icon": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeId":{"$ref":"#/$defs/id"},"layerId":{"$ref":"#/$defs/id"},"originMm":{"$ref":"#/$defs/point"},"iconId":{"$ref":"#/$defs/id"},"widthMm":{"$ref":"#/$defs/mm"},"style":{"enum":["studio","original"]}},"required":["documentId","rev","nodeId","layerId","originMm","iconId","widthMm","style"],"additionalProperties":false},
    "draw_membrane": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeId":{"$ref":"#/$defs/id"},"layerId":{"$ref":"#/$defs/id"},"originMm":{"$ref":"#/$defs/point"},"spine":{"$ref":"#/$defs/spine"},"thicknessMm":{"type":"number","minimum":0.5,"maximum":12},"headRadiusMm":{"type":"number","minimum":0.1,"maximum":2},"spacingMm":{"type":"number","minimum":0.2,"maximum":6},"head":{"$ref":"#/$defs/paint"},"tail":{"$ref":"#/$defs/paint"}},"required":["documentId","rev","nodeId","layerId","originMm","spine","thicknessMm","headRadiusMm","spacingMm","head","tail"],"additionalProperties":false},
    "dock_receptor": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"membraneId":{"$ref":"#/$defs/id"},"iconId":{"$ref":"#/$defs/id"},"t":{"type":"number","minimum":0,"maximum":1},"gapMm":{"type":"number","minimum":0.1,"maximum":20},"side":{"enum":["left","right"]}},"required":["documentId","rev","membraneId","iconId","t","gapMm","side"],"additionalProperties":false},
    "draw_dna": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeId":{"$ref":"#/$defs/id"},"layerId":{"$ref":"#/$defs/id"},"originMm":{"$ref":"#/$defs/point"},"spine":{"$ref":"#/$defs/spine"},"pitchMm":{"type":"number","minimum":1,"maximum":40},"amplitudeMm":{"type":"number","minimum":0.1,"maximum":10},"rungs":{"type":"boolean"},"strands":{"type":"array","items":{"$ref":"#/$defs/paint"},"minItems":2,"maxItems":2}},"required":["documentId","rev","nodeId","layerId","originMm","spine","pitchMm","amplitudeMm","rungs","strands"],"additionalProperties":false},
    "create_microplate": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeId":{"$ref":"#/$defs/id"},"layerId":{"$ref":"#/$defs/id"},"originMm":{"$ref":"#/$defs/point"},"format":{"enum":[6,12,24,48,96,384]},"widthMm":{"$ref":"#/$defs/mm"},"wells":{"type":"array","items":{"$ref":"#/$defs/well"},"minItems":0,"maxItems":384},"binding":{"anyOf":[{"$ref":"#/$defs/selector"},{"type":"null"}]}},"required":["documentId","rev","nodeId","layerId","originMm","format","widthMm","wells","binding"],"additionalProperties":false},
    "draw_labware": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeId":{"$ref":"#/$defs/id"},"layerId":{"$ref":"#/$defs/id"},"originMm":{"$ref":"#/$defs/point"},"widthMm":{"$ref":"#/$defs/mm"},"heightMm":{"$ref":"#/$defs/mm"},"kind":{"enum":["tube","flask","beaker","syringe","dish"]},"fraction":{"type":"number","minimum":0,"maximum":1},"liquid":{"$ref":"#/$defs/paint"}},"required":["documentId","rev","nodeId","layerId","originMm","widthMm","heightMm","kind","fraction","liquid"],"additionalProperties":false},
    "draw_shape": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeId":{"$ref":"#/$defs/id"},"layerId":{"$ref":"#/$defs/id"},"originMm":{"$ref":"#/$defs/point"},"widthMm":{"type":"number","minimum":0,"maximum":100000},"heightMm":{"type":"number","minimum":0,"maximum":100000},"kind":{"enum":["rect","ellipse","line"]},"radiusMm":{"type":"number","minimum":0,"maximum":50000},"fill":{"anyOf":[{"$ref":"#/$defs/paint"},{"type":"null"}]},"stroke":{"anyOf":[{"$ref":"#/$defs/paint"},{"type":"null"}]},"strokePt":{"$ref":"#/$defs/pt"}},"required":["documentId","rev","nodeId","layerId","originMm","widthMm","heightMm","kind","radiusMm","fill","stroke","strokePt"],"additionalProperties":false},
    "add_text_label": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeId":{"$ref":"#/$defs/id"},"layerId":{"$ref":"#/$defs/id"},"originMm":{"$ref":"#/$defs/point"},"runs":{"type":"array","items":{"$ref":"#/$defs/run"},"minItems":1,"maxItems":256},"fontPt":{"$ref":"#/$defs/pt"},"align":{"enum":["left","center","right"]}},"required":["documentId","rev","nodeId","layerId","originMm","runs","fontPt","align"],"additionalProperties":false},
    "connect_nodes": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeId":{"$ref":"#/$defs/id"},"layerId":{"$ref":"#/$defs/id"},"from":{"$ref":"#/$defs/endpoint"},"to":{"$ref":"#/$defs/endpoint"},"kind":{"enum":["activation","inhibition","catalysis","transport","binding","bidirectional"]},"route":{"enum":["straight","orthogonal","curve"]},"stroke":{"$ref":"#/$defs/paint"},"strokePt":{"$ref":"#/$defs/pt"}},"required":["documentId","rev","nodeId","layerId","from","to","kind","route","stroke","strokePt"],"additionalProperties":false},
    "add_scale_bar": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeId":{"$ref":"#/$defs/id"},"layerId":{"$ref":"#/$defs/id"},"panelId":{"$ref":"#/$defs/id"},"lengthUm":{"type":"number","minimum":0.000001,"maximum":1000000000},"unit":{"enum":["nm","µm","mm"]},"corner":{"enum":["tl","tr","bl","br"]},"insetMm":{"$ref":"#/$defs/point"},"ink":{"$ref":"#/$defs/paint"},"strokePt":{"$ref":"#/$defs/pt"},"fontPt":{"$ref":"#/$defs/pt"}},"required":["documentId","rev","nodeId","layerId","panelId","lengthUm","unit","corner","insetMm","ink","strokePt","fontPt"],"additionalProperties":false},
    "link_biosuite_panel": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeId":{"$ref":"#/$defs/id"},"layerId":{"$ref":"#/$defs/id"},"originMm":{"$ref":"#/$defs/point"},"widthMm":{"$ref":"#/$defs/mm"},"heightMm":{"$ref":"#/$defs/mm"},"selector":{"$ref":"#/$defs/selector"},"dpi":{"type":"integer","minimum":1,"maximum":2400},"format":{"enum":["svg","png"]}},"required":["documentId","rev","nodeId","layerId","originMm","widthMm","heightMm","selector","dpi","format"],"additionalProperties":false},
    "refresh_linked_panels": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeIds":{"anyOf":[{"type":"array","items":{"$ref":"#/$defs/id"},"minItems":1,"maxItems":4096,"uniqueItems":true},{"type":"null"}]}},"required":["documentId","rev","nodeIds"],"additionalProperties":false},
    "update_node": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeId":{"$ref":"#/$defs/id"},"change":{"oneOf":[{"type":"object","properties":{"originMm":{"$ref":"#/$defs/point"}},"required":["originMm"],"additionalProperties":false},{"type":"object","properties":{"rotationDeg":{"type":"number","minimum":-180,"maximum":179.999}},"required":["rotationDeg"],"additionalProperties":false},{"type":"object","properties":{"scale":{"type":"number","minimum":0.000001,"maximum":10000}},"required":["scale"],"additionalProperties":false},{"type":"object","properties":{"opacity":{"type":"number","minimum":0,"maximum":1}},"required":["opacity"],"additionalProperties":false},{"type":"object","properties":{"runs":{"type":"array","items":{"$ref":"#/$defs/run"},"minItems":1,"maxItems":256}},"required":["runs"],"additionalProperties":false},{"type":"object","properties":{"fontPt":{"$ref":"#/$defs/pt"}},"required":["fontPt"],"additionalProperties":false},{"type":"object","properties":{"visible":{"type":"boolean"}},"required":["visible"],"additionalProperties":false}]}},"required":["documentId","rev","nodeId","change"],"additionalProperties":false},
    "delete_nodes": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeIds":{"type":"array","items":{"$ref":"#/$defs/id"},"minItems":1,"maxItems":4096,"uniqueItems":true},"cascade":{"type":"boolean"}},"required":["documentId","rev","nodeIds","cascade"],"additionalProperties":false},
    "align_distribute": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"nodeIds":{"type":"array","items":{"$ref":"#/$defs/id"},"minItems":1,"maxItems":4096,"uniqueItems":true},"action":{"enum":["left","center-x","right","top","center-y","bottom","distribute-h","distribute-v"]}},"required":["documentId","rev","nodeIds","action"],"additionalProperties":false},
    "apply_theme": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"paletteId":{"enum":["editorial","classic","nature-pastel","cell-vibrant","okabe-ito","monochrome","dark-presentation"]}},"required":["documentId","rev","paletteId"],"additionalProperties":false},
    "run_reviewer_audit": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"target":{"$ref":"#/$defs/target"}},"required":["documentId","rev","target"],"additionalProperties":false},
    "apply_audit_fixes": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"target":{"$ref":"#/$defs/target"},"fixIds":{"type":"array","items":{"$ref":"#/$defs/id"},"minItems":1,"maxItems":4096,"uniqueItems":true}},"required":["documentId","rev","target","fixIds"],"additionalProperties":false},
    "render_preview_png": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"maxDim":{"type":"integer","minimum":512,"maximum":1024},"overlay":{"enum":["none","bounds","audit_highlights","grid"]}},"required":["documentId","rev","maxDim","overlay"],"additionalProperties":false},
    "simulate_cvd_preview": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"maxDim":{"type":"integer","minimum":512,"maximum":1024},"mode":{"enum":["protanopia","deuteranopia","tritanopia","grayscale"]}},"required":["documentId","rev","maxDim","mode"],"additionalProperties":false},
    "export_figure": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"file":{"$ref":"#/$defs/file"},"target":{"$ref":"#/$defs/target"},"allowWarnings":{"type":"boolean"}},"required":["documentId","rev","file","target","allowWarnings"],"additionalProperties":false},
    "generate_attribution_credit": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"}},"required":["documentId","rev"],"additionalProperties":false},
    "list_motion_presets": {"type":"object","properties":{},"required":[],"additionalProperties":false},
    "configure_motion": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"preset":{"$ref":"#/$defs/motionPreset"},"durationS":{"type":"number","minimum":1,"maximum":120},"seamlessLoop":{"type":"boolean"},"backdrop":{"$ref":"#/$defs/motionBackdrop"},"citation":{"anyOf":[{"$ref":"#/$defs/motionCitation"},{"type":"null"}]}},"required":["documentId","rev","preset","durationS","seamlessLoop","backdrop","citation"],"additionalProperties":false},
    "add_motion_beat": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"beat":{"$ref":"#/$defs/motionBeat"}},"required":["documentId","rev","beat"],"additionalProperties":false},
    "animate_nodes": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"staggerS":{"type":"number","minimum":0,"maximum":30},"tracks":{"type":"array","items":{"$ref":"#/$defs/nodeTrack"},"minItems":1,"maxItems":256}},"required":["documentId","rev","tracks"],"additionalProperties":false},
    "clear_motion": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"scope":{"enum":["all","tracks"]},"nodeIds":{"anyOf":[{"type":"array","items":{"$ref":"#/$defs/id"},"minItems":1,"maxItems":4096,"uniqueItems":true},{"type":"null"}]}},"required":["documentId","rev","scope","nodeIds"],"additionalProperties":false},
    "validate_motion": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"}},"required":["documentId","rev"],"additionalProperties":false},
    "preflight_report": {"type":"object","properties":{"documentId":{"$ref":"#/$defs/id"},"rev":{"$ref":"#/$defs/rev"},"preset":{"anyOf":[{"$ref":"#/$defs/preflightPreset"},{"type":"null"}]},"target":{"anyOf":[{"$ref":"#/$defs/target"},{"type":"null"}]},"outFile":{"anyOf":[{"$ref":"#/$defs/file"},{"type":"null"}]},"requireHandoffV2":{"type":"boolean"}},"required":["documentId","rev"],"additionalProperties":false}
  }
}
```

### Outputs and mutation semantics

```ts
type Hit = {iconId:Id,title:string,spdx:License,viewBox:[number,number],ports:Id[],tier:Credit["normalization_tier"]}
type LinkState = "live"|"cli"|"cached"|"stale"|"missing"|"blocked"
type Summary = {artboard:Artboard,preset:Preset,privacy:Privacy,zeroOnly:boolean,
  nodes:{id:Id,type:SceneNode["type"],bounds:Box,link:LinkState|null}[]}
type Changed = {ids:Id[]}
type Receipt = {sha256:Hash,bytes:Int}
type Preview = Receipt & {mime:"image/png",px:Size}
type Refresh = {items:{nodeId:Id,state:LinkState,before:Hash,after:Hash}[]}
type Credits = {ids:Id[],text:string,strictBanner:boolean}
type Published = Receipt & {target:Target,report:Report,credits:Credits}
type Success<T> = {v:1,documentId:Id|null,rev:Int|null,data:T}
type ToolError = {v:1,error:Failure,report:Report|null,suggestions:Hit[]}
```

Successful calls set isError false. Return Success as canonical JSON in one text content block, mirrored as structuredContent when negotiated. Previews add one MCP image block with mimeType image/png and padded base64 data. Only discovery rows 1–2 return null documentId and rev. Use the resulting rev for all other rows. On domain failure set isError true and return only ToolError in the JSON text block. report is non-null only for AUDIT_BLOCKED. suggestions is empty except unknown icon lookup (up to five verified hits). Protocol errors such as unknown methods use transport errors. No stack traces, paths or credentials.

All names in the table have exactly the input above. Flags are readOnlyHint/destructiveHint/idempotentHint/openWorldHint in order, 1 = true. Local allowlisted operations only. IDs, receipt hashes and order are stable for identical input, state, policy, engine, fonts, catalog, external evidence and encoder versions. Serialize writes against base revision. No generated timestamps, random IDs or locale-dependent sorting. Changed.ids lists affected node IDs including derived dependencies and deletions, unique in UTF-8 order. A changed theme includes all affected nodes. One successful mutation is one undo step. Agent sessions work on a private document branch. Desktop Accept requires unchanged underlying revision, Reject drops the branch. Saving and exporting require independent write grants. Neither is implicit acceptance.

| # | Tool | Flags | Success data and constraints |
|---:|---|---|---|
| 1 | `search_icons` | 1010 | `{items:Hit[]}` installed verified catalog only. Effective zeroOnly = request OR session. Exact ID, exact title, alias/ontology match, prefix, then descending trigram similarity. Tie by ID. Apply limit last |
| 2 | `list_journal_presets` | 1010 | `{items:JournalSpec[]}` all §2 IDs in byte order |
| 3 | `create_journal_plate` | 0000 | Summary. Require unused documentId, valid height and positive inner cells. Layer `main`, row-major groups `panel-1` onward. Default editorial theme |
| 4 | `open_document` | 0010 | Summary. Sniff either file type under read grant. Focus existing open path without replacing edits |
| 5 | `get_scene_summary` | 1010 | Summary. Preorder in paint traversal, world AABBs, null link for unbound nodes |
| 6 | `save_document` | 0000 | Receipt over atomic .figsmith or portable .figsmithz bytes, extension must match. No revision change |
| 7 | `place_icon` | 0000 | Changed. Require verified ID, eligibility and exact aspect. Copy ledger and empty overrides |
| 8 | `draw_membrane` | 0000 | Changed. Cubic backbone, no initial docks |
| 9 | `dock_receptor` | 0000 | Changed. Bind existing receptor node, sorted by t then ID. Reject unsupported port, overlap or second binding |
| 10 | `draw_dna` | 0000 | Changed. Fixed B-DNA constants from §3 |
| 11 | `create_microplate` | 0000 | Changed. Null binding requires full wells. Otherwise require empty wells and fetch exact SigCurve plate |
| 12 | `draw_labware` | 0000 | Changed. Generic silhouettes only |
| 13 | `draw_shape` | 0000 | Changed. Closed primitive set, no injected markup |
| 14 | `add_text_label` | 0000 | Changed. Literal runs only. Preserve requested size and report violations |
| 15 | `connect_nodes` | 0000 | Changed. Require both ports to exist and distinct endpoints |
| 16 | `add_scale_bar` | 0000 | Changed. Require verified calibration, nonnegative insets and room |
| 17 | `link_biosuite_panel` | 0000 | Changed. Require granted source and verified rendition. Use current preset |
| 18 | `refresh_linked_panels` | 0000 | Refresh. Null selects all bindings including plates. Hash fields refer to source file. Unchanged on failure. Return sorted by nodeId |
| 19 | `update_node` | 0010 | Changed. Replace exactly one applicable property. No direct changes to evidence, credits or docked pose |
| 20 | `delete_nodes` | 0100 | Changed. Reject dependent nodes unless cascade. Cascade removes descendants and dependent bars/connectors, detaches surviving dock partners. Never delete source files |
| 21 | `align_distribute` | 0010 | Changed. Unlocked pose siblings, ≥2 for align, ≥3 for distribute. Align to union AABB edge/center. Sort by leading edge then ID, hold outer edges, divide free length equally. Reject negative gaps |
| 22 | `apply_theme` | 0010 | Changed. Set registry theme, preserve per-icon overrides, semantic locks, original variants and linked art |
| 23 | `run_reviewer_audit` | 1010 | Report for exact target. Run all applicable checks, including local FIG-013 |
| 24 | `apply_audit_fixes` | 0000 | `{changed:Changed,report:Report}`. Require current report and target, apply listed safe fixes in finding order, reject conflicting writes, rerun all rules |
| 25 | `render_preview_png` | 1010 | Preview. Longest side maxDim. Draw selected overlay only. Grid = 5 mm. Highlights require current audit |
| 26 | `simulate_cvd_preview` | 1010 | Preview. Single image, same bounds and §8 transform |
| 27 | `export_figure` | 0000 | Published. Enforce final preflight. Output is a locally authorized file and credit sidecar, never return file bytes |
| 28 | `generate_attribution_credit` | 1010 | Credits per §4. Include all credit IDs, sorted, even when text is empty |
| 29 | `list_motion_presets` | 1010 | `{items:MotionPresetSpec[]}` all 5 immutable Motion Studio output presets |
| 30 | `configure_motion` | 0010 | `{durationS,frameCount,preset}`. Create or update top-level `motion` settings preserving compatible beats and tracks |
| 31 | `add_motion_beat` | 0010 | `{beatId,beatCount}`. Upsert one narrative beat by ID, sorted non-overlapping |
| 32 | `animate_nodes` | 0010 | `{nodeIds,actionCount}`. Atomically replace complete node tracks for submitted existing node IDs |
| 33 | `clear_motion` | 0110 | `{removedBeats,removedTracks}`. Remove entire `motion` (`scope="all"`) or selected/all tracks (`scope="tracks"`) |
| 34 | `validate_motion` | 1010 | `{valid,frameCount,durationS,creditCount,issues}`. Structural, timing, loop and attribution export-readiness check |
| 35 | `preflight_report` | 0010 | `osi.preflight/1` structured journal-preset preflight report (`Nature`, `Science`, `Cell`, `PLOS` single/1.5/double-column mm bounds, effective raster DPI floor, >=7 pt font floor, Okabe-Ito CVD pass/fail, `osi-handoff-v2` panel provenance) + optional atomic `outFile` export |
| 36 | `add_data_plot` | 0000 | Add a V4 live data-bound quantitative plot (`scatter`, `volcano`, `dot_plot`, `violin_box`, `kaplan_meier`, `dose_response`, `bar_points`) |
| 37 | `add_protein` | 0000 | Add a V4 parametric 3D protein structure node from PDB or mmCIF atomic coordinates |
| 38 | `add_vector_path` | 0000 | Add a V4 cubic Bézier vector path with optional dash, markers, variable width profile, or calligraphic nib |

Search normalization uses NFC, ASCII lowercase, punctuation and whitespace collapsed to one space, trim edges. Check raw ID first. Use exact normalized aliases including ontology IDs, then title prefix, then positive Jaccard similarity of sets of contiguous three-scalar substrings of normalized query and title, empty union scores zero. No network expansion.

New nodes use supplied nodeId, name = nodeId, visible true, locked false, opacity and scale 1, angle 0, empty creditIds except required assets. Append to layer roots, or for connectors/bars to their common parent's children after checking layer. New source ID equals nodeId. New plates divide width and height after subtracting two margins and intervening gaps. Compute each boundary before rounding. Group origin at cell top left, local frame starts at zero, label offset [1.5,4] mm. Label from preset. Save and export paths use the same file rules as selectors. Reject ungranted overwrite. Require matching .svg, .pdf, .png or .tif extension. Write credit companion at `<file>.ATTRIBUTION.md` when text is nonempty. Verify all outputs before replacing any.

### Privacy barrier, R-18

Enforce policy server-side before work, on every cache read and again before serialization or file handoff. Compose all applicable restrictions, never allow a tool argument to relax them. Unset policy defaults to open_local_default. Malformed config imposes at least metrics_only_redaction. A policy tightening cancels pending incompatible work, revokes grants and purges preview caches. Applies to stdio, HTTP, resource reads, logging, WS forwarding and error paths. Local user-directed viewing is independent of MCP egress.

- **open_local_default** requires a locally approved host and scoped workspace. No telemetry or automatic transfer. A loopback transport alone says nothing about the recipient.
- **metrics_only_redaction** checks the entire document including hidden, clipped, nested, off-page, unresolved and vector linked panels. If any raster or LinkedPanelNode exists, both `render_preview_png` and `simulate_cvd_preview` must return **PRIVACY_PIXEL_REDACTED** before decode, cache lookup or renderer invocation. No crop, thumbnail, wireframe or override exception. Reject unknown media as sensitive. V1 further restricts pure-vector preview to vetted public schematic content without user text or bound values. Deny MCP file output for sensitive content and raw scene reads. Return only aggregate diagnostics, public catalog data and session-safe IDs. Suppress user strings, absolute paths, source hashes, filenames, embedded bytes, clinical metadata and raw arrays. Deny any operation whose declared result cannot be safely projected. Never substitute a fabricated receipt.
- **airgapped_local_only** forbids every non-loopback socket, proxy, redirect, update, download and cloud-backed client. Unknown routing fails with PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED. Permit visual output only to explicitly approved, verified isolated local inference. If metrics restrictions also apply they remain in force. Local audit log is owner-only 0600, metadata only.

## 8. Reviewer #2 report

```ts
type Rule = "FIG-001"|"FIG-002"|"FIG-003"|"FIG-004"|"FIG-005"|"FIG-006"|"FIG-007"|
  "FIG-008"|"FIG-009"|"FIG-010"|"FIG-011"|"FIG-012"|"FIG-013"|"FIG-014"|"FIG-015"
type Severity = "error"|"warning"|"info"
type Metric = {name:Id,value:number,unit:"pt"|"mm"|"mm2"|"dpi"|"ratio"|"deltaE"|"bytes"|"count"|"px",
  relation:"lt"|"gt"|"ne"|"observed",limit:number|null}
type Fix = {id:Id,action:"font_floor"|"stroke_floor"|"resequence"|"isotropic"}
type Finding = {rule:Rule,severity:Severity,code:Id,nodeIds:Id[],boundsMm:Box|null,
  metrics:Metric[],fix:Fix|null}
type Check = {rule:Rule,status:"complete"|"incomplete"|"not_applicable",
  reason:"pending"|"missing_source"|"missing_engine"|"privacy"|"unsupported"|null}
type Report = {v:1,documentId:Id,rev:Int,preset:Preset,target:Target,
  checks:Check[],errors:Finding[],warnings:Finding[],info:Finding[],
  score:Int|null,status:"blocked"|"incomplete"|"review"|"pass"}
```

Always emit 15 checks in rule order. Only incomplete has a non-null reason. Evaluate all printable content recursively, including linked SVG glyphs. Check licenses and provenance even on hidden placements. No applicable objects means not_applicable. Missing evidence for an applicable computation means incomplete unless the row explicitly defines a finding instead. Never display an unavailable scan as passed.

Split findings by severity. Use the uppercase code in the matrix. One finding per rule/code/unique sorted node ID set. Retain worst offending metric per name, ties by earliest traversal. boundsMm is their world AABB union, null for document findings. Sort findings by rule, code then node ID tuple in byte order. Metrics are sorted by name. relation describes the violation, observed uses null limit. Localize in the client. Do not put free text, paths or raw sample values in codes. Compare unrounded measurements before reporting at six decimals (bounds at three). A fix ID is `fix-<rule number>-<ordinal>` with three-digit rule number and one-based decimal ordinal in concatenated errors, warnings, info. Scope fixes to the exact document, revision, target and unchanged evidence. Allow only listed, unlocked native edits.

| Rule | Codes and tests at final physical size | Severity and action |
|---|---|---|
| FIG-001 | SMALL_TYPE if effective pt below minFontPt, NEAR_FLOOR if below minFontPt + 1 otherwise. Multiply nominal pt by accumulated minimum singular scale, including linked viewBox transform. Use parent em for intentional sub/super | Error then warning. font_floor raises editable type to minFontPt + 1 effective |
| FIG-002 | MISSING_GLYPH for unresolved shaped glyph after Arimo and STIX Two Math fallback. FAMILY for nonportable family in linked art | Error for missing, warning for family |
| FIG-003 | LOW_DPI if min(dpiX,dpiY) below minDpi. dpiX = pxWidth × 25.4 / worldWidthMm, likewise Y along image axes. STRETCH if abs(dpiX/dpiY − 1) > 0.02. PLOS_HIGH above 600 on either axis for PLOS. LINE_DPI for raster plot below 600 | Error except LINE_DPI warning. isotropic keeps width and restores intrinsic height |
| FIG-004 | COLOR_PAIR for distinct classes within a shared categorical encoding (including across panels sharing a legend) with simulated ΔE2000 <12 in protan/deutan or <8 in NIH gray. Structural membrane heads and B-DNA strands belong to separate encodings (compare DNA strands internally). Continuous microplate `"ok"` wells are exempt from COLOR_PAIR only when their fill reproduces `oklab_lerp(low, high, clamp((v - min)/(max - min), 0, 1))` within ±1 RGB unit per channel; discrete status classes remain categorical. RED_GREEN runs independently on touching fills, 4-connected adjacent wells (including continuous plates), and paired legends | Error for Nature, Cell and NIH, warning elsewhere. No automatic scientific recolor or palette whitelist |
| FIG-005 | OVERLAP on shaped label boxes with intersection >0.25 mm² or IoU >0.02. CLIP when overflow >0.2 mm. OBSCURED if later opaque shape covers glyph ink | Error. Report both objects where applicable |
| FIG-006 | WIDTH for absolute preset deviation >0.5 mm. HEIGHT above maximum or wrong fixed height. OUTSIDE for geometry beyond paper plus bleed. CAPTION_SPACE above safe height through maximum | Error except CAPTION_SPACE warning |
| FIG-007 | LETTER for repeated, skipped or wrong-case badge. LABEL_SIZE for nonpreset effective pt. GRID for same-row y or same-column x difference strictly between 0.25 and 3.5 mm, comparing nearest projected overlapping frames | LETTER error, others warning. resequence all editable badges in row-major order and reset labelPt |
| FIG-008 | HAIRLINE below 0.25 pt, THIN from 0.25 to below 0.5 pt. CONTRAST below 3, LOW_CONTRAST from 3 to below 4.5. Use minimum (lighter luminance + 0.05)/(darker + 0.05) over background behind glyph ink | HAIRLINE and CONTRAST error, others warning. stroke_floor raises editable stroke to effective 0.5 pt |
| FIG-009 | NO_BAR if fluorescence, brightfield, histology, em or spatial_if lacks calibrated attached bar and verified embedded bar. BAD_BAR for missing calibration, wrong length or clipped bar | Error. Require source calibration |
| FIG-010 | LICENSE for excluded or unknown asset, CREDIT for missing attribution, invalid eligibility or broken change history. CREDITS_PRESENT once for a populated ledger | Error except CREDITS_PRESENT info. Admission may already have rejected the file |
| FIG-011 | HASH_MISMATCH_TAMPERED for cache digest mismatch, SOURCE_MODIFIED_STALE for changed source or raw hash, MISSING_SOURCE_FILE when unavailable, MISSING_MEDIA without renderable bytes | Error for mismatch or missing media, warning for changed or missing source. Missing source with intact portable snapshot is info |
| FIG-012 | UPSTREAM_ERROR or UPSTREAM_WARNING from unresolved source audit. Null upstream audit on a suite binding yields incomplete, unsupported | Retain upstream severity. Resolve in source app |
| FIG-013 | Whole-panel exact & D4 near-duplicate screening across raster panels (`DUPLICATE`), recording reported score and implicated panels. Identical asset hashes are also duplicate candidates | Error requiring review, never a misconduct determination. Without full scanner mark incomplete, missing_engine even if partial matching ran |
| FIG-014 | FORMAT for failed target checks below. SIZE for excess encoded bytes. STEPPED_DOWN if a lower PLOS DPI succeeded | Error except STEPPED_DOWN warning |
| FIG-015 | DISTORTION if abs(scaleX/scaleY − 1) >0.03 for icon or plot. CROSSINGS above four interior connector intersections within a panel or unframed page. CAPTION for set difference from non-null captionPanelRefs | Warning. Exclude shared endpoint contacts |

**Color reference.** Use the exact Viénot 1999 / Brettel 1997 CVD simulation matrix coefficients and tritan split as numeric constants. Decode sRGB to linear, multiply, clamp each component to [0,1], use D65 Lab for CIEDE2000 with unit weights. Gray uses linear Y = 0.2126R + 0.7152G + 0.0722B. Encode back to sRGB for display only. Red means encoded R ≥0.70 and G,B ≤0.25. Green means G ≥0.65 and R,B ≤0.25. Compare touching/overlapping fills and paired legend swatches. The UI and tools share this function.

**Target checks.** Null DPI for SVG and PDF, positive integer DPI for PNG/TIFF within preset bounds. Require positive page size, pixel preset dimensions exactly, lossless imagery, no foreignObject, no remote resources, explicit resolved paints, editable text and credits. SVG uses physical mm and positioned tspans. PDF uses 72 pt/in. For pixel presets require 300 DPI and exact width and height. PLOS publication requires white flattened RGB8 TIFF, LZW, horizontal Predictor=2, no alpha, no layers, 300/450/600 DPI. Measure actual encoded bytes. Try requested rung then only lower rungs in 600 → 450 → 300 order. Report requested target in Report, successful actual target in Published and actual byte count and DPI in STEPPED_DOWN. Fail if 300 still exceeds 10000000 bytes. Never silently downsample source panels for FIG-003. Export regenerates preflight for its exact snapshot and rechecks staged bytes before publishing.

**Gate.** Errors → blocked, else any incomplete → incomplete, else warnings → review, else pass. Score null when any check incomplete, otherwise max(0, 100 − 10 × errors.length − 2 × warnings.length). Only pass or review with explicit allowWarnings may publish. CLI audit exits 4 on blocking errors or incomplete checks, 0 on completed warnings or pass. Export refusal returns AUDIT_BLOCKED and CLI exit 4. Draft save remains available. Score measures these checks only.

## 9. Cross-runtime acceptance fixtures

This empty scene is a canonical byte fixture including one final LF. It contains one empty layer and no external assets.

```json
{
  "artboard": {
    "backgroundHex": "#FFFFFF",
    "bleedMm": 0,
    "heightMm": 135,
    "unit": "mm",
    "widthMm": 183
  },
  "attribution": {},
  "captionPanelRefs": null,
  "documentId": "fig1",
  "journalPreset": "nature-2col",
  "layers": [
    {
      "id": "main",
      "locked": false,
      "name": "Main",
      "roots": [],
      "visible": true
    }
  ],
  "nodes": {},
  "provenance": {},
  "schemaVersion": "figsmith-v1.0.0",
  "theme": {
    "paletteId": "editorial",
    "slots": [
      "#47A3B8",
      "#5B8CD6",
      "#E06A65",
      "#E89C52",
      "#5EB386",
      "#8B7ACC"
    ],
    "stroke": "#233044"
  },
  "title": "Figure 1"
}
```

- Native, WASM and CLI must reproduce these bytes, round-trip all eleven tags with identical world bounds, reject duplicate keys, invalid nulls, cycles and unknown fields. Edit one text run and require ≤3 changed Git lines. Reopen a portable fixture with empty caches and no network. Reject traversal, missing assets and tampered hashes.
- Validate the frame fixture at revision 3. Deliver a decode after epoch 5 and require immediate close. Race two revision-3 commits. Exactly one succeeds at revision 4. Check browser and native exports against identical glyph IDs and print positions.
- At 1200×600 px over 101.6×50.8 mm expect 300 DPI on both axes. At 0.25 µm/px a 50 µm bar spans 200 px or 16.933 mm. Double print width and height, expect 150 DPI, a 33.867 mm bar and FIG-003 under Nature.
- Enumerate precisely 38 input schemas (29 V1 static + 6 Motion Studio + 3 V4 authoring) in both transports. Exercise a valid and invalid payload per tool, check every report contains all 15 unique rules, and test threshold equality on both sides. Reject stale fixes and skipped scans as a publication pass.
- Verify pre-auth 403 before body reads, wrong bearer 401, replay safety, all four producer adapters including unavailable CLI and stale cache. With metrics_only_redaction try both previews for a hidden linked vector, clipped PNG and nested raster. Expect PRIVACY_PIXEL_REDACTED, zero pixel reads, zero image blocks and zero file handoffs. Tighten policy between dispatch and reply. Under airgapped_local_only assert zero non-loopback sockets.
