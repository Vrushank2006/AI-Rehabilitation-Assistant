document.addEventListener("DOMContentLoaded", function () {
  var count = document.getElementById("image-count");
  var slots = document.querySelectorAll(".upload-slot");
  var exercise = document.getElementById("exercise-select");
  var hint = document.getElementById("view-hint");
  var MAX_BYTES = 5 * 1024 * 1024;
  if (!count) return;

  function syncSlots() {
    var n = parseInt(count.value, 10);
    slots.forEach(function (slot, i) {
      var active = i < n;
      slot.hidden = !active;
      slot.querySelectorAll("input, select").forEach(function (el) { el.disabled = !active; });
    });
  }

  function syncHint() {
    var opt = exercise.options[exercise.selectedIndex];
    hint.textContent = opt && opt.dataset.hint
      ? "Most useful views for this exercise: " + opt.dataset.hint + "." : "";
  }

  slots.forEach(function (slot) {
    var input = slot.querySelector('input[type="file"]');
    var preview = slot.querySelector(".upload-preview");
    var remove = slot.querySelector(".upload-remove");
    var error = slot.querySelector(".upload-error");

    // Resets only the preview. It must NOT touch the file input.
    function clearPreview() {
      if (preview.dataset.url) URL.revokeObjectURL(preview.dataset.url);
      preview.dataset.url = "";
      preview.removeAttribute("src");
      preview.hidden = true;
      remove.hidden = true;
    }

    input.addEventListener("change", function () {
      clearPreview();
      error.textContent = "";
      var file = input.files[0];
      if (!file) return;
      if (!/\.(jpe?g|png)$/i.test(file.name)) {
        input.value = "";
        error.textContent = "Please choose a JPG or PNG image.";
        return;
      }
      if (file.size > MAX_BYTES) {
        input.value = "";
        error.textContent = "This image is larger than 5 MB.";
        return;
      }
      var url = URL.createObjectURL(file);
      preview.dataset.url = url;
      preview.src = url;
      preview.hidden = false;
      remove.hidden = false;
    });

    // "Remove image" is the only place that empties the input on purpose.
    remove.addEventListener("click", function () {
      input.value = "";
      clearPreview();
      error.textContent = "";
    });
  });

  count.addEventListener("change", syncSlots);
  exercise.addEventListener("change", syncHint);
  syncSlots();
  syncHint();
});