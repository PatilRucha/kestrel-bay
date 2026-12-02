/* app.js - small page scripts: the "Mark as handled" button, the light/dark button,
   the header dot grid and the board's List/Chart switch. Loaded on every page by base.html. */

/* ---- "Mark as handled": tell the server, then update every copy of the button on the page ---- */
document.querySelectorAll("[data-handled]").forEach(function (btn) {
  btn.addEventListener("click", async function () {
    var code = btn.dataset.handled;
    var on = btn.getAttribute("aria-pressed") !== "true";
    var res = await fetch("/api/items/" + code + "/handled", { method: on ? "POST" : "DELETE" }).catch(function () { return null; });
    if (res && !res.ok) return;   // server said no: leave the page as it was
    document.querySelectorAll('[data-handled="' + code + '"]').forEach(function (b) {
      b.setAttribute("aria-pressed", on ? "true" : "false");
      b.textContent = on ? "Handled (undo)" : "Mark as handled";
    });
    document.querySelectorAll('[data-row="' + code + '"]').forEach(function (row) {
      row.classList.toggle("is-handled", on);
    });
  });
});

/* ---- theme: light/dark button ----
   The inline script in base.html applies the saved choice on load; this file only handles clicks. */
(function () {
  var root = document.documentElement;
  var modeBtn = document.querySelector("[data-mode-toggle]");

  function show() {
    var dark = root.dataset.mode === "dark";
    modeBtn.textContent = dark ? "Light mode" : "Dark mode";   // the button names what you switch TO
  }

  modeBtn.addEventListener("click", function () {
    root.dataset.mode = root.dataset.mode === "dark" ? "light" : "dark";
    try { localStorage.setItem("kb-mode", root.dataset.mode); } catch (e) {}   // private windows can block storage
    show();
  });
  show();
})();

/* ---- header dot grid: a faint grid that drifts slowly and swells softly near the mouse ----
   Opacity and colour come from CSS (.topbar canvas), so it follows the theme. Off for reduced motion. */
(function () {
  var canvas = document.querySelector(".topbar canvas");
  if (!canvas || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  var ctx = canvas.getContext("2d");
  var GAP = 18, REACH = 120, mouse = { x: -999, y: -999 }, shift = 0;

  function resize() {   // match the canvas pixels to its size on screen (sharp on retina screens)
    var dpr = window.devicePixelRatio || 1;
    canvas.width = canvas.clientWidth * dpr;
    canvas.height = canvas.clientHeight * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  var bar = canvas.parentElement;
  bar.addEventListener("mousemove", function (e) {
    var r = canvas.getBoundingClientRect();
    mouse.x = e.clientX - r.left;
    mouse.y = e.clientY - r.top;
  });
  bar.addEventListener("mouseleave", function () { mouse.x = mouse.y = -999; });
  window.addEventListener("resize", resize);

  function draw() {
    var w = canvas.clientWidth, h = canvas.clientHeight;
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = getComputedStyle(canvas).color;
    shift = (shift + 0.1) % GAP;   // slow drift to the right
    for (var x = shift - GAP; x < w + GAP; x += GAP) {
      for (var y = GAP / 2; y < h; y += GAP) {
        var near = Math.max(0, 1 - Math.hypot(x - mouse.x, y - mouse.y) / REACH);
        ctx.beginPath();
        ctx.arc(x, y, 1 + near * 1.6, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    requestAnimationFrame(draw);   // the browser pauses this when the tab is hidden
  }
  resize();
  draw();
})();

/* ---- board: List | Chart toggle. Saved in localStorage; the script in base.html applies it on load ---- */
(function () {
  var buttons = document.querySelectorAll("[data-view-btn]");
  function show() {
    buttons.forEach(function (b) {
      b.setAttribute("aria-pressed", b.dataset.viewBtn === document.documentElement.dataset.view ? "true" : "false");
    });
  }
  buttons.forEach(function (b) {
    b.addEventListener("click", function () {
      document.documentElement.dataset.view = b.dataset.viewBtn;
      try { localStorage.setItem("kb-view", b.dataset.viewBtn); } catch (e) {}
      show();
    });
  });
  show();
})();
