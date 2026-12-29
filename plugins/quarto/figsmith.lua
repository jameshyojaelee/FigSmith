-- FigSmith Figures-as-Code Quarto / Pandoc Lua filter
-- Intercepts Markdown/Quarto Image nodes ending in `.figsmith` or `.figsmithz`,
-- compiles them deterministically via `figsmith render --format <pdf|svg> --strict-audit`,
-- caches compiled outputs by content SHA-256 in `.figsmith-cache/`, rewrites `img.src`,
-- and propagates figure title / caption / panel metadata.

local path = require("pandoc.path")
local system = require("pandoc.system")
local utils = require("pandoc.utils")

-- ---------------------------------------------------------------------------
-- Pure-Lua 5.4 SHA-256 (zero external tool dependency across Linux/macOS/Win)
-- ---------------------------------------------------------------------------
local SHA256_K = {
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
}

local function rrot32(x, n)
  x = x & 0xffffffff
  return ((x >> n) | (x << (32 - n))) & 0xffffffff
end

local function sha256_hex(msg)
  local len = #msg
  local bit_len = len * 8
  local pad_len = (56 - ((len + 1) % 64)) % 64
  local padded = msg .. "\x80" .. string.rep("\0", pad_len)
    .. string.pack(">I8", bit_len)

  local h0 = 0x6a09e667
  local h1 = 0xbb67ae85
  local h2 = 0x3c6ef372
  local h3 = 0xa54ff53a
  local h4 = 0x510e527f
  local h5 = 0x9b05688c
  local h6 = 0x1f83d9ab
  local h7 = 0x5be0cd19

  local w = {}
  for offset = 1, #padded, 64 do
    for i = 0, 15 do
      w[i + 1] = string.unpack(">I4", padded, offset + i * 4)
    end
    for i = 17, 64 do
      local s0 = rrot32(w[i - 15], 7) ~ rrot32(w[i - 15], 18) ~ (w[i - 15] >> 3)
      local s1 = rrot32(w[i - 2], 17) ~ rrot32(w[i - 2], 19) ~ (w[i - 2] >> 10)
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) & 0xffffffff
    end

    local a, b, c, d, e, f, g, h = h0, h1, h2, h3, h4, h5, h6, h7
    for i = 1, 64 do
      local S1 = rrot32(e, 6) ~ rrot32(e, 11) ~ rrot32(e, 25)
      local ch = (e & f) ~ ((~e & 0xffffffff) & g)
      local temp1 = (h + S1 + ch + SHA256_K[i] + w[i]) & 0xffffffff
      local S0 = rrot32(a, 2) ~ rrot32(a, 13) ~ rrot32(a, 22)
      local maj = (a & b) ~ (a & c) ~ (b & c)
      local temp2 = (S0 + maj) & 0xffffffff

      h = g
      g = f
      f = e
      e = (d + temp1) & 0xffffffff
      d = c
      c = b
      b = a
      a = (temp1 + temp2) & 0xffffffff
    end

    h0 = (h0 + a) & 0xffffffff
    h1 = (h1 + b) & 0xffffffff
    h2 = (h2 + c) & 0xffffffff
    h3 = (h3 + d) & 0xffffffff
    h4 = (h4 + e) & 0xffffffff
    h5 = (h5 + f) & 0xffffffff
    h6 = (h6 + g) & 0xffffffff
    h7 = (h7 + h) & 0xffffffff
  end

  return string.format(
    "%08x%08x%08x%08x%08x%08x%08x%08x",
    h0, h1, h2, h3, h4, h5, h6, h7
  )
end

-- ---------------------------------------------------------------------------
-- Configuration state (populated from document YAML metadata under `figsmith:`)
-- ---------------------------------------------------------------------------
local ALLOWED_FORMATS = {
  pdf = true,
  svg = true,
  png = true,
  eps = true,
  tiff = true,
  tif = true,
  pptx = true,
}

local config = {
  -- Security: binary override is accepted ONLY from host environment `FIGSMITH_BIN`,
  -- never from untrusted document YAML metadata.
  binary = os.getenv("FIGSMITH_BIN") or "figsmith",
  strict_audit = true,
  cache_dir = ".figsmith-cache",
  format = nil,
  dpi = nil,
  packs = {},
}

local function warn(msg)
  if quarto and quarto.log and quarto.log.warning then
    quarto.log.warning(msg)
  else
    io.stderr:write(msg .. "\n")
  end
end

local function reject_leading_dash(val, label)
  if type(val) == "string" and val:sub(1, 1) == "-" then
    error(string.format("[figsmith.lua] Unsafe %s starting with '-': '%s'", label, val))
  end
