/* Evaluation scorecard: for each evaluation-form <select class="js-eval-form">,
 * shows the matching criteria block, disables inputs of inactive blocks,
 * and previews the weighted overall score into the sibling overall_score input.
 */
(function () {
  "use strict";

  var forms = window.EVAL_FORMS || {};

  function blockFor(formEl, evalFormId) {
    return formEl.querySelector(
      ".js-criteria-block[data-eval-form='" + evalFormId + "']"
    );
  }

  function syncForm(formEl) {
    var select = formEl.querySelector("select.js-eval-form");
    if (!select) return;
    var selected = select.value;
    formEl.querySelectorAll(".js-criteria-block").forEach(function (block) {
      var active = block.dataset.evalForm === selected;
      block.hidden = !active;
      block.querySelectorAll("input[name^='score_']").forEach(function (input) {
        input.disabled = !active;
      });
    });
    previewScore(formEl, select);
  }

  function previewScore(formEl, select) {
    var scoreInput = formEl.querySelector("input[name='overall_score']");
    if (!scoreInput || scoreInput.value) return;
    var criteria = forms[select.value];
    if (!criteria || !criteria.length) {
      scoreInput.placeholder = "Auto-calculated from criteria if left blank";
      return;
    }
    var weighted = 0;
    var totalWeight = 0;
    var scored = 0;
    criteria.forEach(function (c) {
      var input = formEl.querySelector("input[name='score_" + c.pk + "']");
      var value = input && !input.disabled && input.value !== "" ? parseFloat(input.value) : null;
      if (value !== null && !isNaN(value)) {
        weighted += value * parseFloat(c.weight);
        totalWeight += parseFloat(c.weight);
        scored += 1;
      }
    });
    scoreInput.placeholder = scored && totalWeight
      ? "Weighted score: " + (weighted / totalWeight).toFixed(1)
      : "Auto-calculated from criteria if left blank";
  }

  document.querySelectorAll("form").forEach(function (formEl) {
    var select = formEl.querySelector("select.js-eval-form");
    if (!select) return;
    select.addEventListener("change", function () { syncForm(formEl); });
    formEl.querySelectorAll("input[name^='score_']").forEach(function (input) {
      input.addEventListener("input", function () { previewScore(formEl, select); });
    });
    syncForm(formEl);
  });
})();
