// Opens a demonstration image in an enlarged modal (native <dialog>).
document.addEventListener("DOMContentLoaded", function () {
  var dialog = document.getElementById("image-dialog");
  if (!dialog) return;

  var img = dialog.querySelector("img");
  var caption = dialog.querySelector(".dialog-caption");

  document.querySelectorAll(".view-button").forEach(function (button) {
    button.addEventListener("click", function () {
      img.src = button.dataset.full;
      img.alt = button.dataset.alt;
      caption.textContent = button.dataset.caption;
      dialog.showModal();
    });
  });

  dialog.querySelector(".dialog-close").addEventListener("click", function () {
    dialog.close();
  });

  // Clicking the dark backdrop also closes the modal.
  dialog.addEventListener("click", function (event) {
    if (event.target === dialog) dialog.close();
  });
});