/* inline_edit.js — progressive enhancement for includes/_inline_edit.html
 * Click-to-edit: toggles the hidden form, submits via fetch, and replaces
 * the whole [data-inline-edit] region with the returned fragment.
 * Without JS the underlying form still submits as a normal POST.
 */
(function () {
  'use strict';

  function csrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
  }

  function regionFor(el) {
    return el.closest('[data-inline-edit]');
  }

  function setEditing(region, editing) {
    var view = region.querySelector('.sc-inline-edit__view');
    var form = region.querySelector('[data-inline-edit-form]');
    if (view) { view.hidden = editing; }
    if (form) { form.hidden = !editing; }
    var input = form && form.querySelector('input:not([type="hidden"]), select, textarea');
    if (editing && input) { input.focus(); input.select && input.select(); }
  }

  document.addEventListener('click', function (event) {
    var start = event.target.closest('[data-inline-edit-start]');
    if (start) {
      var region = regionFor(start);
      if (region) { setEditing(region, true); }
      return;
    }
    var cancel = event.target.closest('[data-inline-edit-cancel]');
    if (cancel) {
      var cancelRegion = regionFor(cancel);
      if (cancelRegion) { setEditing(cancelRegion, false); }
    }
  });

  document.addEventListener('submit', function (event) {
    var form = event.target;
    if (!form || !form.matches || !form.matches('form[data-inline-edit-form]')) { return; }
    event.preventDefault();
    var region = regionFor(form);
    var submitBtn = form.querySelector('button[type="submit"]');
    if (submitBtn) { submitBtn.disabled = true; }
    fetch(form.action, {
      method: 'POST',
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
        'X-CSRFToken': csrfToken(),
      },
      body: new FormData(form),
      credentials: 'same-origin',
    }).then(function (response) {
      if (response.redirected) { window.location.href = response.url; return null; }
      var contentType = response.headers.get('content-type') || '';
      if (contentType.indexOf('application/json') !== -1) {
        return response.json().then(function (data) {
          if (data.redirect) { window.location.href = data.redirect; return; }
          if (data.html && region) { region.outerHTML = data.html; }
        });
      }
      return response.text().then(function (html) {
        if (region && html.trim()) { region.outerHTML = html; }
      });
    }).catch(function () {
      if (submitBtn) { submitBtn.disabled = false; }
      window.alert('Could not save — please try again.');
    });
  });
})();
