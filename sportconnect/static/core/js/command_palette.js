/* SportConnect command palette + keyboard shortcuts.
   Ctrl/Cmd+K opens the palette, "/" focuses search, "?" opens shortcut help. */
(function () {
  "use strict";

  var paletteUrl = null;
  var meta = document.querySelector('meta[name="palette-url"]');
  if (meta) paletteUrl = meta.getAttribute("content");

  var overlay = document.getElementById("sc-palette-overlay");
  var input = document.getElementById("sc-palette-input");
  var resultsEl = document.getElementById("sc-palette-results");
  var shortcutsOverlay = document.getElementById("sc-shortcuts-overlay");

  var items = [];
  var remoteItems = [];
  var actionItems = [];
  var activeIndex = -1;
  var debounceTimer = null;

  var actionsEl = document.getElementById("sc-quick-actions");
  if (actionsEl) {
    try { actionItems = JSON.parse(actionsEl.textContent) || []; } catch (e) { actionItems = []; }
    actionItems.forEach(function (a) { a.type = "Action"; });
  }

  function actionMatches(q) {
    if (!q) return actionItems;
    q = q.toLowerCase();
    return actionItems.filter(function (a) {
      return (a.label + " " + (a.keywords || "")).toLowerCase().indexOf(q) !== -1;
    });
  }

  function rebuild() {
    var q = input ? input.value.trim() : "";
    items = actionMatches(q).concat(remoteItems);
    activeIndex = items.length ? 0 : -1;
    render(items);
  }

  function isTypingTarget(el) {
    if (!el) return false;
    var tag = el.tagName;
    return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || el.isContentEditable;
  }

  function openPalette() {
    if (!overlay) return;
    overlay.hidden = false;
    remoteItems = [];
    input.value = "";
    rebuild();
    input.focus();
  }

  function closePalette() {
    if (overlay) overlay.hidden = true;
  }

  function openShortcuts() {
    if (shortcutsOverlay) shortcutsOverlay.hidden = false;
  }

  function closeShortcuts() {
    if (shortcutsOverlay) shortcutsOverlay.hidden = true;
  }

  function render(itemsList) {
    resultsEl.innerHTML = "";
    if (!itemsList.length) {
      resultsEl.innerHTML = '<div class="sc-palette__empty">No results</div>';
      return;
    }
    itemsList.forEach(function (item, i) {
      var div = document.createElement("div");
      div.className = "sc-palette__item" + (i === activeIndex ? " sc-palette__item--active" : "");
      div.setAttribute("data-index", i);
      var label = document.createElement("span");
      label.textContent = item.label;
      var type = document.createElement("small");
      type.textContent = item.type;
      div.appendChild(label);
      div.appendChild(type);
      div.addEventListener("click", function () { navigate(item); });
      resultsEl.appendChild(div);
    });
  }

  function navigate(item) {
    if (item && item.url) window.location.href = item.url;
  }

  function moveActive(delta) {
    if (!items.length) return;
    activeIndex = (activeIndex + delta + items.length) % items.length;
    render(items);
    var el = resultsEl.querySelector('.sc-palette__item[data-index="' + activeIndex + '"]');
    if (el) el.scrollIntoView({ block: "nearest" });
  }

  function search(q) {
    if (!paletteUrl) return;
    fetch(paletteUrl + "?q=" + encodeURIComponent(q), {
      headers: { "Accept": "application/json" },
      credentials: "same-origin",
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        remoteItems = data.results || [];
        rebuild();
      })
      .catch(function () {});
  }

  if (input) {
    input.addEventListener("input", function () {
      clearTimeout(debounceTimer);
      var q = input.value.trim();
      debounceTimer = setTimeout(function () {
        if (q.length >= 2) search(q);
        else { remoteItems = []; rebuild(); }
      }, 180);
    });
    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); moveActive(1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); moveActive(-1); }
      else if (e.key === "Enter") {
        e.preventDefault();
        if (activeIndex >= 0 && items[activeIndex]) navigate(items[activeIndex]);
      } else if (e.key === "Escape") {
        closePalette();
      }
    });
  }

  if (overlay) {
    overlay.addEventListener("click", function (e) {
      if (e.target === overlay) closePalette();
    });
  }
  var shortcutsClose = document.getElementById("sc-shortcuts-close");
  if (shortcutsClose) shortcutsClose.addEventListener("click", closeShortcuts);
  if (shortcutsOverlay) {
    shortcutsOverlay.addEventListener("click", function (e) {
      if (e.target === shortcutsOverlay) closeShortcuts();
    });
  }

  document.addEventListener("keydown", function (e) {
    var mod = e.ctrlKey || e.metaKey;
    if (mod && (e.key === "k" || e.key === "K")) {
      e.preventDefault();
      if (overlay && overlay.hidden) openPalette(); else closePalette();
      return;
    }
    if (e.key === "Escape") {
      closePalette();
      closeShortcuts();
      return;
    }
    if (isTypingTarget(e.target)) return;
    if (e.key === "/") {
      e.preventDefault();
      var searchInput = document.querySelector('.sc-navbar__search input, input[name="q"], #id_q');
      if (searchInput) searchInput.focus();
      else if (paletteUrl) { openPalette(); }
      return;
    }
    if (e.key === "?") {
      e.preventDefault();
      if (shortcutsOverlay && shortcutsOverlay.hidden) openShortcuts(); else closeShortcuts();
    }
  });
})();
