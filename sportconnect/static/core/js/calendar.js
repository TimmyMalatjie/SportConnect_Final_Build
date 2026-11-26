/* Unified calendar — FullCalendar bootstrap for #sc-calendar. */
(function () {
  var mount = document.getElementById("sc-calendar");
  if (!mount || typeof FullCalendar === "undefined") return;

  var feedUrl = mount.getAttribute("data-feed-url");
  var scope = mount.getAttribute("data-default-scope") || "mine";

  function currentFilters() {
    var params = new URLSearchParams();
    params.set("scope", scope);
    if (scope === "discover") {
      ["event_type", "interest", "q"].forEach(function (name) {
        var input = document.querySelector(
          '.sc-calendar-filters [name="' + name + '"]'
        );
        if (input && input.value) params.set(name, input.value);
      });
    }
    return params;
  }

  var calendar = new FullCalendar.Calendar(mount, {
    initialView: "dayGridMonth",
    headerToolbar: {
      left: "prev,next today",
      center: "title",
      right: "dayGridMonth,timeGridWeek,listWeek",
    },
    height: "auto",
    nowIndicator: true,
    editable: false,
    navLinks: true,
    events: function (info, successCallback, failureCallback) {
      var params = currentFilters();
      params.set("start", info.start.toISOString());
      params.set("end", info.end.toISOString());
      fetch(feedUrl + "?" + params.toString(), {
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      })
        .then(function (response) {
          if (!response.ok) throw new Error("Calendar feed " + response.status);
          return response.json();
        })
        .then(successCallback)
        .catch(function (error) {
          if (!mount.querySelector(".sc-calendar-error")) {
            var notice = document.createElement("p");
            notice.className = "sc-empty-state sc-calendar-error";
            notice.setAttribute("role", "alert");
            notice.textContent =
              "Couldn't load calendar items. Check your connection and try again.";
            mount.parentNode.insertBefore(notice, mount.nextSibling);
          }
          failureCallback(error);
        });
    },
  });

  calendar.render();

  document.querySelectorAll(".sc-calendar-scope").forEach(function (btn) {
    btn.addEventListener("click", function () {
      scope = btn.getAttribute("data-scope") || "mine";
      document.querySelectorAll(".sc-calendar-scope").forEach(function (other) {
        var active = other === btn;
        other.classList.toggle("sc-btn--primary", active);
        other.classList.toggle("sc-btn--secondary", !active);
        other.setAttribute("aria-pressed", String(active));
      });
      document.querySelectorAll(".sc-calendar-filters").forEach(function (form) {
        form.hidden = form.getAttribute("data-scope-panel") !== scope;
      });
      calendar.refetchEvents();
    });
  });

  document
    .querySelectorAll(".sc-calendar-filters")
    .forEach(function (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        calendar.refetchEvents();
      });
    });
})();
