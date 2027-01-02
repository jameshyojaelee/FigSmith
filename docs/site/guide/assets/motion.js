/* ============================================================================
   FigSmith Guide: shared motion layer
   Gliding segmented thumbs, scroll progress, FLIP filtering, view transitions,
   syntax tokens and changed-line washes. With reduced motion on, every helper
   lands on its final state at once.
   Exposes window.FIGSMITH_GUIDE.motion. No dependencies.
   ============================================================================ */
(function () {
  'use strict';

  const NS = (window.FIGSMITH_GUIDE = window.FIGSMITH_GUIDE || {});
  const query = window.matchMedia('(prefers-reduced-motion: reduce)');
  const SNAP = 'cubic-bezier(0.22, 1, 0.36, 1)';

  function reducedMotion() {
    return query.matches;
  }

  /* ---- Gliding thumb ------------------------------------------------------
     Watches aria-pressed / aria-selected, so the code that owns the buttons
     needs no changes. Works on .segmented (guide) and .seg-group (showcase). */
  function addThumb(group) {
    if (group.querySelector(':scope > .seg-thumb')) return;
    const thumb = document.createElement('span');
    thumb.className = 'seg-thumb';
    thumb.setAttribute('aria-hidden', 'true');
    group.prepend(thumb);
    group.classList.add('has-thumb');
    let placed = false;

    function place(glide) {
      const on = group.querySelector('button[aria-pressed="true"], button[aria-selected="true"]');
      if (!on || !on.offsetWidth) {
        placed = false;
        thumb.style.opacity = '0';
        return;
      }
      thumb.classList.toggle('glide', glide && placed && !reducedMotion());
      thumb.style.width = on.offsetWidth + 'px';
      thumb.style.height = on.offsetHeight + 'px';
      thumb.style.transform = 'translate(' + on.offsetLeft + 'px, ' + on.offsetTop + 'px)';
      thumb.style.opacity = '1';
      placed = true;
    }

    new MutationObserver(function () { place(true); }).observe(group, {
      attributes: true,
      childList: true,
      subtree: true,
      attributeFilter: ['aria-pressed', 'aria-selected'],
    });
    const sizes = new ResizeObserver(function () { place(false); });
    sizes.observe(group);
    group.querySelectorAll('button').forEach(function (b) { sizes.observe(b); });
    place(false);
  }

  /* ---- Scroll progress and current nav link ------------------------------ */
  let railReady = false;
  function initRail() {
    const rails = Array.from(document.querySelectorAll('.progress-rail'));
    const links = Array.from(document.querySelectorAll('.nav-links a[href^="#"]'));
    if (railReady || (!rails.length && !links.length)) return;
    railReady = true;
    const targets = links
      .map(function (a) { return { link: a, el: document.getElementById(a.hash.slice(1)) }; })
      .filter(function (t) { return t.el; });
    let queued = false;

    function update() {
      queued = false;
      const max = document.documentElement.scrollHeight - window.innerHeight;
      const f = max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0;
      rails.forEach(function (r) { r.style.transform = 'scaleX(' + f + ')'; });
      const line = window.innerHeight * 0.35;
      let current = null;
      let best = -Infinity;
      targets.forEach(function (t) {
        const top = t.el.getBoundingClientRect().top;
        if (top <= line && top > best) { best = top; current = t.link; }
      });
      targets.forEach(function (t) {
        if (t.link === current) t.link.setAttribute('aria-current', 'location');
        else t.link.removeAttribute('aria-current');
      });
    }
    function queue() {
      if (queued) return;
      queued = true;
      requestAnimationFrame(update);
    }
    window.addEventListener('scroll', queue, { passive: true });
    window.addEventListener('resize', queue);
    update();
  }

  /* ---- One-time reveal for .reveal blocks below the fold ----------------- */
  function initReveal(root) {
    const els = Array.from(root.querySelectorAll('.reveal:not([data-revealed])'));
    if (!els.length || reducedMotion() || !('IntersectionObserver' in window)) return;
    document.documentElement.classList.add('js-reveal');
    els.forEach(function (el) {
      el.dataset.revealed = '';
      if (el.getBoundingClientRect().top < window.innerHeight * 0.92) return;
      el.classList.add('reveal-pending');
      onFirstView(el, function () { el.classList.remove('reveal-pending'); }, 0);
    });
  }

  /* Run fn once, the first time el is in view. Returns a cancel function. */
  function onFirstView(el, fn, threshold) {
    if (!el) return function () {};
    if (!('IntersectionObserver' in window)) { fn(el); return function () {}; }
    const io = new IntersectionObserver(function (entries) {
      if (!entries.some(function (e) { return e.isIntersecting; })) return;
      io.disconnect();
      fn(el);
    }, { threshold: threshold === undefined ? 0.35 : threshold });
    io.observe(el);
    return function () { io.disconnect(); };
  }

  /* ---- FLIP filter --------------------------------------------------------
     Shows the items for which keep(item) is true. Survivors slide to their new
     cells, the rest fade where they stood. A second call mid-flight redirects
     from the current position. Returns the number shown. The container must be
     a positioned element (.vignette-grid is). */
  function flipFilter(container, items, keep) {
    const list = Array.from(typeof items === 'string' ? container.querySelectorAll(items) : items);
    const apply = function () {
      return list.reduce(function (n, el) {
        el.hidden = !keep(el);
        return n + (el.hidden ? 0 : 1);
      }, 0);
    };
    if (reducedMotion() || !container.animate) return apply();

    container.querySelectorAll(':scope > .flip-ghost').forEach(function (g) { g.remove(); });
    const before = new Map();
    list.forEach(function (el) { if (!el.hidden) before.set(el, el.getBoundingClientRect()); });
    list.forEach(function (el) { if (el._flip) { el._flip.cancel(); el._flip = null; } });
    const shown = apply();
    const origin = container.getBoundingClientRect();

    list.forEach(function (el) {
      const from = before.get(el);
      if (!el.hidden) {
        const to = el.getBoundingClientRect();
        el._flip = from
          ? el.animate(
              [{ transform: 'translate(' + (from.left - to.left) + 'px, ' + (from.top - to.top) + 'px)' }, { transform: 'none' }],
              { duration: 360, easing: SNAP })
          : el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 220, delay: 90, fill: 'backwards', easing: 'ease-out' });
      } else if (from) {
        const ghost = el.cloneNode(true);
        ghost.hidden = false;
        ghost.inert = true;
        ghost.removeAttribute('id');
        ghost.querySelectorAll('[id]').forEach(function (n) { n.removeAttribute('id'); });
        ghost.classList.add('flip-ghost');
        ghost.style.left = from.left - origin.left - container.clientLeft + 'px';
        ghost.style.top = from.top - origin.top - container.clientTop + 'px';
        ghost.style.width = from.width + 'px';
        ghost.style.height = from.height + 'px';
        container.append(ghost);
        ghost.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 130, fill: 'forwards' }).onfinish = function () { ghost.remove(); };
      }
    });
    return shown;
  }

  /* ---- View transitions ---------------------------------------------------
     runViewTransition('theme', update, { origin: button }) opens the new theme
     as a circle from the button. runViewTransition('reader', update) morphs the
     element named view-transition-name: vignette-title. Without support, or with
     reduced motion, update() simply runs. Resolves when everything has settled. */
  let live = 0;
  function runViewTransition(name, update, opts) {
    const o = opts || {};
    if (reducedMotion() || !document.startViewTransition || document.hidden) {
      update();
      return Promise.resolve();
    }
    const html = document.documentElement;
    const id = ++live;
    html.classList.remove('vt-theme', 'vt-reader');
    html.classList.add('vt-active', 'vt-' + name);
    const vt = document.startViewTransition(update);

    vt.ready.then(function () {
      if (name !== 'theme') return;
      let x = window.innerWidth - 40;
      let y = 30;
      if (o.origin && o.origin.getBoundingClientRect) {
        const r = o.origin.getBoundingClientRect();
        x = r.left + r.width / 2;
        y = r.top + r.height / 2;
      } else if (o.origin) {
        x = o.origin.x;
        y = o.origin.y;
      }
      const radius = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));
      html.animate(
        { clipPath: ['circle(0 at ' + x + 'px ' + y + 'px)', 'circle(' + radius + 'px at ' + x + 'px ' + y + 'px)'] },
        { duration: 480, easing: 'cubic-bezier(0.5, 0, 0.2, 1)', pseudoElement: '::view-transition-new(root)' });
    }).catch(function () {});

    return vt.finished.catch(function () {}).then(function () {
      if (id === live) html.classList.remove('vt-active', 'vt-' + name);
    });
  }

  /* ---- Syntax tokens ------------------------------------------------------
     highlightCode(source, lang) returns escaped HTML with .tok-* spans.
     lang: 'shell' (default), 'json', 'js', 'python', 'yaml'. */
  function esc(s) {
    return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  const STR = '"(?:[^"\\\\\\n]|\\\\.)*"|\'(?:[^\'\\\\\\n]|\\\\.)*\'';
  const GRAMMAR = {
    shell: [
      ['com', '(?:^|(?<=\\s))#[^\\n]*'],
      ['str', STR],
      ['flg', '(?<=\\s)--?[A-Za-z][\\w-]*'],
      ['fn', '(?:^|(?<=\\n)|(?<=&&\\s)|(?<=\\|\\s))(?:\\$ )?(?:npx|npm|figsmith|git|shasum|xattr|curl|bash|sh|make|quarto|typst|docker|cd)\\b'],
      ['num', '(?<=[\\s=])\\d+(?:\\.\\d+)?\\b'],
    ],
    json: [
      ['flg', '"(?:[^"\\\\\\n]|\\\\.)*"(?=\\s*:)'],
      ['str', STR],
      ['kw', '\\b(?:true|false|null)\\b'],
      ['num', '-?\\b\\d+(?:\\.\\d+)?\\b'],
    ],
    js: [
      ['com', '//[^\\n]*'],
      ['str', STR + '|`[^`]*`'],
      ['kw', '\\b(?:const|let|import|from|export|await|async|function|return|new|if|else|for|of|true|false|null)\\b'],
      ['fn', '\\b[A-Za-z_]\\w*(?=\\()'],
      ['num', '\\b\\d+(?:\\.\\d+)?\\b'],
    ],
    python: [
      ['com', '#[^\\n]*'],
      ['str', STR],
      ['kw', '\\b(?:import|from|as|def|return|with|for|in|if|else|True|False|None)\\b'],
      ['fn', '\\b[A-Za-z_]\\w*(?=\\()'],
      ['num', '\\b\\d+(?:\\.\\d+)?\\b'],
    ],
    yaml: [
      ['com', '#[^\\n]*'],
      ['flg', '(?:^|(?<=\\n))\\s*(?:- )?[\\w.-]+(?=:)'],
      ['str', STR],
      ['num', '(?<=\\s)\\d+(?:\\.\\d+)?\\b'],
    ],
  };
  const compiled = {};
  function highlightCode(source, lang) {
    const key = GRAMMAR[lang] ? lang : 'shell';
    const g = GRAMMAR[key];
    const re = (compiled[key] = compiled[key] ||
      new RegExp(g.map(function (r) { return '(' + r[1] + ')'; }).join('|'), 'g'));
    const src = String(source);
    let out = '';
    let last = 0;
    for (const m of src.matchAll(re)) {
      if (!m[0]) continue;
      const i = m.slice(1).findIndex(function (v) { return v !== undefined; });
      out += esc(src.slice(last, m.index)) + '<span class="tok-' + g[i][0] + '">' + esc(m[0]) + '</span>';
      last = m.index + m[0].length;
    }
    return out + esc(src.slice(last));
  }

  /* Set a code block and wash the lines that differ from what it showed before. */
  function setCode(codeEl, source, lang) {
    const old = codeEl._source === undefined ? null : new Set(codeEl._source.split('\n'));
    codeEl._source = source;
    codeEl.innerHTML = source.split('\n').map(function (line) {
      const html = highlightCode(line, lang);
      return old && line.trim() && !old.has(line) && !reducedMotion()
        ? '<span class="diff-wash">' + html + '</span>'
        : html;
    }).join('\n');
  }

  /* ---- Entry point --------------------------------------------------------
     Safe to call again after new controls are rendered. Call it once the page
     has filled its button groups. */
  function initMotion(root) {
    const scope = root || document;
    scope.querySelectorAll('.segmented, .seg-group').forEach(addThumb);
    initRail();
    initReveal(scope);
  }

  NS.motion = {
    initMotion: initMotion,
    flipFilter: flipFilter,
    runViewTransition: runViewTransition,
    highlightCode: highlightCode,
    setCode: setCode,
    onFirstView: onFirstView,
    reducedMotion: reducedMotion,
  };
})();