end

local function reject_unsafe_path_chars(val, label)
  if type(val) ~= "string" or val == "" then
    error(string.format("[figsmith.lua] Invalid %s path", label))
  end
  if val:find("[%z\r\n;|&`$<>(){}]") then
    error(string.format("[figsmith.lua] Unsafe shell/control characters in %s path: '%s'", label, val))
  end
  local norm_slashes = val:gsub("\\", "/")
  for seg in norm_slashes:gmatch("[^/]+") do
    if seg == ".." then
      error(string.format("[figsmith.lua] Path traversal ('..') rejected in %s path: '%s'", label, val))
    end
  end
end

local function validate_format(fmt)
  if type(fmt) ~= "string" then
    error("[figsmith.lua] Invalid figure format (expected string)")
  end
  local norm = fmt:lower()
  reject_leading_dash(norm, "format")
  if not ALLOWED_FORMATS[norm] then
    error(string.format(
      "[figsmith.lua] Unsupported format '%s'. Allowed formats: pdf, svg, png, eps, tiff, tif, pptx",
      tostring(fmt)
    ))
  end
  return norm
end

local function validate_dpi(dpi)
  if dpi == nil or dpi == "" then
    return nil
  end
  local s = tostring(dpi)
  reject_leading_dash(s, "dpi")
  if not s:match("^%d+$") or tonumber(s) < 1 then
    error(string.format("[figsmith.lua] Invalid dpi '%s' (must be a positive integer matching ^%%d+$)", s))
  end
  return s
end

local function meta_bool(val, default_val)
  if val == nil then
    return default_val
  end
  if type(val) == "boolean" then
    return val
  end
  local s = utils.stringify(val):lower()
  if s == "false" or s == "0" or s == "no" then
    return false
  elseif s == "true" or s == "1" or s == "yes" then
    return true
  end
  return default_val
end

local function Meta(meta)
  local fs_meta = meta["figsmith"]
  if not fs_meta or type(fs_meta) ~= "table" then
    return nil
  end
  if fs_meta["binary"] ~= nil then
    warn(
      "[figsmith.lua] Ignoring untrusted document YAML `figsmith.binary` override for security; "
        .. "set host environment variable `FIGSMITH_BIN` instead."
    )
  end
  if fs_meta["strict-audit"] ~= nil then
    config.strict_audit = meta_bool(fs_meta["strict-audit"], true)
  elseif fs_meta["strict_audit"] ~= nil then
    config.strict_audit = meta_bool(fs_meta["strict_audit"], true)
  end
  if fs_meta["cache-dir"] then
    config.cache_dir = utils.stringify(fs_meta["cache-dir"])
  elseif fs_meta["cache_dir"] then
    config.cache_dir = utils.stringify(fs_meta["cache_dir"])
  end
  if fs_meta["format"] then
    config.format = validate_format(utils.stringify(fs_meta["format"]))
  end
  if fs_meta["dpi"] then
    config.dpi = validate_dpi(utils.stringify(fs_meta["dpi"]))
  end
  if fs_meta["packs"] then
    for _, p in ipairs(fs_meta["packs"]) do
      local pack_str = utils.stringify(p)
      reject_leading_dash(pack_str, "pack path")
      reject_unsafe_path_chars(pack_str, "pack")
      table.insert(config.packs, pack_str)
    end
  end
  return nil
end

-- ---------------------------------------------------------------------------
-- Helpers
-- ---------------------------------------------------------------------------
local function is_figsmith_src(src)
  if not src or src == "" then
    return false
  end
  local lower = src:lower()
  return lower:sub(-9) == ".figsmith" or lower:sub(-10) == ".figsmithz"
end

local function file_exists(filepath)
  local f = io.open(filepath, "rb")
  if f then
    f:close()
    return true
  end
  return false
end

local function read_all_bytes(filepath)
  local f, err = io.open(filepath, "rb")
  if not f then
    return nil, err
  end
  local data = f:read("*a")
  f:close()
  return data, nil
end

local function write_all_bytes(filepath, data)
  local f, err = io.open(filepath, "wb")
  if not f then
    return false, err
  end
  f:write(data)
  f:close()
  return true, nil
end

