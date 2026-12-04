/**
 * Runtime ZH translation layer for simulator / tool components.
 *
 * Only loaded on the Chinese build (<html lang="zh...">).
 *
 * IMPORTANT: must run *after* React hydration. Touching text nodes before
 * hydration causes React error #418 (text content mismatch) because React
 * compares its own virtual DOM against the mutated real DOM. So we wait for
 * `load` + a short idle delay, then apply, then keep watching with a
 * debounced MutationObserver for components that mount later.
 */
(function () {
  if (!document.documentElement.lang.startsWith('zh')) return;

  var MAP = null;
  var applied = new WeakSet();   // text nodes already translated
  var SKIP_TAGS = { SCRIPT: 1, STYLE: 1, CODE: 1, PRE: 1, TEXTAREA: 1 };

  function load() {
    if (MAP) return Promise.resolve(MAP);
    // Root of the site (EN base), declared on the <html> element by Astro.
    // Falls back to deriving from this script's own URL, then to '/'.
    var html = document.documentElement;
    var root = html.getAttribute('data-zh-ui-root');
    if (!root) {
      var s = document.querySelector('script[src*="zh-ui.js"]');
      root = s ? s.src.replace(/zh-ui\.js.*$/, '') : '/';
    }
    if (root.slice(-1) !== '/') root += '/';
    var url = root + 'zh/data/zh-ui.json';
    return fetch(url)
      .then(function (r) { return r.ok ? r.json() : {}; })
      .then(function (j) { MAP = j || {}; return MAP; })
      .catch(function () { MAP = {}; return MAP; });
  }

  function lookup(s) {
    if (!s) return null;
    var t = s.trim();
    if (t.length < 4) return null;
    if (MAP[t]) return MAP[t];
    var collapsed = t.replace(/\s+/g, ' ');
    if (MAP[collapsed]) return MAP[collapsed];
    return null;
  }

  function translateTextNode(n) {
    if (!n.nodeValue || applied.has(n)) return 0;
    var zh = lookup(n.nodeValue);
    if (!zh) return 0;
    var lead = (n.nodeValue.match(/^\s*/) || [''])[0];
    var trail = (n.nodeValue.match(/\s*$/) || [''])[0];
    n.nodeValue = lead + zh + trail;
    applied.add(n);
    return 1;
  }

  function walk(root) {
    if (!root) return 0;
    var changed = 0;
    var it = document.createNodeIterator(root, NodeFilter.SHOW_TEXT, {
      acceptNode: function (node) {
        var p = node.parentNode;
        if (!p) return NodeFilter.FILTER_REJECT;
        if (SKIP_TAGS[p.nodeName]) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    var n;
    while ((n = it.nextNode())) changed += translateTextNode(n);
    return changed;
  }

  function translateAttrs(root) {
    if (!root || !root.querySelectorAll) return 0;
    var els = root.querySelectorAll('[placeholder],[title],[aria-label],[alt]');
    var changed = 0;
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      for (var k = 0; k < 4; k++) {
        var attr = ['placeholder', 'title', 'aria-label', 'alt'][k];
        var v = el.getAttribute(attr);
        if (!v) continue;
        var zh = lookup(v);
        if (zh && zh !== v.trim()) { el.setAttribute(attr, zh); changed++; }
      }
    }
    return changed;
  }

  function run(root) {
    return walk(root) + translateAttrs(root);
  }

  // ---- keep watching for late mounts, but never interrupt a render ----
  var pending = null;
  var mo = null;

  function schedule() {
    if (pending) return;
    pending = requestAnimationFrame(function () {
      pending = null;
      run(document.body);
    });
  }

  function startObserver() {
    if (mo) return;
    mo = new MutationObserver(function (muts) {
      for (var i = 0; i < muts.length; i++) {
        if (muts[i].addedNodes && muts[i].addedNodes.length) { schedule(); return; }
        if (muts[i].type === 'characterData') { schedule(); return; }
      }
    });
    mo.observe(document.body, { childList: true, subtree: true, characterData: true });
  }

  function boot() {
    load().then(function () {
      // Let React finish hydrating first — that is what triggered error #418.
      var go = function () {
        run(document.body);
        startObserver();
        // a few late passes for lazily-rendered panes
        [400, 1200, 2500].forEach(function (ms) {
          setTimeout(function () { run(document.body); }, ms);
        });
      };
      if (window.requestIdleCallback) {
        window.requestIdleCallback(go, { timeout: 1500 });
      } else {
        setTimeout(go, 60);
      }
    });
  }

  // wait for full load (all JS chunks done) rather than DOMContentLoaded
  if (document.readyState === 'complete') {
    boot();
  } else {
    window.addEventListener('load', boot, { once: true });
  }
})();
