/* SportConnect media editor.
 * Canvas-based image editing (rotate, flip, brightness, contrast) applied to
 * files selected in a file input before the form is submitted.
 *
 * Usage: add data-media-editor to a <form> or file <input>. For each selected
 * image an "Edit" affordance opens the editor; applying replaces the file in
 * the input via DataTransfer. Video files are not edited client-side — they
 * can be trimmed after upload from the media asset detail page
 * (media:mediaasset_trim → video_trim MediaProcessingJob). */
(function () {
  "use strict";

  var NS = "SportConnectMediaEditor";

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }

  function EditorModal() {
    this.overlay = el("div", "sc-media-editor-overlay");
    this.overlay.hidden = true;
    var box = el("div", "sc-media-editor");
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("aria-label", "Edit image");

    this.canvas = document.createElement("canvas");
    this.canvas.className = "sc-media-editor__canvas";
    var stage = el("div", "sc-media-editor__stage");
    stage.appendChild(this.canvas);

    var controls = el("div", "sc-media-editor__controls");
    var mkBtn = function (label, fn) {
      var b = el("button", "sc-btn sc-btn--secondary sc-btn--sm", label);
      b.type = "button";
      b.addEventListener("click", fn);
      controls.appendChild(b);
      return b;
    };
    mkBtn("Rotate left", function () { this.rotate(-90); }.bind(this));
    mkBtn("Rotate right", function () { this.rotate(90); }.bind(this));
    mkBtn("Flip horizontal", function () { this.state.flipH = !this.state.flipH; this.draw(); }.bind(this));

    var slider = function (label, min, max, val, fn) {
      var wrap = el("label", "sc-media-editor__slider");
      wrap.appendChild(el("span", null, label));
      var input = document.createElement("input");
      input.type = "range"; input.min = min; input.max = max; input.value = val;
      input.addEventListener("input", function () { fn(parseInt(input.value, 10)); });
      wrap.appendChild(input);
      controls.appendChild(wrap);
    };
    this.state = { brightness: 0, contrast: 0, flipH: false, rotation: 0 };
    var self = this;
    slider("Brightness", -100, 100, 0, function (v) { self.state.brightness = v; self.draw(); });
    slider("Contrast", -100, 100, 0, function (v) { self.state.contrast = v; self.draw(); });

    var actions = el("div", "sc-media-editor__actions");
    var applyBtn = el("button", "sc-btn sc-btn--primary", "Apply");
    applyBtn.type = "button";
    var cancelBtn = el("button", "sc-btn sc-btn--secondary", "Cancel");
    cancelBtn.type = "button";
    actions.appendChild(applyBtn);
    actions.appendChild(cancelBtn);

    box.appendChild(stage);
    box.appendChild(controls);
    box.appendChild(actions);
    this.overlay.appendChild(box);
    document.body.appendChild(this.overlay);

    var self2 = this;
    cancelBtn.addEventListener("click", function () { self2.close(null); });
    this.overlay.addEventListener("click", function (e) {
      if (e.target === self2.overlay) self2.close(null);
    });
    applyBtn.addEventListener("click", function () {
      self2.canvas.toBlob(function (blob) {
        if (!blob) { self2.close(null); return; }
        var name = (self2.file && self2.file.name) || "edited.png";
        var out = new File([blob], name.replace(/\.[^.]+$/, "") + ".png", {
          type: "image/png",
          lastModified: Date.now(),
        });
        self2.close(out);
      }, "image/png");
    });
  }

  EditorModal.prototype.open = function (file, onDone) {
    this.file = file;
    this.onDone = onDone;
    this.state = { brightness: 0, contrast: 0, flipH: false, rotation: 0 };
    var img = new Image();
    var self = this;
    img.onload = function () {
      self.img = img;
      self.baseW = img.naturalWidth;
      self.baseH = img.naturalHeight;
      self.draw();
      self.overlay.hidden = false;
    };
    img.src = URL.createObjectURL(file);
  };

  EditorModal.prototype.close = function (result) {
    this.overlay.hidden = true;
    if (this.img) URL.revokeObjectURL(this.img.src);
    if (this.onDone) this.onDone(result);
    this.onDone = null;
  };

  EditorModal.prototype.rotate = function (deg) {
    this.state.rotation = (this.state.rotation + deg + 360) % 360;
    this.draw();
  };

  EditorModal.prototype.draw = function () {
    var img = this.img;
    if (!img) return;
    var rotated = this.state.rotation % 180 !== 0;
    var w = rotated ? this.baseH : this.baseW;
    var h = rotated ? this.baseW : this.baseH;
    var maxEdge = 640;
    var scale = Math.min(1, maxEdge / Math.max(w, h));
    this.canvas.width = Math.round(w * scale);
    this.canvas.height = Math.round(h * scale);
    var ctx = this.canvas.getContext("2d");
    ctx.filter =
      "brightness(" + (1 + this.state.brightness / 100) + ") " +
      "contrast(" + (1 + this.state.contrast / 100) + ")";
    ctx.translate(this.canvas.width / 2, this.canvas.height / 2);
    ctx.rotate((this.state.rotation * Math.PI) / 180);
    if (this.state.flipH) ctx.scale(-1, 1);
    ctx.drawImage(img, -this.baseW * scale / 2, -this.baseH * scale / 2,
      this.baseW * scale, this.baseH * scale);
  };

  var modal = null;
  function getModal() {
    if (!modal) modal = new EditorModal();
    return modal;
  }

  function isImage(file) {
    return (file.type || "").startsWith("image/") &&
      !/gif$/i.test(file.name);
  }

  function setInputFiles(input, files) {
    try {
      var dt = new DataTransfer();
      files.forEach(function (f) { dt.items.add(f); });
      input.files = dt.files;
    } catch (e) {
      // DataTransfer constructor unsupported — fall back to single-file path.
      if (files.length === 1) {
        try {
          var dt2 = new DataTransfer();
          dt2.items.add(files[0]);
          input.files = dt2.files;
        } catch (e2) {}
      }
    }
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function wireInput(input) {
    if (input.dataset.mediaEditorWired) return;
    input.dataset.mediaEditorWired = "1";
    input.addEventListener("change", function () {
      var files = Array.prototype.slice.call(input.files || []);
      var images = files.filter(isImage);
      if (!images.length) return;
      var queue = images.slice();
      var edited = [];

      function next() {
        var file = queue.shift();
        if (!file) {
          var merged = files.map(function (f) {
            for (var i = 0; i < edited.length; i++) {
              if (edited[i].original === f) return edited[i].file;
            }
            return f;
          });
          setInputFiles(input, merged);
          return;
        }
        getModal().open(file, function (result) {
          if (result) edited.push({ original: file, file: result });
          next();
        });
      }
      next();
    });
  }

  function init() {
    document.querySelectorAll(
      'input[type="file"][data-media-editor], form[data-media-editor] input[type="file"], form[data-autosave-url] input[type="file"]'
    ).forEach(wireInput);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
  window[NS] = { open: function (file, cb) { getModal().open(file, cb); } };
})();
