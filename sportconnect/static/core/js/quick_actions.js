/* quick_actions.js — progressive enhancement for includes/_quick_actions.html
 * and any <form data-quick-action>. Intercepts POST submits, sends fetch,
 * and swaps the returned HTML fragment into the target region. Without JS
 * the forms submit normally (full page reload).
 *
 * Contract:
 *   form[data-quick-action]  — POST form to enhance
 *   form[data-quick-target]  — CSS selector of the region to replace
 *                              (default: the form's closest [data-quick-region]
 *                              or the form's parent element)
 *   form[data-confirm]       — optional confirm() text before submitting
 *   response: HTML fragment  — swapped into target
 *   response: JSON {"html": "...", "message": "...", "redirect": "..."}
 *     html → swapped; message → shown via sc-toast if present; redirect → location
 */
(function () {
  'use strict';

  function csrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
  }

  function toast(message) {
    if (!message) { return; }
    var el = document.createElement('div');
    el.className = 'sc-toast';
    el.setAttribute('role', 'status');
    el.textContent = message;
    document.body.appendChild(el);
    setTimeout(function () { el.classList.add('sc-toast--show'); }, 10);
    setTimeout(function () {
      el.classList.remove('sc-toast--show');
      setTimeout(function () { el.remove(); }, 300);
    }, 3500);
  }

  function resolveTarget(form) {
    var sel = form.getAttribute('data-quick-target');
    if (sel) {
      var found = document.querySelector(sel);
      if (found) { return found; }
    }
    return form.closest('[data-quick-region]') || form.parentElement;
  }

  function applyResponse(form, response) {
    var target = resolveTarget(form);
    var contentType = response.headers.get('content-type') || '';
    if (contentType.indexOf('application/json') !== -1) {
      return response.json().then(function (data) {
        if (data.redirect) { window.location.href = data.redirect; return; }
        if (data.html && target) { target.outerHTML = data.html; }
        if (data.message) { toast(data.message); }
      });
    }
    return response.text().then(function (html) {
      if (target && html.trim()) { target.outerHTML = html; }
    });
  }

  document.addEventListener('submit', function (event) {
    var form = event.target;
    if (!form || !form.matches || !form.matches('form[data-quick-action]')) { return; }
    var confirmText = form.getAttribute('data-confirm');
    if (confirmText && !window.confirm(confirmText)) {
      event.preventDefault();
      return;
    }
    event.preventDefault();
    var submitter = event.submitter || null;
    var body = new FormData(form);
    if (submitter && submitter.name) { body.append(submitter.name, submitter.value); }
    var btn = form.querySelector('button[type="submit"], input[type="submit"]');
    if (btn) { btn.disabled = true; }
    fetch(form.action, {
      method: 'POST',
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
        'X-CSRFToken': csrfToken(),
      },
      body: body,
      credentials: 'same-origin',
    }).then(function (response) {
      if (response.redirected) { window.location.href = response.url; return null; }
      if (!response.ok) {
        return response.text().then(function (text) {
          var msg = 'Action failed (' + response.status + ')';
          try {
            var data = JSON.parse(text);
            if (data.message) { msg = data.message; }
            else if (data.error) { msg = data.error; }
          } catch (e) {}
          toast(msg);
        });
      }
      return applyResponse(form, response);
    }).catch(function () {
      toast('Network error — please try again.');
    }).finally(function () {
      if (btn) { btn.disabled = false; }
    });
  });
})();
