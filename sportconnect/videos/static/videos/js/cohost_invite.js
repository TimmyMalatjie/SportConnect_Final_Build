/* Username autocomplete for the co-host invite form on livestream detail. */
(function () {
  "use strict";

  var input = document.getElementById("cohost-username");
  var searchUrl = window.COHOST_SEARCH_URL;
  if (!input || !searchUrl) return;

  var list = document.createElement("ul");
  list.className = "sc-autocomplete";
  list.style.cssText =
    "position:absolute;background:#fff;border:1px solid #ddd;border-radius:6px;list-style:none;margin:4px 0;padding:4px 0;max-height:200px;overflow:auto;z-index:10;display:none;";
  input.parentNode.style.position = "relative";
  input.parentNode.appendChild(list);

  var timer = null;
  input.addEventListener("input", function () {
    clearTimeout(timer);
    var q = input.value.trim();
    if (q.length < 2) {
      list.style.display = "none";
      return;
    }
    timer = setTimeout(function () {
      fetch(searchUrl + "?q=" + encodeURIComponent(q), {
        headers: { "Accept": "application/json" },
      })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          list.innerHTML = "";
          (data.results || []).forEach(function (u) {
            var li = document.createElement("li");
            li.textContent = u.username;
            li.style.cssText = "padding:6px 12px;cursor:pointer;";
            li.addEventListener("click", function () {
              input.value = u.username;
              list.style.display = "none";
            });
            list.appendChild(li);
          });
          list.style.display = (data.results || []).length ? "block" : "none";
        })
        .catch(function () {});
    }, 250);
  });

  document.addEventListener("click", function (e) {
    if (!list.contains(e.target) && e.target !== input) {
      list.style.display = "none";
    }
  });
})();
