/* Live stream watch-page enhancements: polls activity snapshot every 10s,
 * submits votes and chat messages via fetch for a no-reload experience.
 */
(function () {
  "use strict";

  var activityUrl = window.STREAM_ACTIVITY_URL;
  var csrfInput = document.getElementById("csrf-token");
  var csrfToken = csrfInput ? csrfInput.value : "";

  function csrf() {
    if (csrfToken) return csrfToken;
    var input = document.querySelector("[name=csrfmiddlewaretoken]");
    return input ? input.value : "";
  }

  /* ── Poll voting via fetch ─────────────────────────────────────────── */
  document.querySelectorAll(".sc-poll__vote-form").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var btn = event.submitter || form.querySelector("button[type=submit]");
      if (!btn || !btn.name) return;
      var body = new URLSearchParams();
      body.append("csrfmiddlewaretoken", csrf());
      body.append("option_id", btn.value);
      body.append("next", "watch");
      fetch(form.action, {
        method: "POST",
        headers: { "Accept": "application/json", "X-CSRFToken": csrf() },
        body: body,
      })
        .then(function (r) { return r.json(); })
        .then(function (data) { if (data.ok) refreshActivity(); })
        .catch(function () { form.submit(); });
    });
  });

  /* ── Chat submit via fetch ─────────────────────────────────────────── */
  var chatForm = document.getElementById("stream-chat-form");
  var chatWs = null;

  function connectChatWs() {
    var url = window.STREAM_CHAT_WS_URL;
    if (!url || !("WebSocket" in window)) return;
    try {
      chatWs = new WebSocket(url);
    } catch (e) {
      chatWs = null;
      return;
    }
    chatWs.onmessage = function (event) {
      var data;
      try { data = JSON.parse(event.data); } catch (e) { return; }
      if (data.type === "history") {
        if (data.messages && data.messages.length) renderChat(data.messages);
      } else if (data.type === "chat_message") {
        refreshActivity();
      }
    };
    chatWs.onclose = function () { chatWs = null; };
    chatWs.onerror = function () { /* fall back to polling */ };
  }
  connectChatWs();

  if (chatForm) {
    chatForm.addEventListener("submit", function (event) {
      event.preventDefault();
      var input = chatForm.querySelector("[name=body]");
      var body = input.value.trim();
      if (!body) return;
      if (chatWs && chatWs.readyState === WebSocket.OPEN) {
        chatWs.send(JSON.stringify({ type: "message", body: body }));
        input.value = "";
        return;
      }
      var data = new URLSearchParams();
      data.append("csrfmiddlewaretoken", csrf());
      data.append("body", body);
      data.append("next", "watch");
      fetch(chatForm.action, {
        method: "POST",
        headers: { "X-CSRFToken": csrf() },
        body: data,
      })
        .then(function () {
          input.value = "";
          refreshActivity();
        })
        .catch(function () { chatForm.submit(); });
    });
  }

  /* ── Activity polling ──────────────────────────────────────────────── */
  var chatList = document.getElementById("stream-chat-list");
  var viewerCount = document.getElementById("viewer-count");
  var pollsContainer = document.getElementById("stream-polls");

  function renderChat(messages) {
    if (!chatList) return;
    chatList.innerHTML = "";
    if (!messages.length) {
      chatList.innerHTML = '<li class="sc-text--muted">No messages yet — say hi!</li>';
      return;
    }
    messages.forEach(function (m) {
      var li = document.createElement("li");
      li.dataset.messageId = m.id;
      if (m.is_pinned) li.className = "sc-chat-message--pinned";
      var strong = document.createElement("strong");
      strong.textContent = m.author + ": ";
      li.appendChild(strong);
      li.appendChild(document.createTextNode(m.body));
      var time = document.createElement("span");
      time.className = "sc-card__meta";
      time.textContent = " " + new Date(m.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
      li.appendChild(time);
      if (window.STREAM_USER_ID && m.author_id && m.author_id !== window.STREAM_USER_ID && window.STREAM_REPORT_URL) {
        var report = document.createElement("a");
        report.href = window.STREAM_REPORT_URL + m.id + "&next=" + encodeURIComponent(window.location.pathname);
        report.className = "sc-btn sc-btn--text sc-btn--sm sc-text-danger";
        report.textContent = "Report";
        li.appendChild(report);
      }
      chatList.appendChild(li);
    });
    chatList.scrollTop = chatList.scrollHeight;
  }

  function renderPolls(polls) {
    if (!pollsContainer) return;
    pollsContainer.querySelectorAll(".sc-poll").forEach(function (el) { el.remove(); });
    var wrapper = pollsContainer.querySelector(".sc-card__body") || pollsContainer;
    polls.forEach(function (p) {
      var div = document.createElement("div");
      div.className = "sc-poll";
      div.dataset.pollId = p.id;
      var q = document.createElement("p");
      var strong = document.createElement("strong");
      strong.textContent = p.question;
      q.appendChild(strong);
      if (!p.is_active) {
        var badge = document.createElement("span");
        badge.className = "sc-badge";
        badge.textContent = " Closed";
        q.appendChild(badge);
      }
      div.appendChild(q);
      if (p.user_vote) {
        var voted = p.options.filter(function (o) { return o.id === p.user_vote; })[0];
        var voteNote = document.createElement("p");
        voteNote.className = "sc-card__meta";
        voteNote.textContent = "You voted: " + (voted ? voted.text : "");
        div.appendChild(voteNote);
      }
      var ul = document.createElement("ul");
      ul.className = "sc-poll__options";
      p.options.forEach(function (o) {
        var li = document.createElement("li");
        li.className = "sc-poll__option-row";
        if (p.is_active) {
          var form = document.createElement("form");
          form.method = "post";
          form.className = "sc-poll__vote-form";
          form.innerHTML =
            '<input type="hidden" name="csrfmiddlewaretoken" value="' + csrf() + '">' +
            '<input type="hidden" name="next" value="watch">';
          var btn = document.createElement("button");
          btn.type = "submit";
          btn.name = "option_id";
          btn.value = o.id;
          btn.className = "sc-btn sc-btn--secondary sc-btn--sm sc-poll__option";
          btn.textContent = o.text;
          form.appendChild(btn);
          li.appendChild(form);
        } else {
          var label = document.createElement("span");
          label.className = "sc-poll__option-label";
          label.textContent = o.text;
          li.appendChild(label);
        }
        var tally = document.createElement("span");
        tally.className = "sc-card__meta sc-poll__tally";
        tally.dataset.optionId = o.id;
        tally.textContent = o.count + " vote" + (o.count === 1 ? "" : "s") + " · " + o.percent + "%";
        li.appendChild(tally);
        ul.appendChild(li);
      });
      div.appendChild(ul);
      var total = document.createElement("p");
      total.className = "sc-card__meta";
      total.textContent = p.total + " vote" + (p.total === 1 ? "" : "s");
      div.appendChild(total);
      wrapper.appendChild(div);
    });
    // Re-bind vote forms created by renderPolls
    wrapper.querySelectorAll(".sc-poll__vote-form").forEach(function (form) {
      if (form.dataset.bound) return;
      form.dataset.bound = "1";
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        var btn = event.submitter || form.querySelector("button[type=submit]");
        var body = new URLSearchParams();
        body.append("csrfmiddlewaretoken", csrf());
        body.append("option_id", btn.value);
        body.append("next", "watch");
        var voteUrl = (window.STREAM_VOTE_URL || "").replace("/0/", "/" + p.id + "/");
        form.action = voteUrl;
        fetch(voteUrl, {
          method: "POST",
          headers: { "Accept": "application/json", "X-CSRFToken": csrf() },
          body: body,
        }).then(function () { refreshActivity(); }).catch(function () {});
      });
    });
  }

  function refreshActivity() {
    if (!activityUrl) return;
    fetch(activityUrl, { headers: { "Accept": "application/json" } })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        renderChat(data.chat || []);
        if (viewerCount) {
          viewerCount.textContent = "· " + (data.viewer_count || 0) + " watching";
        }
        renderPolls(data.polls || []);
      })
      .catch(function () { /* keep last snapshot on transient errors */ });
  }

  if (activityUrl) {
    refreshActivity();
    setInterval(refreshActivity, 10000);
  }
})();
