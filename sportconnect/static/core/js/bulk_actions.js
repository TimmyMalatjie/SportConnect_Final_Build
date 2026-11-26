/* bulk_actions.js — progressive enhancement for includes/_bulk_bar.html.
 * Watches checkboxes matching [data-bulk-item] inside a [data-bulk-scope]
 * container, unhides the bar, shows the count, and injects the checked
 * values as hidden "ids" inputs before the bar form submits.
 * Without JS the bar stays hidden and per-row actions remain available.
 */
(function () {
  'use strict';

  function itemsIn(scope) {
    return Array.prototype.slice.call(scope.querySelectorAll('[data-bulk-item]'));
  }

  function checkedItems(scope) {
    return itemsIn(scope).filter(function (el) { return el.checked; });
  }

  function syncBar(scope) {
    var bar = scope.querySelector('[data-bulk-bar]');
    if (!bar) { return; }
    var checked = checkedItems(scope);
    var countEl = bar.querySelector('[data-bulk-count]');
    if (countEl) { countEl.textContent = String(checked.length); }
    bar.hidden = checked.length === 0;
    // Keep hidden id inputs in sync so the POST carries the selection.
    var holder = bar.querySelector('[data-bulk-ids]');
    if (holder) {
      holder.innerHTML = '';
      var fieldName = (scope.dataset.bulkName || 'ids');
      checked.forEach(function (el) {
        var input = document.createElement('input');
        input.type = 'hidden';
        input.name = fieldName;
        input.value = el.value;
        holder.appendChild(input);
      });
    }
  }

  document.addEventListener('change', function (event) {
    var item = event.target;
    if (!item || !item.matches || !item.matches('[data-bulk-item]')) { return; }
    var scope = item.closest('[data-bulk-scope]');
    if (scope) { syncBar(scope); }
  });

  document.addEventListener('click', function (event) {
    var clear = event.target.closest('[data-bulk-clear]');
    if (!clear) { return; }
    var scope = clear.closest('[data-bulk-scope]');
    if (!scope) { return; }
    itemsIn(scope).forEach(function (el) { el.checked = false; });
    syncBar(scope);
  });

  document.addEventListener('submit', function (event) {
    var form = event.target;
    if (!form || !form.matches || !form.matches('form[data-bulk-form]')) { return; }
    var scope = form.closest('[data-bulk-scope]');
    if (scope) { syncBar(scope); }
    if (!scope || checkedItems(scope).length === 0) {
      event.preventDefault();
    }
  });

  // Initial state for server-rendered pages that arrive with selections.
  document.querySelectorAll('[data-bulk-scope]').forEach(syncBar);
})();
