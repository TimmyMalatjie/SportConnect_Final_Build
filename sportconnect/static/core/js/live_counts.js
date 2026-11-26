// Polls /live/counts/ and keeps navbar/sidebar badges in sync without reload.
(function () {
  var ENDPOINT = document.querySelector('meta[name="live-counts-url"]');
  if (!ENDPOINT) { return; }
  var url = ENDPOINT.getAttribute('content');
  var INTERVAL_MS = 30000;

  function applyCounts(counts) {
    document.querySelectorAll('[data-live-badge]').forEach(function (el) {
      var key = el.getAttribute('data-live-badge');
      var value = counts[key];
      if (value === undefined) { return; }
      el.textContent = value;
      el.hidden = value <= 0;
    });
  }

  function poll() {
    fetch(url, { credentials: 'same-origin', headers: { 'Accept': 'application/json' } })
      .then(function (res) { return res.ok ? res.json() : null; })
      .then(function (data) { if (data) { applyCounts(data); } })
      .catch(function () { /* silent: badges refresh on next poll or reload */ });
  }

  poll();
  setInterval(poll, INTERVAL_MS);
})();
