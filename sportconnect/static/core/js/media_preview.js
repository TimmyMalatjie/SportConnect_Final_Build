// Global file-input preview enhancement.
// Delegated change handler: enhances every <input type="file"> on the page,
// including widget-rendered and dynamically injected inputs.
// Optional: data-max-mb on the input or a .sc-upload-preview[data-max-mb] host.
(function () {
  'use strict';

  var DEFAULT_MAX_MB = 50;

  function maxMbFor(input) {
    var host = input.closest('[data-max-mb]');
    var raw = (input.getAttribute('data-max-mb') ||
      (host && host.getAttribute('data-max-mb')) ||
      DEFAULT_MAX_MB);
    var parsed = parseFloat(raw);
    return isNaN(parsed) || parsed <= 0 ? DEFAULT_MAX_MB : parsed;
  }

  function formatSize(bytes) {
    if (bytes >= 1048576) return (bytes / 1048576).toFixed(1) + ' MB';
    if (bytes >= 1024) return Math.round(bytes / 1024) + ' KB';
    return bytes + ' B';
  }

  function revokeGridUrls(grid) {
    if (!grid) { return; }
    grid.querySelectorAll('.sc-upload-preview__img').forEach(function (img) {
      if (img.src.indexOf('blob:') === 0) { URL.revokeObjectURL(img.src); }
    });
  }

  function clearPreview(input) {
    revokeGridUrls(input._scPreviewGrid);
    if (input._scPreviewGrid) { input._scPreviewGrid.remove(); input._scPreviewGrid = null; }
    if (input._scPreviewMeta) { input._scPreviewMeta.remove(); input._scPreviewMeta = null; }
  }

  function renderPreview(input) {
    var files = Array.prototype.slice.call(input.files || []);
    clearPreview(input);

    if (!files.length) { return; }

    var grid = document.createElement('div');
    grid.className = 'sc-upload-preview__grid';
    input.insertAdjacentElement('afterend', grid);
    input._scPreviewGrid = grid;

    var maxBytes = maxMbFor(input) * 1048576;
    var rejected = 0;

    files.forEach(function (file) {
      var item = document.createElement('figure');
      item.className = 'sc-upload-preview__item';

      var caption = document.createElement('figcaption');
      caption.className = 'sc-upload-preview__name';
      caption.textContent = file.name;
      caption.title = file.name;

      var meta = document.createElement('span');
      meta.className = 'sc-upload-preview__size';
      meta.textContent = formatSize(file.size);
      caption.appendChild(document.createElement('br'));
      caption.appendChild(meta);

      if (file.size > maxBytes) {
        item.classList.add('sc-upload-preview__item--rejected');
        meta.textContent = formatSize(file.size) + ' — exceeds limit';
        rejected += 1;
      } else if (file.type && file.type.indexOf('image/') === 0) {
        var img = document.createElement('img');
        img.className = 'sc-upload-preview__img';
        img.alt = '';
        img.src = URL.createObjectURL(file);
        item.appendChild(img);
      } else {
        var icon = document.createElement('span');
        icon.className = 'sc-upload-preview__icon';
        icon.textContent = '📄';
        icon.setAttribute('aria-hidden', 'true');
        item.appendChild(icon);
        item.classList.add('sc-upload-preview__item--file');
      }

      item.appendChild(caption);
      grid.appendChild(item);
    });

    var note = document.createElement('p');
    note.className = 'sc-upload-preview__meta';
    note.textContent = files.length + (files.length === 1 ? ' file' : ' files') +
      (rejected ? ' — ' + rejected + ' over the size limit' : '');
    grid.insertAdjacentElement('afterend', note);
    input._scPreviewMeta = note;
  }

  document.addEventListener('change', function (event) {
    var input = event.target;
    if (input && input.tagName === 'INPUT' && input.type === 'file') {
      renderPreview(input);
    }
  });

  window.addEventListener('pagehide', function () {
    document.querySelectorAll('.sc-upload-preview__img').forEach(function (img) {
      if (img.src.indexOf('blob:') === 0) { URL.revokeObjectURL(img.src); }
    });
  });
})();
