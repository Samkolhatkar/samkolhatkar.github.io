/* Sampada Kolhatkar — site script (no dependencies)
   1. Mobile menu + sidebar "Follow" dropdown
   2. Highlight the current page in the top nav
   3. Current year in the footer (any element with data-current-year) */
(function () {
  "use strict";

  // 1. Toggle buttons ------------------------------------------------------
  function setOpen(button, panel, open) {
    button.setAttribute("aria-expanded", String(open));
    panel.classList.toggle("is-open", open);
  }

  function setupToggle(button, panel) {
    if (!button || !panel) return;

    button.addEventListener("click", function (event) {
      event.stopPropagation();
      setOpen(button, panel, button.getAttribute("aria-expanded") !== "true");
    });

    // close when clicking elsewhere
    document.addEventListener("click", function (event) {
      if (button.getAttribute("aria-expanded") === "true" && !panel.contains(event.target)) {
        setOpen(button, panel, false);
      }
    });

    // close with Escape
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && button.getAttribute("aria-expanded") === "true") {
        setOpen(button, panel, false);
        button.focus();
      }
    });
  }

  setupToggle(document.querySelector(".nav-toggle"), document.getElementById("site-nav"));
  setupToggle(document.querySelector(".follow-toggle"), document.getElementById("author-urls"));

  // 2. Current page in the nav ---------------------------------------------
  function normalise(path) {
    path = path.replace(/index\.html$/, "");
    return path.charAt(path.length - 1) === "/" ? path : path + "/";
  }

  // exact match, or a page inside that section (e.g. /blog/<post>/ -> Blog)
  var here = normalise(window.location.pathname);
  document.querySelectorAll(".site-nav a").forEach(function (link) {
    var target = normalise(link.pathname);
    if (target === here || (target !== "/" && here.indexOf(target) === 0)) {
      link.classList.add("active");
      link.setAttribute("aria-current", "page");
    }
  });

  // 3. Footer year -----------------------------------------------------------
  var year = String(new Date().getFullYear());
  document.querySelectorAll("[data-current-year]").forEach(function (el) {
    el.textContent = year;
  });
})();