local function resolve_target_format(img)
  if img.attributes and img.attributes["format"] and img.attributes["format"] ~= "" then
    return img.attributes["format"]:lower()
  end
  if config.format and config.format ~= "" then
    return config.format
  end
  if quarto and quarto.doc and quarto.doc.is_format then
    if quarto.doc.is_format("pdf") or quarto.doc.is_format("latex")
      or quarto.doc.is_format("beamer") or quarto.doc.is_format("typst") then
      return "pdf"
    end
    if quarto.doc.is_format("html") or quarto.doc.is_format("revealjs") then
      return "svg"
    end
  end
  local fmt = (FORMAT or "html"):lower()
  if fmt:match("latex") or fmt:match("pdf") or fmt:match("beamer")
    or fmt:match("typst") or fmt:match("context") then
    return "pdf"
  end
  return "svg"
end

local function extension_for_format(fmt)
  if fmt == "tiff" then
    return "tif"
  end
  return fmt
end

local function get_project_root()
  local cwd = (system and system.get_working_directory and system.get_working_directory()) or "."
  local root = nil
  if quarto and quarto.project and quarto.project.directory and quarto.project.directory ~= "" then
    root = quarto.project.directory
  elseif PANDOC_STATE and PANDOC_STATE.input_files and PANDOC_STATE.input_files[1] then
    local input_dir = path.directory(PANDOC_STATE.input_files[1])
    if input_dir and input_dir ~= "" and input_dir ~= "." then
      root = input_dir
    end
  end
  if not root then
    root = cwd
  end
  if not path.is_absolute(root) then
    root = path.join({ cwd, root })
  end
  return path.normalize(root)
end

