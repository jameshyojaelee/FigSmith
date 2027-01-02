/* ============================================================================
   FigSmith Guide Book: Interactive Controller
   Wires motion.js, hero-artboard.js, interactive-labs.js, and data.js.
   Zero external dependencies · strict offline Tauri Desktop & Pages CSP.
   ============================================================================ */
(function () {
  'use strict';

  var NS = (window.FIGSMITH_GUIDE = window.FIGSMITH_GUIDE || {});
  var M = NS.motion;
  var D = NS.data;
  var L = NS.labs;

  if (!D) return;

  var THEME_KEY = 'figsmith:guide-theme';
  var root = document.documentElement;
  var body = document.body;

  function $(sel, scope) {
    return (scope || document).querySelector(sel);
  }
  function $$(sel, scope) {
    return Array.prototype.slice.call((scope || document).querySelectorAll(sel));
  }
  function escHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  /* --------------------------------------------------------------------------
     1. Clipboard Helper
     -------------------------------------------------------------------------- */
  function fallbackCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand('copy'); } catch (_) {}
    document.body.removeChild(ta);
  }

  function copyWithFeedback(text, btn) {
    var done = function () {
      if (!btn) return;
      var orig = btn.getAttribute('data-orig-label') || btn.textContent;
      btn.setAttribute('data-orig-label', orig);
      btn.textContent = 'Copied!';
      btn.classList.add('copied');
      window.clearTimeout(btn._copyTimer);
      btn._copyTimer = window.setTimeout(function () {
        btn.textContent = btn.getAttribute('data-orig-label') || 'Copy';
        btn.classList.remove('copied');
      }, 1700);
    };
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      navigator.clipboard.writeText(text).then(done, function () {
        fallbackCopy(text);
        done();
      });
    } else {
      fallbackCopy(text);
      done();
    }
  }

  /* --------------------------------------------------------------------------
     2. Theme Toggle (Circular View Transition via motion.runViewTransition)
     -------------------------------------------------------------------------- */
  function getEffectiveTheme() {
    var attr = root.getAttribute('data-theme');
    if (attr === 'dark' || attr === 'light') return attr;
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }

  var themeBtn = $('#theme-toggle');
  function applyTheme(theme, persist) {
    root.setAttribute('data-theme', theme);
    if (themeBtn) {
      themeBtn.setAttribute('aria-pressed', theme === 'dark' ? 'true' : 'false');
      themeBtn.setAttribute('aria-label', theme === 'dark' ? 'Switch to Light Paper theme' : 'Switch to Obsidian Dark theme');
    }
    if (persist) {
      try { localStorage.setItem(THEME_KEY, theme); } catch (_) {}
    }
  }

  var savedTheme = null;
  try { savedTheme = localStorage.getItem(THEME_KEY); } catch (_) {}
  applyTheme(savedTheme === 'dark' || savedTheme === 'light' ? savedTheme : getEffectiveTheme(), false);

  if (themeBtn) {
    themeBtn.addEventListener('click', function () {
      var next = getEffectiveTheme() === 'dark' ? 'light' : 'dark';
      var update = function () { applyTheme(next, true); };
      if (M && M.runViewTransition) M.runViewTransition('theme', update, { origin: themeBtn });
      else update();
    });
  }

  /* Mobile Menu */
  var menuBtn = $('#menu-btn');
  var navLinks = $('#guide-nav-links');
  function setMenuOpen(open) {
    if (!navLinks || !menuBtn) return;
    navLinks.classList.toggle('open', open);
    menuBtn.setAttribute('aria-expanded', String(open));
  }
  if (menuBtn && navLinks) {
    menuBtn.addEventListener('click', function () { setMenuOpen(!navLinks.classList.contains('open')); });
    navLinks.addEventListener('click', function (e) {
      if (e.target && e.target.closest('a')) setMenuOpen(false);
    });
  }

  /* Print Full PDF & 1-Page Cheat Sheet */
  $$('[data-action="print-full"]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      body.classList.remove('print-cheatsheet');
      window.print();
    });
  });
  $$('[data-action="print-cheatsheet"]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      body.classList.add('print-cheatsheet');
      var printMql = window.matchMedia ? window.matchMedia('print') : null;
      var onMediaChange = function (e) {
        if (!e.matches) cleanup();
      };
      var cleanup = function () {
        body.classList.remove('print-cheatsheet');
        window.removeEventListener('afterprint', cleanup);
        if (printMql && printMql.removeEventListener) {
          printMql.removeEventListener('change', onMediaChange);
        }
      };
      window.addEventListener('afterprint', cleanup);
      if (printMql && printMql.addEventListener) {
        printMql.addEventListener('change', onMediaChange);
      }
      window.print();
    });
  });

  /* Shared ARIA tablist helper (roving tabindex, Arrow/Home/End, aria-controls/labelledby) */
  function wireTabs(tablist, panel, onSelect, opts) {
    if (!tablist) return null;
    var vertical = !!(opts && opts.vertical);
    var getTabs = function () { return $$('button[role="tab"]', tablist); };
    var sync = function (activeBtn) {
      var tabs = getTabs();
      tabs.forEach(function (b) {
        var on = b === activeBtn;
        b.setAttribute('aria-selected', String(on));
        b.tabIndex = on ? 0 : -1;
        if (panel && panel.id && !b.getAttribute('aria-controls')) {
          b.setAttribute('aria-controls', panel.id);
        }
      });
      if (panel && activeBtn && activeBtn.id) {
        panel.setAttribute('role', 'tabpanel');
        panel.setAttribute('aria-labelledby', activeBtn.id);
      }
    };
    tablist.addEventListener('click', function (e) {
      var b = e.target.closest('button[role="tab"]');
      if (!b) return;
      sync(b);
      if (onSelect) onSelect(b);
    });
    tablist.addEventListener('keydown', function (e) {
      var tabs = getTabs();
      if (!tabs.length) return;
      var idx = tabs.indexOf(e.target.closest('button[role="tab"]'));
      if (idx === -1) return;
      var nextIdx = -1;
      if (e.key === 'Home') nextIdx = 0;
      else if (e.key === 'End') nextIdx = tabs.length - 1;
      else if (e.key === 'ArrowRight' || (vertical && e.key === 'ArrowDown')) nextIdx = (idx + 1) % tabs.length;
      else if (e.key === 'ArrowLeft' || (vertical && e.key === 'ArrowUp')) nextIdx = (idx - 1 + tabs.length) % tabs.length;
      if (nextIdx === -1) return;
      e.preventDefault();
      var target = tabs[nextIdx];
      sync(target);
      target.focus();
      if (onSelect) onSelect(target);
    });
    var initial = getTabs().find(function (b) { return b.getAttribute('aria-selected') === 'true'; }) || getTabs()[0];
    if (initial) sync(initial);
    return { sync: sync };
  }

  /* Shared modal background inert & focus trap helpers */
  function syncBackgroundInert() {
    var open =
      (readerBackdrop && readerBackdrop.classList.contains('open')) ||
      (spotlightBackdrop && spotlightBackdrop.classList.contains('open'));
    ['header', 'main', 'footer'].forEach(function (tag) {
      var el = document.querySelector(tag);
      if (el) el.inert = !!open;
    });
  }

  function trapFocusIn(container, e) {
    if (e.key !== 'Tab' || !container) return;
    var focusables = $$(
      'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      container
    ).filter(function (el) {
      return !el.hidden && (el.offsetParent !== null || el === document.activeElement);
    });
    if (!focusables.length) return;
    var first = focusables[0];
    var last = focusables[focusables.length - 1];
    if (e.shiftKey) {
      if (document.activeElement === first || !container.contains(document.activeElement)) {
        e.preventDefault();
        last.focus();
      }
    } else {
      if (document.activeElement === last || !container.contains(document.activeElement)) {
        e.preventDefault();
        first.focus();
      }
    }
  }

  /* --------------------------------------------------------------------------
     3. Hero Physical-mm Artboard + Pipeline Demos (V2 modules)
     -------------------------------------------------------------------------- */
  if (NS.initHeroArtboard) {
    NS.initHeroArtboard({ mount: '#hero-artboard', autoplay: true });
  }
  if (L && L.initPipelineDemos) {
    L.initPipelineDemos('#pipeline-demos');
  }

  /* --------------------------------------------------------------------------
     4. Video & Feature Animation Reel Theater
     -------------------------------------------------------------------------- */
  var theaterScreen = $('#guide-theater-screen');
  var theaterRail = $('#guide-theater-rail');
  var theaterTitle = $('#guide-theater-title');
  var theaterDesc = $('#guide-theater-desc');
  var theaterMeta = $('#guide-theater-meta');
  var theaterOpenWt = $('#guide-theater-open-wt');
  var activeReelIdx = 0;

  function renderReel(idx, forcePlay) {
    activeReelIdx = idx;
    var item = D.MEDIA_REELS[idx] || D.MEDIA_REELS[0];
    if (!theaterScreen) return;
    var reduced = M && M.reducedMotion && M.reducedMotion();
    theaterScreen.innerHTML = '';

    if (reduced && !forcePlay) {
      var poster = document.createElement('img');
      poster.src = item.fallback;
      poster.alt = item.title;
      var playBtn = document.createElement('button');
      playBtn.type = 'button';
      playBtn.className = 'btn-primary theater-play';
      playBtn.textContent = item.kind === 'video' ? 'Play video walkthrough' : 'Play animated clip';
      playBtn.addEventListener('click', function () { renderReel(idx, true); });
      theaterScreen.appendChild(poster);
      theaterScreen.appendChild(playBtn);
    } else if (item.kind === 'video') {
      var vid = document.createElement('video');
      vid.controls = true;
      vid.playsInline = true;
      vid.muted = true;
      vid.preload = 'metadata';
      vid.poster = item.fallback;
      vid.setAttribute('aria-label', item.title);
      var src = document.createElement('source');
      src.src = item.src;
      src.type = 'video/mp4';
      vid.appendChild(src);
      vid.addEventListener('error', function () {
        theaterScreen.innerHTML = '';
        var img = document.createElement('img');
        img.src = item.fallback;
        img.alt = item.title;
        theaterScreen.appendChild(img);
      });
      theaterScreen.appendChild(vid);
      if (forcePlay) {
        if (vid.play) vid.play().catch(function () {});
        vid.focus({ preventScroll: true });
      }
    } else {
      var img = document.createElement('img');
      img.src = item.src;
      img.alt = item.title;
      img.addEventListener('error', function () {
        if (img.src !== item.fallback) img.src = item.fallback;
      });
      theaterScreen.appendChild(img);
      if (forcePlay && theaterRail) {
        var activeRailBtn = theaterRail.querySelector('.theater-item[data-reel-id="' + item.id + '"]');
        if (activeRailBtn && activeRailBtn.focus) activeRailBtn.focus({ preventScroll: true });
      }
    }

    if (theaterTitle) theaterTitle.textContent = item.title + ' — ';
    if (theaterDesc) theaterDesc.textContent = item.caption;
    if (theaterMeta) theaterMeta.textContent = item.meta;
    if (theaterOpenWt) theaterOpenWt.setAttribute('data-wt-id', item.walkthroughId);

    if (theaterRail) {
      $$('.theater-item', theaterRail).forEach(function (btn, i) {
        btn.setAttribute('aria-pressed', String(i === idx));
      });
    }
  }

  if (theaterRail) {
    D.MEDIA_REELS.forEach(function (item, idx) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'theater-item';
      btn.setAttribute('data-reel-id', item.id);
      btn.setAttribute('aria-pressed', String(idx === 0));
      var thumb = document.createElement('img');
      thumb.src = (M && M.reducedMotion && M.reducedMotion()) ? item.fallback : item.thumb;
      thumb.alt = '';
      thumb.loading = 'lazy';
      thumb.addEventListener('error', function () {
        if (thumb.src !== item.fallback) thumb.src = item.fallback;
      });
      var copy = document.createElement('div');
      copy.innerHTML = '<strong>' + escHtml(item.title) + '</strong><span>' + escHtml(item.short) + '</span>';
      btn.appendChild(thumb);
      btn.appendChild(copy);
      btn.addEventListener('click', function () { renderReel(idx, false); });
      theaterRail.appendChild(btn);
    });
    renderReel(0, false);
    if (window.matchMedia) {
      var motionMql = window.matchMedia('(prefers-reduced-motion: reduce)');
      if (motionMql.addEventListener) {
        motionMql.addEventListener('change', function () {
          var isRed = M && M.reducedMotion ? M.reducedMotion() : motionMql.matches;
          $$('.theater-item', theaterRail).forEach(function (btn, i) {
            var item = D.MEDIA_REELS[i];
            var tImg = btn.querySelector('img');
            if (item && tImg) tImg.src = isRed ? item.fallback : item.thumb;
          });
          renderReel(activeReelIdx, false);
        });
      }
    }
  }
  if (theaterOpenWt) {
    theaterOpenWt.addEventListener('click', function () {
      var wtId = theaterOpenWt.getAttribute('data-wt-id');
      if (wtId) openReader(wtId);
    });
  }

  /* --------------------------------------------------------------------------
     5. Quickstart 4-Surface Switcher
     -------------------------------------------------------------------------- */
  var qsTabs = $('#quickstart-tabs');
  var qsPanel = $('#quickstart-panel');
  var qsTitle = $('#qs-code-title');
  var qsCode = $('#qs-code');
  var qsCopy = $('#qs-copy-btn');
  var qsCards = $('#qs-surface-cards');
  var activeQs = D.QUICKSTART_SURFACES[0];
  var qsTabCtrl = null;

  function selectQuickstart(id) {
    var surf = D.QUICKSTART_SURFACES.find(function (s) { return s.id === id; }) || D.QUICKSTART_SURFACES[0];
    activeQs = surf;
    if (qsTabs && qsTabCtrl) {
      var activeBtn = qsTabs.querySelector('button[data-qs-id="' + surf.id + '"]');
      if (activeBtn) qsTabCtrl.sync(activeBtn);
    }
    if (qsTitle) qsTitle.textContent = surf.title;
    if (qsCode) {
      if (M && M.setCode) M.setCode(qsCode, surf.code, surf.lang);
      else qsCode.textContent = surf.code;
    }
    if (qsCards) {
      qsCards.innerHTML = surf.cards
        .map(function (c) {
          return '<div class="surface-mini"><h3>' + escHtml(c.title) + '</h3><p>' + escHtml(c.body) + '</p></div>';
        })
        .join('');
    }
  }

  if (qsTabs) {
    qsTabs.innerHTML = D.QUICKSTART_SURFACES.map(function (s, i) {
      return '<button type="button" role="tab" id="qs-tab-' + s.id + '" data-qs-id="' + s.id + '" aria-selected="' + (i === 0) + '" aria-controls="quickstart-panel">' + escHtml(s.label) + '</button>';
    }).join('');
    qsTabCtrl = wireTabs(qsTabs, qsPanel, function (b) {
      selectQuickstart(b.dataset.qsId);
    });
    selectQuickstart(D.QUICKSTART_SURFACES[0].id);
  }
  if (qsCopy) {
    qsCopy.addEventListener('click', function () {
      if (activeQs) copyWithFeedback(activeQs.code, qsCopy);
    });
  }

  /* --------------------------------------------------------------------------
     6. "Which Figure Do I Need?" Interactive Chooser
     -------------------------------------------------------------------------- */
  var chooserGoals = $('#chooser-goals');
  var chooserSurfaces = $('#chooser-surfaces');
  var chosenGoal = D.CHOOSER_GOALS[0].id;
  var chosenSurface = D.CHOOSER_SURFACES[0].id;

  function renderRoute() {
    var route = D.CHOOSER_ROUTES[chosenGoal] || D.CHOOSER_ROUTES.mechanism;
    var presetEl = $('#route-preset');
    var titleEl = $('#route-title');
    var sumEl = $('#route-summary');
    var stepsEl = $('#route-steps');
    var codeLabel = $('#route-code-label');
    var codeEl = $('#route-code');
    var openWtBtn = $('#route-open-wt');
    var tmplLink = $('#route-template-link');

    if (presetEl) presetEl.textContent = 'RECOMMENDED PRESET · ' + route.preset;
    if (titleEl) titleEl.textContent = route.title;
    if (sumEl) sumEl.textContent = route.summary;
    if (stepsEl) {
      var list = route.steps[chosenSurface] || route.steps.studio;
      stepsEl.innerHTML = list.map(function (s, i) { return '<li><strong>' + (i + 1) + '.</strong> ' + escHtml(s) + '</li>'; }).join('');
    }
    var src = chosenSurface === 'agent' ? route.mcpCmd : route.cliCmd;
    var lang = chosenSurface === 'agent' ? 'json' : 'shell';
    if (codeLabel) codeLabel.textContent = chosenSurface === 'agent' ? 'MCP tool call' : 'CLI / reproducible command';
    if (codeEl) {
      if (M && M.setCode) M.setCode(codeEl, src, lang);
      else codeEl.textContent = src;
    }
    if (openWtBtn) openWtBtn.setAttribute('data-wt-id', route.walkthroughId);
    if (tmplLink) {
      tmplLink.href = '../?template=' + encodeURIComponent(route.templateId);
      tmplLink.textContent = 'Open ' + route.templateLabel + ' →';
    }
  }

  if (chooserGoals && chooserSurfaces) {
    chooserGoals.innerHTML = D.CHOOSER_GOALS.map(function (g, i) {
      return '<button type="button" class="choice" data-goal="' + g.id + '" aria-pressed="' + (i === 0) + '">' + escHtml(g.label) + '</button>';
    }).join('');
    chooserSurfaces.innerHTML = D.CHOOSER_SURFACES.map(function (s, i) {
      return '<button type="button" class="choice" data-surface="' + s.id + '" aria-pressed="' + (i === 0) + '">' + escHtml(s.label) + '</button>';
    }).join('');

    chooserGoals.addEventListener('click', function (e) {
      var b = e.target.closest('button[data-goal]');
      if (!b) return;
      chosenGoal = b.dataset.goal;
      $$('button', chooserGoals).forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });
      renderRoute();
    });
    chooserSurfaces.addEventListener('click', function (e) {
      var b = e.target.closest('button[data-surface]');
      if (!b) return;
      chosenSurface = b.dataset.surface;
      $$('button', chooserSurfaces).forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });
      renderRoute();
    });

    var routeOpenWt = $('#route-open-wt');
    if (routeOpenWt) {
      routeOpenWt.addEventListener('click', function () {
        openReader(routeOpenWt.getAttribute('data-wt-id'));
      });
    }
    var routeCopy = $('#route-copy-btn');
    if (routeCopy) {
      routeCopy.addEventListener('click', function () {
        var r = D.CHOOSER_ROUTES[chosenGoal];
        if (r) copyWithFeedback(chosenSurface === 'agent' ? r.mcpCmd : r.cliCmd, routeCopy);
      });
    }
    renderRoute();
  }

  /* --------------------------------------------------------------------------
     7. 10 Worked Interactive Walkthroughs (FLIP Grid + Miniature SVG Thumbs)
     -------------------------------------------------------------------------- */
  function thumbSvg(kind) {
    var inner = '';
    if (kind === 'bilayer') {
      inner = '<path d="M12 52 Q90 30 160 56 T308 48" stroke="#6794b8" stroke-width="14" fill="none" stroke-linecap="round" opacity="0.25"/>' +
        '<path d="M12 45 Q90 23 160 49 T308 41" stroke="#3e6b8e" stroke-width="3" fill="none"/>' +
        '<path d="M12 59 Q90 37 160 63 T308 55" stroke="#3e6b8e" stroke-width="3" fill="none"/>' +
        '<rect x="198" y="28" width="10" height="44" rx="5" fill="#d9a24e" stroke="#6b4a1c" stroke-width="1.5"/>' +
        '<rect x="212" y="26" width="10" height="46" rx="5" fill="#d9a24e" stroke="#6b4a1c" stroke-width="1.5"/>' +
        '<rect x="226" y="28" width="10" height="44" rx="5" fill="#d9a24e" stroke="#6b4a1c" stroke-width="1.5"/>' +
        '<polygon points="217,12 225,18 222,26 212,26 209,18" fill="#de7454"/>';
    } else if (kind === 'dna') {
      inner = '<path d="M20 55 C55 18, 95 92, 130 55 C165 18, 205 92, 240 55 C265 28, 285 40, 300 55" stroke="#de7454" stroke-width="4" fill="none"/>' +
        '<path d="M20 40 C55 78, 95 14, 130 40 C165 78, 205 14, 240 40 C265 65, 285 52, 300 40" stroke="#6794b8" stroke-width="4" fill="none"/>' +
        '<text x="20" y="20" font-size="11" font-family="ui-monospace,monospace" fill="#171614" font-weight="700">130° minor · 230° major · 10.5 bp/turn</text>';
    } else if (kind === 'protein') {
      inner = '<path d="M60 76 C84 22, 122 22, 136 68 C148 92, 186 84, 198 34 C214 14, 246 42, 260 66" stroke="#0072B2" stroke-width="10" fill="none" stroke-linecap="round"/>' +
        '<path d="M96 36 L160 68 L224 38" stroke="#009E73" stroke-width="5" fill="none" stroke-linejoin="round"/>' +
        '<circle cx="160" cy="54" r="7" fill="#D55E00"/>' +
        '<text x="20" y="20" font-size="11" font-family="ui-monospace,monospace" fill="#171614" font-weight="700">PDB / mmCIF · Ribbon · Goodsell · pLDDT</text>';
    } else if (kind === 'fusion') {
      inner = '<rect x="16" y="16" width="136" height="68" rx="4" fill="#f8f6f1" stroke="#dedad2"/>' +
        '<rect x="166" y="16" width="138" height="68" rx="4" fill="#f8f6f1" stroke="#dedad2"/>' +
        '<line x1="180" y1="72" x2="292" y2="72" stroke="#171614" stroke-width="1.5"/>' +
        '<line x1="180" y1="26" x2="180" y2="72" stroke="#171614" stroke-width="1.5"/>' +
        '<circle cx="204" cy="42" r="4" fill="#0072B2"/><circle cx="268" cy="36" r="4" fill="#D55E00"/><circle cx="236" cy="58" r="3" fill="#8c867c"/>' +
        '<text x="24" y="34" font-size="12" font-weight="700" fill="#171614">a</text>' +
        '<text x="174" y="34" font-size="12" font-weight="700" fill="#171614">b · 0.00 mm lock</text>';
    } else if (kind === 'plate') {
      var cells = '';
      var fills = ['#0072B2', '#56B4E9', '#E69F00', '#D55E00', '#d8d2c6', '#009E73'];
      for (var r = 0; r < 4; r++) {
        for (var c = 0; c < 8; c++) {
          cells += '<circle cx="' + (42 + c * 32) + '" cy="' + (28 + r * 18) + '" r="6" fill="' + fills[(r * 3 + c) % fills.length] + '" stroke="#171614" stroke-width="0.6"/>';
        }
      }
      inner = '<rect x="20" y="14" width="280" height="76" rx="6" fill="#f8f6f1" stroke="#171614" stroke-width="1.2"/>' + cells;
    } else if (kind === 'grid') {
      inner = '<rect x="18" y="14" width="134" height="34" rx="3" fill="#f8f6f1" stroke="#3e6b8e" stroke-dasharray="3 2"/>' +
        '<rect x="164" y="14" width="138" height="34" rx="3" fill="#f8f6f1" stroke="#3e6b8e" stroke-dasharray="3 2"/>' +
        '<rect x="18" y="56" width="284" height="32" rx="3" fill="#f8f6f1" stroke="#3e6b8e" stroke-dasharray="3 2"/>' +
        '<text x="26" y="34" font-size="11" font-family="ui-monospace,monospace" fill="#171614" font-weight="700">a · 89 / 183 mm</text>' +
        '<text x="172" y="34" font-size="11" font-family="ui-monospace,monospace" fill="#171614" font-weight="700">b · 5 mm gutter</text>' +
        '<text x="26" y="76" font-size="11" font-family="ui-monospace,monospace" fill="#171614" font-weight="700">c · 18 immutable journal presets</text>';
    } else if (kind === 'biosuite') {
      inner = '<rect x="18" y="22" width="60" height="26" rx="4" fill="#efece5" stroke="#171614"/><text x="48" y="39" text-anchor="middle" font-size="10" font-family="ui-monospace,monospace" fill="#171614">:47821</text>' +
        '<rect x="18" y="58" width="60" height="26" rx="4" fill="#efece5" stroke="#171614"/><text x="48" y="75" text-anchor="middle" font-size="10" font-family="ui-monospace,monospace" fill="#171614">:47851</text>' +
        '<path d="M78 35 H140 V54 H168 M78 71 H140 V54" stroke="#c85a3a" stroke-width="2" fill="none"/>' +
        '<rect x="168" y="32" width="132" height="44" rx="6" fill="#1c1a17"/><text x="234" y="58" text-anchor="middle" font-size="11" font-family="ui-monospace,monospace" fill="#f4f1ea">FigSmith :47861</text>';
    } else if (kind === 'export') {
      inner = '<rect x="20" y="18" width="84" height="66" rx="4" fill="#f8f6f1" stroke="#171614"/>' +
        '<text x="62" y="55" text-anchor="middle" font-size="12" font-family="ui-monospace,monospace" font-weight="700" fill="#171614">PDF-1.7</text>' +
        '<rect x="118" y="18" width="84" height="66" rx="4" fill="#f8f6f1" stroke="#c85a3a"/>' +
        '<text x="160" y="55" text-anchor="middle" font-size="12" font-family="ui-monospace,monospace" font-weight="700" fill="#a8452a">Named SVG</text>' +
        '<rect x="216" y="18" width="84" height="66" rx="4" fill="#f8f6f1" stroke="#2d7a5f"/>' +
        '<text x="258" y="55" text-anchor="middle" font-size="12" font-family="ui-monospace,monospace" font-weight="700" fill="#2d7a5f">PLOS TIFF</text>';
    } else if (kind === 'motion') {
      inner = '<rect x="20" y="20" width="280" height="22" rx="4" fill="#efece5"/>' +
        '<rect x="20" y="20" width="90" height="22" rx="4" fill="#3e6b8e"/>' +
        '<rect x="116" y="20" width="110" height="22" rx="4" fill="#c85a3a"/>' +
        '<rect x="232" y="20" width="68" height="22" rx="4" fill="#2d7a5f"/>' +
        '<rect x="20" y="54" width="280" height="24" rx="4" fill="#1c1a17"/>' +
        '<text x="30" y="70" font-size="11" font-family="ui-monospace,monospace" fill="#f4f1ea">Beats · Camera · Spotlight · 30–60 fps</text>';
    } else {
      inner = '<rect x="20" y="18" width="280" height="66" rx="6" fill="#1c1a17"/>' +
        '<text x="34" y="42" font-size="11" font-family="ui-monospace,monospace" fill="#e8917a">38 MCP tools · 7 prompts · 8 resources</text>' +
        '<text x="34" y="64" font-size="11" font-family="ui-monospace,monospace" fill="#86cdb2">R-18 Shield: open | metrics | airgap</text>';
    }
    return '<svg viewBox="0 0 320 100" aria-hidden="true"><rect width="320" height="100" fill="#ffffff"/>' + inner + '</svg>';
  }

  var wtFilter = $('#wt-filter');
  var wtSearch = $('#wt-search');
  var wtGrid = $('#wt-grid');
  var wtEmpty = $('#wt-empty');
  var wtCategory = 'All';

  var wtCategories = ['All'];
  D.WALKTHROUGHS.forEach(function (w) {
    if (wtCategories.indexOf(w.category) === -1) wtCategories.push(w.category);
  });

  function filterWalkthroughs() {
    if (!wtGrid) return;
    var q = wtSearch ? wtSearch.value.trim().toLowerCase() : '';
    var keep = function (card) {
      var catOk = wtCategory === 'All' || card.dataset.category === wtCategory;
      var textOk = !q || (card.dataset.search || '').indexOf(q) !== -1;
      return catOk && textOk;
    };
    var shown = M && M.flipFilter
      ? M.flipFilter(wtGrid, '.vignette-card', keep)
      : $$('.vignette-card', wtGrid).reduce(function (n, el) {
          el.hidden = !keep(el);
          return n + (el.hidden ? 0 : 1);
        }, 0);
    if (wtEmpty) wtEmpty.hidden = shown > 0;
  }

  if (wtFilter && wtGrid) {
    wtFilter.innerHTML = wtCategories
      .map(function (c, i) {
        return '<button type="button" data-cat="' + escHtml(c) + '" aria-pressed="' + (i === 0) + '">' + escHtml(c) + '</button>';
      })
      .join('');
    wtFilter.addEventListener('click', function (e) {
      var b = e.target.closest('button[data-cat]');
      if (!b) return;
      wtCategory = b.dataset.cat;
      $$('button', wtFilter).forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });
      filterWalkthroughs();
    });

    wtGrid.innerHTML = D.WALKTHROUGHS.map(function (w) {
      var searchBlob = [w.title, w.summary, w.category, w.preset, w.id].concat(
        w.steps.map(function (s) { return s.title + ' ' + s.desc; })
      ).join(' ').toLowerCase();
      return (
        '<article class="vignette-card" data-wt-id="' + w.id + '" data-category="' + escHtml(w.category) + '" data-search="' + escHtml(searchBlob) + '">' +
          '<div class="vignette-thumb">' + thumbSvg(w.thumbKind) + '</div>' +
          '<div class="vignette-body">' +
            '<span class="eyebrow">' + escHtml(w.category) + '</span>' +
            '<h3><button type="button" class="vignette-open" data-open-walkthrough="' + w.id + '">' + escHtml(w.title) + '</button></h3>' +
            '<p>' + escHtml(w.summary) + '</p>' +
            '<div class="vignette-meta"><span>' + escHtml(w.preset) + '</span><span>' + escHtml(w.time) + ' · ' + w.steps.length + ' steps</span></div>' +
          '</div>' +
        '</article>'
      );
    }).join('');

    if (wtSearch) wtSearch.addEventListener('input', filterWalkthroughs);
  }

  /* --------------------------------------------------------------------------
     8. Slide-Over Reader Drawer (Studio | CLI | MCP | JSON)
     -------------------------------------------------------------------------- */
  var readerBackdrop = $('#reader-backdrop');
  var readerCategory = $('#reader-category');
  var readerTocList = $('#reader-toc-list');
  var readerContent = $('#reader-content');
  var readerModeTabs = $('#reader-mode-tabs');
  var readerCloseBtn = $('#reader-close');
  var activeWtId = null;
  var activeReaderMode = 'studio';
  var lastTriggerEl = null;

  function renderReaderBody() {
    var idx = D.WALKTHROUGHS.findIndex(function (w) { return w.id === activeWtId; });
    if (idx === -1) return;
    var w = D.WALKTHROUGHS[idx];
    var prev = D.WALKTHROUGHS[idx - 1] || null;
    var next = D.WALKTHROUGHS[idx + 1] || null;

    if (readerCategory) readerCategory.textContent = w.category + ' · ' + w.preset;
    if (readerTocList) {
      readerTocList.innerHTML = w.steps.map(function (s, i) {
        return '<li><button type="button" class="' + (i === 0 ? 'active' : '') + '" data-step-jump="' + i + '">' + (i + 1) + '. ' + escHtml(s.title) + '</button></li>';
      }).join('');
    }
    if (readerContent) {
      var html =
        '<h2 class="reader-hero-title" id="reader-title">' + escHtml(w.title) + '</h2>' +
        '<p class="reader-summary">' + escHtml(w.summary) + '</p>' +
        '<div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:16px">' +
          '<a class="btn-primary" href="../?template=' + encodeURIComponent(w.templateId) + '">Open Matching Template in Studio →</a>' +
          '<a class="btn-secondary" href="#ch-reviewer" data-close-reader-jump>Inspect in Reviewer #2 Lab</a>' +
        '</div>';

      w.steps.forEach(function (step, i) {
        var snippet = step.modes[activeReaderMode] || step.modes.studio;
        html +=
          '<section class="reader-step" id="reader-step-' + i + '">' +
            '<div class="reader-step-head"><span class="eyebrow">STEP 0' + (i + 1) + '</span><h3>' + escHtml(step.title) + '</h3></div>' +
            '<p class="reader-step-desc">' + escHtml(step.desc) + '</p>' +
            '<div class="code-card">' +
              '<div class="code-card-head">' +
                '<span class="code-card-title">' + escHtml(activeReaderMode.toUpperCase()) + ' · Step ' + (i + 1) + '</span>' +
                '<button type="button" class="copy-btn" data-reader-copy="' + i + '">Copy</button>' +
              '</div>' +
              '<pre tabindex="0"><code data-reader-code="' + i + '"></code></pre>' +
            '</div>' +
            (step.note ? '<div class="step-note">' + escHtml(step.note) + '</div>' : '') +
          '</section>';
      });

      html +=
        '<div class="reader-nav-footer">' +
          (prev ? '<button type="button" class="btn-secondary" data-open-walkthrough="' + prev.id + '">← ' + escHtml(prev.title) + '</button>' : '<span></span>') +
          (next ? '<button type="button" class="btn-secondary" data-open-walkthrough="' + next.id + '">' + escHtml(next.title) + ' →</button>' : '<span></span>') +
        '</div>';

      readerContent.innerHTML = html;

      /* Populate syntax-highlighted code blocks */
      w.steps.forEach(function (step, i) {
        var snippet = step.modes[activeReaderMode] || step.modes.studio;
        var codeEl = readerContent.querySelector('[data-reader-code="' + i + '"]');
        if (codeEl) {
          if (M && M.setCode) M.setCode(codeEl, snippet.code, snippet.lang);
          else codeEl.textContent = snippet.code;
        }
      });
    }
  }

  function openReader(wtId, triggerEl) {
    if (!readerBackdrop) return;
    var found = D.WALKTHROUGHS.find(function (w) { return w.id === wtId; });
    if (!found) return;
    lastTriggerEl = triggerEl || document.activeElement;
    activeWtId = found.id;
    var show = function () {
      renderReaderBody();
      readerBackdrop.classList.add('open');
      readerBackdrop.setAttribute('aria-hidden', 'false');
      body.classList.add('drawer-open');
      syncBackgroundInert();
      if (readerContent) readerContent.focus({ preventScroll: true });
    };
    if (M && M.runViewTransition) M.runViewTransition('reader', show);
    else show();
  }

  function closeReader() {
    if (!readerBackdrop || !readerBackdrop.classList.contains('open')) return;
    readerBackdrop.classList.remove('open');
    readerBackdrop.setAttribute('aria-hidden', 'true');
    body.classList.remove('drawer-open');
    syncBackgroundInert();
    if (lastTriggerEl && lastTriggerEl.focus) lastTriggerEl.focus({ preventScroll: true });
  }

  document.addEventListener('click', function (e) {
    var trigger = e.target && e.target.closest('[data-open-walkthrough]');
    if (trigger) {
      openReader(trigger.getAttribute('data-open-walkthrough'), trigger);
      return;
    }
    var closeJump = e.target && e.target.closest('[data-close-reader-jump]');
    if (closeJump) {
      closeReader();
      return;
    }
    var stepBtn = e.target && e.target.closest('[data-step-jump]');
    if (stepBtn && readerContent) {
      var target = $('#reader-step-' + stepBtn.getAttribute('data-step-jump'), readerContent);
      if (target) target.scrollIntoView({ behavior: M && M.reducedMotion && M.reducedMotion() ? 'auto' : 'smooth', block: 'start' });
      $$('button', readerTocList).forEach(function (b) { b.classList.toggle('active', b === stepBtn); });
      return;
    }
    var copyBtn = e.target && e.target.closest('[data-reader-copy]');
    if (copyBtn && activeWtId) {
      var w = D.WALKTHROUGHS.find(function (x) { return x.id === activeWtId; });
      var stepIdx = Number(copyBtn.getAttribute('data-reader-copy'));
      if (w && w.steps[stepIdx]) {
        var sn = w.steps[stepIdx].modes[activeReaderMode] || w.steps[stepIdx].modes.studio;
        copyWithFeedback(sn.code, copyBtn);
      }
    }
  });

  if (readerModeTabs) {
    wireTabs(readerModeTabs, readerContent, function (b) {
      activeReaderMode = b.dataset.mode;
      if (activeWtId) renderReaderBody();
    });
  }
  if (readerCloseBtn) readerCloseBtn.addEventListener('click', closeReader);
  if (readerBackdrop) {
    readerBackdrop.addEventListener('click', function (e) {
      if (e.target === readerBackdrop) closeReader();
    });
    readerBackdrop.addEventListener('keydown', function (e) {
      if (readerBackdrop.classList.contains('open')) {
        trapFocusIn(readerBackdrop.querySelector('.reader-shell'), e);
      }
    });
  }

  /* --------------------------------------------------------------------------
     9. Interactive Reviewer #2 Preflight Lab (Honest Dual Fix Buttons)
     -------------------------------------------------------------------------- */
  var labCanvas = $('#reviewer-lab-canvas');
  var labFont = $('#lab-font');
  var labFontVal = $('#lab-font-val');
  var labDpi = $('#lab-dpi');
  var labDpiVal = $('#lab-dpi-val');
  var labFig004 = $('#lab-fig004');
  var labFig009 = $('#lab-fig009');
  var labFig013 = $('#lab-fig013');
  var labBadge = $('#lab-badge');
  var labFeed = $('#reviewer-finding-feed');
  var labFixNote = $('#lab-fix-note');
  var labCliCode = $('#lab-cli-code');
  var labPresetBroken = $('#lab-preset-broken');
  var labPresetClean = $('#lab-preset-clean');
  var labFixAutoBtn = $('#lab-fix-auto');
  var labFixAllBtn = $('#lab-fix-all');
  var labResetBtn = $('#lab-reset');
  var labCopyCmdBtn = $('#lab-copy-cmd');
  var lastLabAction = 'audit';

  var reviewerLab = null;

  function syncLabUI(audit) {
    if (!reviewerLab) return;
    var st = reviewerLab.getState();

    if (labFont) labFont.value = st.fontPt.toFixed(1);
    if (labFontVal) {
      labFontVal.textContent = st.fontPt.toFixed(1) + ' pt';
      labFontVal.dataset.status = st.fontPt >= 5 ? 'pass' : 'blocked';
    }
    if (labDpi) labDpi.value = String(Math.round(st.dpi));
    if (labDpiVal) {
      labDpiVal.textContent = Math.round(st.dpi) + ' DPI';
      labDpiVal.dataset.status = st.dpi >= 300 ? 'pass' : 'blocked';
    }

    function syncRuleBtn(btn, failing) {
      if (!btn) return;
      btn.setAttribute('aria-pressed', String(failing));
      var stateEl = btn.querySelector('[data-state]');
      if (stateEl) stateEl.textContent = failing ? 'FAIL' : 'PASS';
    }
    syncRuleBtn(labFig004, st.palette === 'red-green');
    syncRuleBtn(labFig009, !st.scaleBar);
    syncRuleBtn(labFig013, !!st.duplicate);

    if (labBadge) {
      labBadge.textContent = audit.score + ' / 100 ' + (audit.findings.length ? 'BLOCKED' : 'PASS');
      labBadge.dataset.status = audit.findings.length ? 'blocked' : 'pass';
    }

    if (labPresetBroken) labPresetBroken.setAttribute('aria-pressed', String(audit.findings.length === 5));
    if (labPresetClean) labPresetClean.setAttribute('aria-pressed', String(audit.findings.length === 0));

    if (labFixAutoBtn) {
      var hasAuto = audit.findings.some(function (f) { return f.auto; });
      labFixAutoBtn.disabled = !hasAuto;
    }
    if (labFixAllBtn) {
      labFixAllBtn.disabled = audit.findings.length === 0;
    }

    if (labFixNote) {
      var autoCount = audit.findings.filter(function (f) { return f.auto; }).length;
      var authorCount = audit.findings.length - autoCount;
      var authorPhrase = authorCount === 1 ? 'finding requires' : 'findings require';
      if (audit.findings.length === 0) {
        labFixNote.textContent = '100 / 100 PASS — all 5 rules clear for Nature 2-col submission (exit 0).';
      } else if (autoCount > 0) {
        labFixNote.textContent = 'Auto --fix repairs FIG-001 only (' + autoCount + ' auto); ' + authorCount + ' ' + authorPhrase + ' author action.';
      } else if (lastLabAction === 'fix-auto') {
        labFixNote.textContent = 'Auto --fix complete (FIG-001 clear). Remaining ' + authorCount + ' ' + authorPhrase + ' explicit author intervention.';
      } else {
        labFixNote.textContent = 'FIG-001 is clear; ' + authorCount + ' ' + authorPhrase + ' explicit author intervention.';
      }
    }

    if (labFeed) {
      if (audit.findings.length === 0) {
        labFeed.innerHTML =
          '<li class="ok"><code>PASS</code><span>All 5 checked rules pass (FIG-001, FIG-003, FIG-004, FIG-009, FIG-013).</span><small>Exit code 0 · Ready for Type-42 PDF or PLOS-PACE TIFF export.</small></li>';
      } else {
        labFeed.innerHTML = audit.findings
          .map(function (f) {
            var tag = f.auto ? 'auto --fix (' + f.resolver + ')' : 'author action (' + f.resolver + ')';
            return '<li><code>' + escHtml(f.rule) + '</code><span>' + escHtml(f.message) + '</span><small>' + escHtml(tag) + '</small></li>';
          })
          .join('');
      }
    }

    if (labCliCode) {
      var cmd =
        (lastLabAction === 'fix-auto'
          ? 'figsmith audit figure1.figsmith --fix --json\n'
          : 'figsmith audit figure1.figsmith --json\n') +
        '# score: ' + audit.score + '/100 · status: ' + (audit.findings.length ? 'BLOCKED (exit 4)' : 'PASS (exit 0)') +
        (audit.findings.length
          ? '\n# failing: ' + audit.findings.map(function (f) { return f.rule; }).join(', ')
          : '\n# ready: figsmith export figure1.figsmith --format pdf --out figure1.pdf');
      if (M && M.setCode) M.setCode(labCliCode, cmd, 'shell');
      else labCliCode.textContent = cmd;
    }
  }

  if (labCanvas && L && L.initReviewerLab) {
    reviewerLab = L.initReviewerLab(labCanvas, { onChange: syncLabUI });
    syncLabUI(reviewerLab.getState());

    if (labFont) {
      labFont.addEventListener('input', function () {
        lastLabAction = 'audit';
        reviewerLab.update({ fontPt: Number(labFont.value) });
      });
    }
    if (labDpi) {
      labDpi.addEventListener('input', function () {
        lastLabAction = 'audit';
        reviewerLab.update({ dpi: Number(labDpi.value) });
      });
    }
    if (labFig004) {
      labFig004.addEventListener('click', function () {
        lastLabAction = 'audit';
        var failing = reviewerLab.getState().palette === 'red-green';
        reviewerLab.update({ palette: failing ? 'okabe-ito' : 'red-green' });
      });
    }
    if (labFig009) {
      labFig009.addEventListener('click', function () {
        lastLabAction = 'audit';
        var failing = !reviewerLab.getState().scaleBar;
        reviewerLab.update({ scaleBar: failing });
      });
    }
    if (labFig013) {
      labFig013.addEventListener('click', function () {
        lastLabAction = 'audit';
        var failing = !!reviewerLab.getState().duplicate;
        reviewerLab.update({ duplicate: !failing });
      });
    }
    if (labPresetBroken) {
      labPresetBroken.addEventListener('click', function () {
        lastLabAction = 'audit';
        reviewerLab.reset();
      });
    }
    if (labPresetClean) {
      labPresetClean.addEventListener('click', function () {
        lastLabAction = 'audit';
        reviewerLab.update({ fontPt: 6, dpi: 300, palette: 'okabe-ito', scaleBar: true, duplicate: false });
      });
    }
    if (labFixAutoBtn) {
      labFixAutoBtn.addEventListener('click', function () {
        lastLabAction = 'fix-auto';
        reviewerLab.applyFix({ autoOnly: true });
      });
    }
    if (labFixAllBtn) {
      labFixAllBtn.addEventListener('click', function () {
        lastLabAction = 'fix-all';
        reviewerLab.applyFix();
      });
    }
    if (labResetBtn) {
      labResetBtn.addEventListener('click', function () {
        lastLabAction = 'audit';
        reviewerLab.reset();
      });
    }
    if (labCopyCmdBtn && labCliCode) {
      labCopyCmdBtn.addEventListener('click', function () {
        copyWithFeedback(labCliCode._source || labCliCode.textContent, labCopyCmdBtn);
      });
    }
  }

  /* --------------------------------------------------------------------------
     10. 8-Track Audited Validation Explorer + Proof Lightbox
     -------------------------------------------------------------------------- */
  var trackList = $('#track-list');
  var trackDetail = $('#track-detail');
  var trackTabCtrl = null;
  function selectTrack(id) {
    var t = D.VALIDATION_TRACKS.find(function (x) { return x.id === id; }) || D.VALIDATION_TRACKS[0];
    if (trackList && trackTabCtrl) {
      var activeBtn = trackList.querySelector('button[data-track-id="' + t.id + '"]');
      if (activeBtn) trackTabCtrl.sync(activeBtn);
    }
    var eye = $('#track-eyebrow');
    var head = $('#track-headline');
    var bar = $('#track-bar-fill');
    var sum = $('#track-summary');
    var facts = $('#track-facts');
    if (eye) eye.textContent = 'TRACK ' + t.num + ' · ' + t.short.toUpperCase() + ' · PASS';
    if (head) head.textContent = t.headline;
    if (bar) bar.style.setProperty('--value', String(t.bar));
    if (sum) sum.textContent = t.summary;
    if (facts) {
      facts.innerHTML = t.facts
        .map(function (f) { return '<div><dt>' + escHtml(f.k) + '</dt><dd>' + escHtml(f.v) + '</dd></div>'; })
        .join('');
    }
  }

  if (trackList) {
    trackList.innerHTML = D.VALIDATION_TRACKS.map(function (t, i) {
      return (
        '<button type="button" role="tab" id="track-tab-' + t.id + '" class="track-row" data-track-id="' + t.id + '" aria-selected="' + (i === 0) + '" aria-controls="track-detail">' +
          '<span>' + escHtml(t.num) + '</span>' +
          '<span>' + escHtml(t.short) + '</span>' +
          '<b>' + escHtml(t.badge) + '</b>' +
        '</button>'
      );
    }).join('');
    trackTabCtrl = wireTabs(trackList, trackDetail, function (b) {
      selectTrack(b.dataset.trackId);
    }, { vertical: true });
    selectTrack(D.VALIDATION_TRACKS[0].id);
  }

  /* Proof Lightbox + graceful offline hide for optional staged showcase PNG */
  var proofDialog = $('#proof-dialog');
  var proofDialogImg = $('#proof-dialog-img');
  var proofDialogTitle = $('#proof-dialog-title');
  var proofZoomBtn = $('#proof-zoom-btn');
  var proofCloseBtn = $('#proof-close-btn');

  $$('#proof-strip img').forEach(function (img) {
    img.addEventListener('error', function () {
      var btn = img.closest('.proof-thumb');
      if (btn) btn.hidden = true;
    });
  });

  function syncProofZoom() {
    if (proofZoomBtn && proofDialog) {
      proofZoomBtn.setAttribute('aria-pressed', String(proofDialog.classList.contains('zoomed')));
    }
  }

  $$('.proof-thumb').forEach(function (btn) {
    btn.addEventListener('click', function () {
      if (!proofDialog || !proofDialogImg) return;
      proofDialog.classList.remove('zoomed');
      syncProofZoom();
      proofDialogImg.src = btn.getAttribute('data-proof-src');
      proofDialogImg.alt = btn.getAttribute('data-proof-title') || '';
      if (proofDialogTitle) proofDialogTitle.textContent = btn.getAttribute('data-proof-title') || 'Verification Sheet';
      if (proofDialog.showModal) proofDialog.showModal();
      else proofDialog.setAttribute('open', '');
    });
  });
  if (proofZoomBtn && proofDialog) {
    proofZoomBtn.addEventListener('click', function () {
      proofDialog.classList.toggle('zoomed');
      syncProofZoom();
    });
  }
  if (proofDialogImg && proofDialog) {
    proofDialogImg.addEventListener('click', function () {
      proofDialog.classList.toggle('zoomed');
      syncProofZoom();
    });
  }
  if (proofCloseBtn && proofDialog) {
    proofCloseBtn.addEventListener('click', function () {
      if (proofDialog.close) proofDialog.close();
      else proofDialog.removeAttribute('open');
    });
  }
  if (proofDialog) {
    proofDialog.addEventListener('click', function (e) {
      if (e.target === proofDialog && proofDialog.close) proofDialog.close();
    });
  }

  /* --------------------------------------------------------------------------
     11. Alternatives, Migration Table, FAQ & Searchable Reference Catalog
     -------------------------------------------------------------------------- */
  var altGrid = $('#alt-grid');
  if (altGrid) {
    altGrid.innerHTML = D.ALTERNATIVES.map(function (a) {
      return '<div class="alt-item"><h3>' + escHtml(a.title) + '</h3><p>' + escHtml(a.body) + '</p></div>';
    }).join('');
  }

  var migTbody = $('#mig-tbody');
  if (migTbody) {
    migTbody.innerHTML = D.MIGRATIONS.map(function (m) {
      return '<tr><td>' + escHtml(m.from) + '</td><td>' + escHtml(m.pain) + '</td><td>' + escHtml(m.move) + '</td></tr>';
    }).join('');
  }

  var faqList = $('#faq-list');
  if (faqList) {
    faqList.innerHTML = D.FAQS.map(function (f, i) {
      return '<details' + (i === 0 ? ' open' : '') + '><summary>' + escHtml(f.q) + '</summary><p>' + escHtml(f.a) + '</p></details>';
    }).join('');
  }

  var REF_TABS = [
    { id: 'cli', label: 'CLI Commands' },
    { id: 'mcp', label: '38 MCP Tools' },
    { id: 'presets', label: '18 Journal Presets' },
    { id: 'rules', label: 'FIG-001–FIG-015' },
    { id: 'shortcuts', label: 'Shortcuts' },
  ];
  var refTabs = $('#ref-tabs');
  var refSearch = $('#ref-search');
  var refGrid = $('#ref-grid');
  var refEmpty = $('#ref-empty');
  var activeRefTab = 'cli';
  var refTabCtrl = null;

  function renderReference() {
    if (!refGrid) return;
    var q = refSearch ? refSearch.value.trim().toLowerCase() : '';
    var rows = (D.REFERENCE[activeRefTab] || []).filter(function (item) {
      if (!q) return true;
      return (item.sig + ' ' + item.tag + ' ' + item.desc).toLowerCase().indexOf(q) !== -1;
    });
    refGrid.innerHTML = rows
      .map(function (item) {
        return (
          '<article class="ref-item">' +
            '<div class="ref-item-head"><code class="ref-sig">' + escHtml(item.sig) + '</code><span class="ref-tag">' + escHtml(item.tag) + '</span></div>' +
            '<p>' + escHtml(item.desc) + '</p>' +
          '</article>'
        );
      })
      .join('');
    if (refEmpty) refEmpty.hidden = rows.length > 0;
  }

  if (refTabs) {
    refTabs.innerHTML = REF_TABS.map(function (t, i) {
      return '<button type="button" role="tab" id="ref-tab-' + t.id + '" data-ref-tab="' + t.id + '" aria-selected="' + (i === 0) + '" aria-controls="ref-grid">' + escHtml(t.label) + '</button>';
    }).join('');
    refTabCtrl = wireTabs(refTabs, refGrid, function (b) {
      activeRefTab = b.dataset.refTab;
      renderReference();
    });
    if (refSearch) refSearch.addEventListener('input', renderReference);
    renderReference();
  }

  /* --------------------------------------------------------------------------
     12. Global Cmd/Ctrl+K Spotlight Search Modal
     -------------------------------------------------------------------------- */
  var spotlightBackdrop = $('#spotlight-backdrop');
  var spotlightInput = $('#spotlight-input');
  var spotlightResults = $('#spotlight-results');
  var spotlightTrigger = $('#spotlight-trigger');
  var spotlightIndex = [];
  var spotlightActiveIdx = 0;
  var lastSpotlightTrigger = null;

  function buildSpotlightIndex() {
    var items = [
      { kind: 'Section', title: 'Quickstart (Desktop, Web WASM, CLI, MCP)', sub: '4 surfaces, .figsmith JSON, macOS Gatekeeper', action: function () { jumpHash('#ch-quickstart'); } },
      { kind: 'Section', title: 'Bio-Primitives & 76,934-Icon Web Library', sub: 'Lipid bilayers, 130° B-DNA, scaling & 1-line git diff demos', action: function () { jumpHash('#ch-bioprimitives'); } },
      { kind: 'Section', title: 'Which Figure Do I Need? Chooser', sub: 'Interactive route to preset, template, walkthrough & CLI', action: function () { jumpHash('#chooser'); } },
      { kind: 'Section', title: 'Reviewer #2 Interactive Preflight Lab', sub: 'FIG-001..015 live canvas, auto --fix vs author fixes', action: function () { jumpHash('#ch-reviewer'); } },
      { kind: 'Section', title: 'BioSuite Live Links & Illustrator Interop', sub: ':47821–:47861, Cmd+Shift+C named-layer SVG, PLOS TIFF', action: function () { jumpHash('#ch-interop'); } },
      { kind: 'Section', title: 'Motion Studio & Video Abstracts', sub: 'Declarative timelines, 4 zero-AI recipes, MP4/WebP/GIF', action: function () { jumpHash('#ch-motion'); } },
      { kind: 'Section', title: 'BYO AI Copilot, 38 MCP Tools & Privacy Shield', sub: 'Claude, Codex, Gemini, Ollama, R-18 redaction tiers', action: function () { jumpHash('#ch-ai-mcp'); } },
      { kind: 'Section', title: '8-Track Public Data Validation Explorer', sub: 'PubChem, Reactome, Wikimedia, PubMed, search benchmark', action: function () { jumpHash('#validation'); } },
      { kind: 'Section', title: '1-Page Printable Desk Cheat Sheet', sub: 'US Letter / A4 keyboard & CLI desk card', action: function () { jumpHash('#cheatsheet'); } },
    ];
    D.WALKTHROUGHS.forEach(function (w) {
      items.push({
        kind: 'Walkthrough',
        title: w.title,
        sub: w.category + ' · ' + w.preset + ' — ' + w.summary,
        action: function () { openReader(w.id); },
      });
    });
    Object.keys(D.REFERENCE).forEach(function (tabId) {
      D.REFERENCE[tabId].forEach(function (r) {
        items.push({
          kind: tabId.toUpperCase(),
          title: r.sig,
          sub: r.tag + ' — ' + r.desc,
          action: function () {
            activeRefTab = tabId;
            if (refTabs && refTabCtrl) {
              var activeBtn = refTabs.querySelector('button[data-ref-tab="' + tabId + '"]');
              if (activeBtn) refTabCtrl.sync(activeBtn);
            }
            if (refSearch) refSearch.value = r.sig.split(' ')[0];
            renderReference();
            jumpHash('#ch-reference');
          },
        });
      });
    });
    D.VALIDATION_TRACKS.forEach(function (t) {
      items.push({
        kind: 'Validation',
        title: 'Track ' + t.num + ': ' + t.short,
        sub: t.headline + ' — ' + t.summary,
        action: function () {
          selectTrack(t.id);
          jumpHash('#validation');
        },
      });
    });
    spotlightIndex = items;
  }

  function jumpHash(hash) {
    var el = $(hash);
    if (el) el.scrollIntoView({ behavior: M && M.reducedMotion && M.reducedMotion() ? 'auto' : 'smooth', block: 'start' });
    try { history.replaceState(null, '', hash); } catch (_) {}
  }

  var currentSpotlightMatches = [];
  function syncSpotlightActiveDescendant() {
    if (!spotlightInput) return;
    if (currentSpotlightMatches.length && spotlightResults) {
      var activeId = 'spot-opt-' + spotlightActiveIdx;
      spotlightInput.setAttribute('aria-activedescendant', activeId);
      $$('.spotlight-row', spotlightResults).forEach(function (row, i) {
        var isActive = i === spotlightActiveIdx;
        row.classList.toggle('active', isActive);
        row.setAttribute('aria-selected', String(isActive));
      });
    } else {
      spotlightInput.removeAttribute('aria-activedescendant');
    }
  }

  function renderSpotlight(query) {
    if (!spotlightResults) return;
    var q = (query || '').trim().toLowerCase();
    var terms = q ? q.split(/\s+/).filter(Boolean) : [];
    currentSpotlightMatches = spotlightIndex
      .filter(function (it) {
        if (!terms.length) return it.kind === 'Section' || it.kind === 'Walkthrough';
        var hay = (it.kind + ' ' + it.title + ' ' + it.sub).toLowerCase();
        return terms.every(function (t) { return hay.indexOf(t) !== -1; });
      })
      .slice(0, 14);
    spotlightActiveIdx = 0;

    if (!currentSpotlightMatches.length) {
      spotlightResults.innerHTML = '<li role="option" aria-disabled="true" style="padding:18px;text-align:center;color:var(--muted)">No matches found for “' + escHtml(query) + '”.</li>';
      syncSpotlightActiveDescendant();
      return;
    }

    spotlightResults.innerHTML = currentSpotlightMatches
      .map(function (it, i) {
        return (
          '<li role="presentation">' +
            '<button type="button" role="option" id="spot-opt-' + i + '" aria-selected="' + (i === 0) + '" class="spotlight-row' + (i === 0 ? ' active' : '') + '" data-spot-idx="' + i + '">' +
              '<div class="spotlight-row-copy"><strong>' + escHtml(it.title) + '</strong><small>' + escHtml(it.sub) + '</small></div>' +
              '<span class="kbd">' + escHtml(it.kind) + '</span>' +
            '</button>' +
          '</li>'
        );
      })
      .join('');
    syncSpotlightActiveDescendant();
  }

  function openSpotlight() {
    if (!spotlightBackdrop) return;
    lastSpotlightTrigger = document.activeElement;
    spotlightBackdrop.classList.add('open');
    spotlightBackdrop.setAttribute('aria-hidden', 'false');
    syncBackgroundInert();
    if (spotlightInput) {
      spotlightInput.value = '';
      renderSpotlight('');
      spotlightInput.focus();
    }
  }

  function closeSpotlight() {
    if (!spotlightBackdrop || !spotlightBackdrop.classList.contains('open')) return;
    spotlightBackdrop.classList.remove('open');
    spotlightBackdrop.setAttribute('aria-hidden', 'true');
    syncBackgroundInert();
    if (lastSpotlightTrigger && lastSpotlightTrigger.focus) {
      lastSpotlightTrigger.focus({ preventScroll: true });
    }
  }

  buildSpotlightIndex();
  if (spotlightTrigger) spotlightTrigger.addEventListener('click', openSpotlight);
  if (spotlightBackdrop) {
    spotlightBackdrop.addEventListener('click', function (e) {
      if (e.target === spotlightBackdrop) closeSpotlight();
    });
    spotlightBackdrop.addEventListener('keydown', function (e) {
      if (spotlightBackdrop.classList.contains('open')) {
        trapFocusIn(spotlightBackdrop.querySelector('.spotlight-box'), e);
      }
    });
  }
  if (spotlightInput) {
    spotlightInput.addEventListener('input', function () { renderSpotlight(spotlightInput.value); });
    spotlightInput.addEventListener('keydown', function (e) {
      if (!currentSpotlightMatches.length) return;
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        spotlightActiveIdx = (spotlightActiveIdx + (e.key === 'ArrowDown' ? 1 : -1) + currentSpotlightMatches.length) % currentSpotlightMatches.length;
        syncSpotlightActiveDescendant();
        var activeEl = spotlightResults.querySelector('.spotlight-row.active');
        if (activeEl) activeEl.scrollIntoView({ block: 'nearest' });
      } else if (e.key === 'Enter') {
        e.preventDefault();
        var chosen = currentSpotlightMatches[spotlightActiveIdx];
        closeSpotlight();
        if (chosen) chosen.action();
      }
    });
  }
  if (spotlightResults) {
    spotlightResults.addEventListener('click', function (e) {
      var btn = e.target.closest('button[data-spot-idx]');
      if (!btn) return;
      var chosen = currentSpotlightMatches[Number(btn.getAttribute('data-spot-idx'))];
      closeSpotlight();
      if (chosen) chosen.action();
    });
  }

  /* Global keyboard shortcuts + fixed figsmith:guide-escape parent notification */
  document.addEventListener('keydown', function (e) {
    var target = e.target;
    var inEditable = target && ((/^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName) && target.type !== 'range') || target.isContentEditable);

    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      if (spotlightBackdrop && spotlightBackdrop.classList.contains('open')) closeSpotlight();
      else openSpotlight();
      return;
    }

    if (!inEditable && e.key === '/') {
      e.preventDefault();
      openSpotlight();
      return;
    }

    if (e.key === 'Escape') {
      if (proofDialog && proofDialog.open) {
        if (proofDialog.close) proofDialog.close();
        else proofDialog.removeAttribute('open');
        return;
      }
      if (spotlightBackdrop && spotlightBackdrop.classList.contains('open')) {
        closeSpotlight();
        return;
      }
      if (readerBackdrop && readerBackdrop.classList.contains('open')) {
        closeReader();
        return;
      }
      if (navLinks && navLinks.classList.contains('open')) {
        setMenuOpen(false);
        if (menuBtn) menuBtn.focus();
        return;
      }
      if (window.parent && window.parent !== window) {
        try { window.parent.postMessage({ type: 'figsmith:guide-escape' }, '*'); } catch (_) {}
      }
    }
  });

  /* --------------------------------------------------------------------------
     13. Initialize V2 Motion Layer (after all dynamic .segmented controls exist)
     -------------------------------------------------------------------------- */
  if (M && M.initMotion) {
    M.initMotion(document);
  }
})();
