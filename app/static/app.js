/* app.js - the "Mark as handled" button.
   Phase 2: only changes how the page looks (nothing is saved yet).
   Phase 4: this will also tell the server, so the choice is remembered. */
document.querySelectorAll("[data-handled]").forEach(function (btn) {
  btn.addEventListener("click", function () {
    var code = btn.dataset.handled;
    var on = btn.getAttribute("aria-pressed") !== "true";
    document.querySelectorAll('[data-handled="' + code + '"]').forEach(function (b) {
      b.setAttribute("aria-pressed", on ? "true" : "false");
      b.textContent = on ? "Handled (undo)" : "Mark as handled";
    });
    document.querySelectorAll('[data-row="' + code + '"]').forEach(function (row) {
      row.classList.toggle("is-handled", on);
    });
  });
});