local function is_confined_to_root(abs_target, abs_root)
  local t = path.normalize(abs_target):gsub("\\", "/")
  local r = path.normalize(abs_root):gsub("\\", "/")
  if r:sub(-1) == "/" and #r > 1 then
    r = r:sub(1, -2)
  end
  if t == r then
    return true
  end
  local prefix = (r == "/") and "/" or (r .. "/")
  return t:sub(1, #prefix) == prefix
end

local function confine_path_to_root(candidate, root_dir, label)
  if type(candidate) ~= "string" or candidate == "" or candidate:find("\0", 1, true) then
    error(string.format("[figsmith.lua] Invalid %s path", label))
  end
  reject_unsafe_path_chars(candidate, label)
  local abs_cand = candidate
  if not path.is_absolute(abs_cand) then
    abs_cand = path.join({ root_dir, abs_cand })
  end
  abs_cand = path.normalize(abs_cand)
  if not is_confined_to_root(abs_cand, root_dir) then
    error(string.format(
      "[figsmith.lua] Security violation: %s path '%s' escapes project root '%s'",
      label, candidate, root_dir
    ))
  end
  local ok_lfs, lfs = pcall(require, "lfs")
  if ok_lfs and lfs and lfs.symlinkattributes then
    local lattr = lfs.symlinkattributes(abs_cand)
    if lattr and lattr.mode == "link" then
      local target = lattr.target
      if type(target) == "string" and target ~= "" then
        local resolved_target = path.is_absolute(target)
          and path.normalize(target)
          or path.normalize(path.join({ path.directory(abs_cand), target }))
        if not is_confined_to_root(resolved_target, root_dir) then
          error(string.format(
            "[figsmith.lua] Security violation: symlinked %s path '%s' escapes project root '%s'",
            label, candidate, root_dir
          ))
        end
      else
        error(string.format("[figsmith.lua] Security violation: refusing unresolved symlink for %s '%s'", label, candidate))
      end
    end
  end
  return abs_cand
end

local function split_path_segments(p)
  local norm = path.normalize(p):gsub("\\", "/")
  local parts = {}
  for seg in norm:gmatch("[^/]+") do
    if seg ~= "." then
      table.insert(parts, seg)
    end
  end
  return parts
end

local function relative_path(abs_target, abs_base)
  local t_parts = split_path_segments(abs_target)
  local b_parts = split_path_segments(abs_base)
  local i = 1
  while i <= #t_parts and i <= #b_parts and t_parts[i] == b_parts[i] do
    i = i + 1
  end
  local rel = {}
  for _ = i, #b_parts do
    table.insert(rel, "..")
  end
  for j = i, #t_parts do
    table.insert(rel, t_parts[j])
  end
  if #rel == 0 then
    return "."
  end
  return table.concat(rel, "/")
end

local function get_output_base_dir(project_root)
  local cwd = (system and system.get_working_directory and system.get_working_directory()) or project_root
  if PANDOC_STATE and PANDOC_STATE.output_file and PANDOC_STATE.output_file ~= "" then
    local out_dir = path.directory(PANDOC_STATE.output_file)
    if out_dir and out_dir ~= "" and out_dir ~= "." then
      return path.normalize(path.is_absolute(out_dir) and out_dir or path.join({ cwd, out_dir }))
    end
  end
  if PANDOC_STATE and PANDOC_STATE.input_files and PANDOC_STATE.input_files[1] then
    local in_dir = path.directory(PANDOC_STATE.input_files[1])
    if in_dir and in_dir ~= "" and in_dir ~= "." then
      return path.normalize(path.is_absolute(in_dir) and in_dir or path.join({ cwd, in_dir }))
    end
  end
  return project_root
end

local function resolve_source_path(src, project_root)
  if type(src) ~= "string" or src == "" or src:find("\0", 1, true) then
    error("[figsmith.lua] Invalid figure source path")
  end
  local candidates = {}
  if PANDOC_STATE and PANDOC_STATE.input_files and PANDOC_STATE.input_files[1] then
    local input_dir = path.directory(PANDOC_STATE.input_files[1])
    if input_dir and input_dir ~= "" then
      table.insert(candidates, path.join({ input_dir, src }))
    end
  end
  table.insert(candidates, src)
  table.insert(candidates, path.join({ project_root, src }))

  local first_confined = nil
  for _, cand in ipairs(candidates) do
    local ok, confined = pcall(confine_path_to_root, cand, project_root, "figure source")
    if ok then
      if not first_confined then
        first_confined = confined
      end
      if file_exists(confined) then
        return confined
      end
    end
  end
  if first_confined then
    return first_confined
  end
  return confine_path_to_root(src, project_root, "figure source")
end

local function pack_cache_fingerprint(pack_path)
  local ok_lfs, lfs = pcall(require, "lfs")
  if ok_lfs and lfs and lfs.attributes then
    local attr = lfs.attributes(pack_path)
    if attr then
      return string.format("%s|mtime=%s|size=%s", pack_path, tostring(attr.modification or 0), tostring(attr.size or 0))
    end
  end
  local f = io.open(pack_path, "rb")
  if f then
    local size = f:seek("end") or 0
    f:seek("set", 0)
    local head = f:read(4096) or ""
    local tail = ""
    if size > 4096 then
      f:seek("set", math.max(0, size - 4096))
      tail = f:read(4096) or ""
    end
    f:close()
    return string.format("%s|size=%d|sig=%s", pack_path, size, sha256_hex(head .. "\0" .. tail):sub(1, 16))
  end
  return pack_path .. "|missing"
end

local function extract_scene_metadata(raw_bytes)
  if not raw_bytes or raw_bytes:sub(1, 1) ~= "{" then
    return nil
  end
  if pandoc and pandoc.json and pandoc.json.decode then
    local ok, decoded = pcall(pandoc.json.decode, raw_bytes)
    if ok and type(decoded) == "table" then
      return decoded
    end
  end
  return nil
end

local function ensure_dir(dir)
  if system and system.make_directory then
    system.make_directory(dir, true)
  end
end

local function remove_dir_recursive(dir)
  if system and system.remove_directory then
    pcall(system.remove_directory, dir, true)
  else
    pcall(os.remove, dir)
  end
end

-- ---------------------------------------------------------------------------
-- Image node filter
-- ---------------------------------------------------------------------------
local function Image(img)
  if not is_figsmith_src(img.src) then
    return nil
  end

  local orig_src = img.src
  local project_root = get_project_root()
  local src_path = resolve_source_path(orig_src, project_root)
  local raw_bytes, read_err = read_all_bytes(src_path)
  if not raw_bytes then
    error(string.format("[figsmith.lua] Unable to read figure '%s': %s", src_path, tostring(read_err)))
  end

  local fmt = validate_format(resolve_target_format(img))
  local ext = extension_for_format(fmt)
  local strict = config.strict_audit
  if img.attributes and img.attributes["strict-audit"] ~= nil then
    strict = meta_bool(img.attributes["strict-audit"], strict)
  end
  local dpi = validate_dpi((img.attributes and img.attributes["dpi"]) or config.dpi)

  local confined_packs = {}
  local pack_fingerprints = {}
  for _, pack in ipairs(config.packs) do
    reject_leading_dash(pack, "pack path")
    local confined_pack = confine_path_to_root(pack, project_root, "pack")
    reject_leading_dash(confined_pack, "pack path")
    table.insert(confined_packs, confined_pack)
    table.insert(pack_fingerprints, pack_cache_fingerprint(confined_pack))
  end

  -- Content-addressed cache key covering scene bytes, render options, and pack mtime/size
  local key_material = table.concat({
    raw_bytes,
    "\0fmt=", fmt,
    "\0strict=", strict and "1" or "0",
    "\0dpi=", tostring(dpi or "300"),
    "\0packs=", table.concat(pack_fingerprints, ";"),
  })
  local content_hash = sha256_hex(key_material)
  local stem = path.split_extension(path.filename(src_path))
  reject_leading_dash(config.cache_dir, "cache-dir")
  local cache_root = confine_path_to_root(config.cache_dir, project_root, "cache-dir")
  reject_leading_dash(cache_root, "cache-dir")
  ensure_dir(cache_root)

  local cached_filename = string.format("%s-%s.%s", stem, content_hash:sub(1, 16), ext)
  local cached_path = path.join({ cache_root, cached_filename })

  if not file_exists(cached_path) then
    local nonce = string.format("%06x", math.floor((os.clock() * 1e6) % 0xffffff))
    local stage_dir = path.join({ cache_root, "stage-" .. content_hash:sub(1, 12) .. "-" .. nonce })
    reject_leading_dash(stage_dir, "stage-dir")
    ensure_dir(stage_dir)

    local args = { "render", "--format", fmt, "--out-dir", stage_dir, "--json" }
    if strict then
      table.insert(args, "--strict-audit")
    end
    if dpi and dpi ~= "" then
      table.insert(args, "--dpi")
      table.insert(args, dpi)
    end
    for _, pack in ipairs(confined_packs) do
      table.insert(args, "--pack")
      table.insert(args, pack)
    end
    table.insert(args, "--")
    table.insert(args, src_path)

    local ok, stdout_or_err = pcall(pandoc.pipe, config.binary, args, "")
    if not ok then
      remove_dir_recursive(stage_dir)
      error(string.format(
        "[figsmith.lua] `figsmith render` failed for '%s' (format=%s, strict=%s):\n%s",
        src_path, fmt, tostring(strict), tostring(stdout_or_err)
      ))
    end

    local staged_output = path.join({ stage_dir, stem .. "." .. ext })
    local rendered_bytes, stage_err = read_all_bytes(staged_output)
    if not rendered_bytes then
      remove_dir_recursive(stage_dir)
      error(string.format(
        "[figsmith.lua] Expected compiled artifact '%s' was not produced: %s",
        staged_output, tostring(stage_err)
      ))
    end
    local tmp_cache_path = cached_path .. ".tmp-" .. nonce
    local wrote, write_err = write_all_bytes(tmp_cache_path, rendered_bytes)
    os.remove(staged_output)
    remove_dir_recursive(stage_dir)
    if not wrote then
      pcall(os.remove, tmp_cache_path)
      error(string.format(
        "[figsmith.lua] Failed writing cache artifact '%s': %s",
        cached_path, tostring(write_err)
      ))
    end
    local renamed = os.rename(tmp_cache_path, cached_path)
    if not renamed then
      -- Another parallel Quarto worker may have won the race; fall back to existing or direct write.
      if not file_exists(cached_path) then
        local fallback_ok, fallback_err = write_all_bytes(cached_path, rendered_bytes)
        pcall(os.remove, tmp_cache_path)
        if not fallback_ok then
          error(string.format(
            "[figsmith.lua] Failed finalizing cache artifact '%s': %s",
            cached_path, tostring(fallback_err)
          ))
        end
      else
        pcall(os.remove, tmp_cache_path)
      end
    end
  end

  -- Rewrite image src to a portable relative path (never leak host-specific absolute paths)
  local output_base_dir = get_output_base_dir(project_root)
  img.src = relative_path(cached_path, output_base_dir)

  -- Propagate scene metadata (title, alt text, panel labels) without overwriting author overrides
  local scene = extract_scene_metadata(raw_bytes)
  img.attributes["data-figsmith-source"] = orig_src
  img.attributes["data-figsmith-input"] = relative_path(src_path, project_root)
  img.attributes["data-figsmith-sha256"] = content_hash

  if scene then
    if type(scene.title) == "string" and scene.title ~= "" then
      if (not img.attributes["fig-alt"] or img.attributes["fig-alt"] == "") then
        img.attributes["fig-alt"] = scene.title
      end
      if (not img.title or img.title == "") then
        img.title = scene.title
      end
      if #img.caption == 0 then
        img.caption = { pandoc.Str(scene.title) }
      end
    end
    if type(scene.journalPreset) == "string" and scene.journalPreset ~= "" then
      img.attributes["data-figsmith-preset"] = scene.journalPreset
    end
    if type(scene.captionPanelRefs) == "table" and #scene.captionPanelRefs > 0 then
      local refs = {}
      for _, r in ipairs(scene.captionPanelRefs) do
        table.insert(refs, tostring(r))
      end
      img.attributes["data-figsmith-panels"] = table.concat(refs, ",")
    end
  end

  return img
end

return {
  { Meta = Meta },
  { Image = Image },
}
