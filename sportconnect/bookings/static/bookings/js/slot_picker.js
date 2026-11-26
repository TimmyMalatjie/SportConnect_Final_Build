/* Interactive availability slot picker for the booking form.
 * Fetches bookable start times from bookings:availability_slots and renders
 * selectable buttons that populate the starts_at datetime input.
 */
(function () {
  "use strict";

  var serviceSelect = document.getElementById("id_service");
  var startsAtInput = document.getElementById("id_starts_at");
  if (!serviceSelect || !startsAtInput) return;

  var container = document.createElement("div");
  container.className = "sc-slot-picker";
  container.innerHTML =
    '<p class="sc-text--muted sc-mt-1">Pick a date to see available times:</p>' +
    '<input type="date" class="sc-input sc-input--date" id="slot-picker-date">' +
    '<div class="sc-slot-picker__slots" id="slot-picker-slots"></div>';
  startsAtInput.closest(".sc-field, .form-group, div")?.appendChild(container) ||
    startsAtInput.parentNode.appendChild(container);

  var dateInput = container.querySelector("#slot-picker-date");
  var slotsBox = container.querySelector("#slot-picker-slots");
  var slotsUrl = window.BOOKING_SLOTS_URL || "";
  if (!slotsUrl) return;

  function loadSlots() {
    slotsBox.innerHTML = '<p class="sc-text--muted">Loading…</p>';
    var serviceId = serviceSelect.value;
    var date = dateInput.value;
    if (!serviceId || !date) {
      slotsBox.innerHTML = "";
      return;
    }
    fetch(slotsUrl + "?service=" + encodeURIComponent(serviceId) + "&date=" + encodeURIComponent(date), {
      headers: { "Accept": "application/json" },
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        slotsBox.innerHTML = "";
        var slots = data.slots || [];
        if (!slots.length) {
          slotsBox.innerHTML = '<p class="sc-text--muted">No available times on this date — try another day.</p>';
          return;
        }
        slots.forEach(function (iso) {
          var btn = document.createElement("button");
          btn.type = "button";
          btn.className = "sc-btn sc-btn--secondary sc-slot-picker__slot";
          var d = new Date(iso);
          btn.textContent = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
          btn.addEventListener("click", function () {
            slotsBox.querySelectorAll(".sc-slot-picker__slot").forEach(function (b) {
              b.classList.remove("sc-slot-picker__slot--active");
            });
            btn.classList.add("sc-slot-picker__slot--active");
            var pad = function (n) { return String(n).padStart(2, "0"); };
            startsAtInput.value =
              d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()) +
              "T" + pad(d.getHours()) + ":" + pad(d.getMinutes());
          });
          slotsBox.appendChild(btn);
        });
      })
      .catch(function () {
        slotsBox.innerHTML = '<p class="sc-text--muted">Could not load availability — enter a time manually below.</p>';
      });
  }

  dateInput.min = new Date().toISOString().slice(0, 10);
  dateInput.addEventListener("change", loadSlots);
  serviceSelect.addEventListener("change", loadSlots);
})();
