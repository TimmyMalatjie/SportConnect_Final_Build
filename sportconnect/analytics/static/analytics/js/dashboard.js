/* Analytics dashboard charts — reads #analytics-chart-data JSON. */
(function () {
  var node = document.getElementById("analytics-chart-data");
  if (!node || typeof Chart === "undefined") return;
  var data = JSON.parse(node.textContent);

  function scC(n) {
    return getComputedStyle(document.documentElement)
      .getPropertyValue("--sc-chart-" + n)
      .trim();
  }
  var PALETTE = [scC(1), scC(2), scC(3), scC(4), scC(5), scC(6)];

  function dayLabel(d) {
    return d.day ? String(d.day).slice(0, 10) : "";
  }
  function dayValues(rows, key) {
    return (rows || []).map(function (d) { return d[key]; });
  }

  function lineChart(id, rows, key, label, color) {
    var el = document.getElementById(id);
    if (!el || !rows || !rows.length) return;
    new Chart(el, {
      type: "line",
      data: {
        labels: rows.map(dayLabel),
        datasets: [{
          label: label,
          data: dayValues(rows, key),
          borderColor: color || scC(1),
          backgroundColor: "rgba(10,132,255,.08)",
          tension: 0.3,
          fill: true,
        }],
      },
      options: { responsive: true },
    });
  }

  function barChart(id, rows, key, label, color) {
    var el = document.getElementById(id);
    if (!el || !rows || !rows.length) return;
    new Chart(el, {
      type: "bar",
      data: {
        labels: rows.map(dayLabel),
        datasets: [{
          label: label,
          data: dayValues(rows, key),
          backgroundColor: color || scC(2),
        }],
      },
      options: { responsive: true },
    });
  }

  function doughnutChart(id, rows, labelKey, valueKey, label) {
    var el = document.getElementById(id);
    if (!el || !rows || !rows.length) return;
    new Chart(el, {
      type: "doughnut",
      data: {
        labels: rows.map(function (r) { return r[labelKey]; }),
        datasets: [{
          label: label,
          data: rows.map(function (r) { return r[valueKey]; }),
          backgroundColor: PALETTE,
        }],
      },
      options: { responsive: true },
    });
  }

  function hbarChart(id, rows, labelKey, valueKey, label) {
    var el = document.getElementById(id);
    if (!el || !rows || !rows.length) return;
    new Chart(el, {
      type: "bar",
      data: {
        labels: rows.map(function (r) { return r[labelKey]; }),
        datasets: [{
          label: label,
          data: rows.map(function (r) { return r[valueKey]; }),
          backgroundColor: scC(4),
        }],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        plugins: { legend: { display: false } },
      },
    });
  }

  lineChart("profileViewsChart", data.profile_views, "views", "Profile views", scC(1));
  barChart("followerGrowthChart", data.follower_growth, "followers", "New followers", scC(2));
  lineChart("impressionsChart", data.impressions, "total", "Impressions", scC(6));
  barChart("conversionsChart", data.conversions, "total", "Conversions", scC(3));
  barChart("engagementChart", data.engagement, "total", "Reactions + comments", scC(2));
  doughnutChart("reactionChart", data.reaction_breakdown, "label", "total", "Reactions");
  hbarChart("topPostsChart", data.top_posts, "label", "engagement", "Engagement");

  if (data.athlete && data.athlete.training_minutes) {
    lineChart(
      "trainingMinutesChart",
      data.athlete.training_minutes,
      "minutes",
      "Training minutes",
      scC(2)
    );
  }

  if (data.professional) {
    var pro = data.professional;
    var hourlyEl = document.getElementById("hourlyViewsChart");
    if (hourlyEl && pro.hourly_profile_views && pro.hourly_profile_views.length) {
      new Chart(hourlyEl, {
        type: "bar",
        data: {
          labels: pro.hourly_profile_views.map(function (h) {
            return String(h.hour).padStart(2, "0") + ":00";
          }),
          datasets: [{
            label: "Profile views by hour",
            data: pro.hourly_profile_views.map(function (h) { return h.views; }),
            backgroundColor: scC(1),
          }],
        },
        options: { responsive: true },
      });
    }
    doughnutChart(
      "audienceRolesChart",
      pro.audience_roles,
      "label",
      "count",
      "Audience"
    );
    doughnutChart(
      "bookingStatusChart",
      pro.booking_status,
      "label",
      "total",
      "Bookings"
    );
    lineChart(
      "bookingTrendChart",
      pro.booking_trend,
      "total",
      "Bookings",
      scC(3)
    );
  }

  (data.teams || []).forEach(function (team, index) {
    var n = index + 1;
    hbarChart(
      "teamApplicationsChart" + n,
      team.applications,
      "label",
      "count",
      "Applications"
    );
    doughnutChart(
      "teamActivityChart" + n,
      [
        { label: "Regular", count: team.member_activity.regular },
        { label: "Occasional", count: team.member_activity.occasional },
        { label: "Inactive", count: team.member_activity.inactive },
      ],
      "label",
      "count",
      "Member activity"
    );
    hbarChart(
      "teamAttendanceChart" + n,
      team.event_attendance,
      "title",
      "count",
      "Attended"
    );
  });

  // Charts inside collapsed <details> render at 0×0 — resize on open.
  document.querySelectorAll("details.sc-collapse--details").forEach(function (d) {
    d.addEventListener("toggle", function () {
      if (!d.open || typeof Chart === "undefined") return;
      d.querySelectorAll("canvas").forEach(function (c) {
        var chart = Chart.getChart(c);
        if (chart) { chart.resize(); }
      });
    });
  });
})();
