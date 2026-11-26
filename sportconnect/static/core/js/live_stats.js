// Polls /live/stats/ and updates [data-stat] badges in place, plus toasts.
(function () {
  var META = document.querySelector('meta[name="live-stats-url"]');
  if (!META) { return; }
  var BASE = META.getAttribute('content');
  var INTERVAL_MS = 30000;
  var lastUnread = null;

  function toastContainer() {
    var el = document.getElementById('sc-toast-container');
    if (!el) {
      el = document.createElement('div');
      el.id = 'sc-toast-container';
      el.className = 'sc-toast-container';
      document.body.appendChild(el);
    }
    return el;
  }

  function showToast(message, href) {
    var box = toastContainer();
    var toast = document.createElement('div');
    toast.className = 'sc-toast';
    if (href) {
      var a = document.createElement('a');
      a.href = href;
      a.style.color = 'inherit';
      a.textContent = message;
      toast.appendChild(a);
    } else {
      toast.textContent = message;
    }
    box.appendChild(toast);
    setTimeout(function () { toast.remove(); }, 8000);
  }

  function applyStats(stats, scope) {
    var root = scope || document;
    root.querySelectorAll('[data-stat]').forEach(function (el) {
      var key = el.getAttribute('data-stat');
      if (stats[key] === undefined) { return; }
      el.textContent = stats[key];
      el.classList.add('sc-stat-live');
    });
  }

  function poll(url, scope) {
    fetch(url, { credentials: 'same-origin', headers: { 'Accept': 'application/json' } })
      .then(function (res) { return res.ok ? res.json() : null; })
      .then(function (data) {
        if (!data || !data.stats) { return; }
        applyStats(data.stats, scope);
        var unread = data.stats.unread_notifications;
        if (unread !== undefined && lastUnread !== null && unread > lastUnread) {
          var meta = document.querySelector('meta[name="notifications-url"]');
          showToast('You have ' + unread + ' unread notification' + (unread === 1 ? '' : 's'),
            meta ? meta.getAttribute('content') : null);
        }
        if (unread !== undefined) { lastUnread = unread; }
      })
      .catch(function () { /* silent: stats refresh on next poll or reload */ });
  }

  function pollAll() {
    poll(BASE);
    document.querySelectorAll('[data-live-stats-url]').forEach(function (el) {
      poll(el.getAttribute('data-live-stats-url'), el);
    });
  }

  pollAll();
  setInterval(pollAll, INTERVAL_MS);
})();
