(function () {
  "use strict";

  var MOBILE_BREAKPOINT = "(max-width: 1050px)";
  var BILINGUAL_MODES = ["both", "target", "source"];

  function readStorage(key) {
    if (!key) {
      return null;
    }
    try {
      return window.localStorage.getItem(key);
    } catch (_error) {
      return null;
    }
  }

  function writeStorage(key, value) {
    if (!key) {
      return;
    }
    try {
      window.localStorage.setItem(key, value);
    } catch (_error) {
      // Remain functional when storage is unavailable.
    }
  }

  function initToc() {
    var body = document.body;
    var toggle = document.getElementById("toc-toggle");
    var toc = document.getElementById("page-toc");

    if (!body || !toggle || !toc) {
      return;
    }

    var media = window.matchMedia(MOBILE_BREAKPOINT);
    var docId = document.documentElement.dataset ? document.documentElement.dataset.docId : "";
    var storageKey = docId ? "academic-paper-toc-hidden:" + docId : null;
    var stored = readStorage(storageKey);
    var desktopHidden = stored === "true";
    var hidden = media.matches ? true : desktopHidden;

    var toggleText = toggle.querySelector(".toc-toggle-text");
    var rawLabelShow = toggle.getAttribute("data-label-show");
    var rawLabelHide = toggle.getAttribute("data-label-hide");
    var hasCustomLabels = Boolean(rawLabelShow || rawLabelHide);
    var labelShow =
      rawLabelShow ||
      (toggleText ? toggleText.textContent : "") ||
      "Show table of contents";
    var labelHide =
      rawLabelHide ||
      (toggleText ? toggleText.textContent : "") ||
      "Hide table of contents";

    function render() {
      var activeLabel = hidden ? labelShow : labelHide;
      body.classList.toggle("toc-hidden", hidden);
      toggle.setAttribute("aria-expanded", String(!hidden));
      toggle.setAttribute("aria-label", activeLabel);
      toggle.setAttribute("title", activeLabel);
      if (toggleText && hasCustomLabels) {
        toggleText.textContent = activeLabel;
      }
    }

    toggle.addEventListener("click", function () {
      hidden = !hidden;
      if (!media.matches) {
        desktopHidden = hidden;
        writeStorage(storageKey, String(desktopHidden));
      }
      render();
    });

    toc.querySelectorAll('a[href^="#"]').forEach(function (link) {
      link.addEventListener("click", function () {
        if (media.matches) {
          hidden = true;
          render();
        }
      });
    });

    function handleMediaChange(event) {
      hidden = event.matches ? true : desktopHidden;
      render();
    }

    if (typeof media.addEventListener === "function") {
      media.addEventListener("change", handleMediaChange);
    } else if (typeof media.addListener === "function") {
      media.addListener(handleMediaChange);
    }

    render();
  }

  function initBilingualToggle() {
    var button = document.getElementById("bilingual-toggle");
    if (!button) {
      return;
    }

    var root = document.documentElement;
    var labels = {
      both: button.getAttribute("data-label-both") || "Bilingual",
      target: button.getAttribute("data-label-target") || "Translation",
      source: button.getAttribute("data-label-source") || "Original"
    };

    var current = root.dataset ? root.dataset.bilingualMode : "";
    if (BILINGUAL_MODES.indexOf(current) === -1) {
      current = "both";
    }

    function renderMode() {
      var label = labels[current] || labels.both;
      root.dataset.bilingualMode = current;
      button.textContent = label;
      button.setAttribute("aria-label", label);
      button.setAttribute("title", label);
      button.setAttribute("data-current-mode", current);
    }

    button.addEventListener("click", function () {
      var nextIndex = (BILINGUAL_MODES.indexOf(current) + 1) % BILINGUAL_MODES.length;
      current = BILINGUAL_MODES[nextIndex];
      renderMode();
    });

    renderMode();
  }

  function wrapBareTables() {
    var paperBody = document.querySelector(".paper-body");
    if (!paperBody) {
      return;
    }

    var tables = paperBody.querySelectorAll("table");
    for (var i = 0; i < tables.length; i += 1) {
      var table = tables[i];
      if (!table.closest(".table-wrap") && table.parentNode) {
        var wrap = document.createElement("div");
        wrap.className = "table-wrap";
        table.parentNode.insertBefore(wrap, table);
        wrap.appendChild(table);
      }
    }
  }

  function renderOfflineMath() {
    if (typeof window.renderMathInElement !== "function") {
      return;
    }

    var target = document.querySelector(".paper-article") || document.body;
    if (!target) {
      return;
    }

    window.renderMathInElement(target, {
      delimiters: [
        { left: "$$", right: "$$", display: true },
        { left: "\\[", right: "\\]", display: true },
        { left: "\\(", right: "\\)", display: false }
      ],
      throwOnError: false,
      strict: "ignore"
    });
  }

  function initPrintDetails() {
    window.addEventListener("beforeprint", function () {
      document.querySelectorAll("details:not([open])").forEach(function (el) {
        el.setAttribute("open", "");
        el.setAttribute("data-print-opened", "true");
      });
    });

    window.addEventListener("afterprint", function () {
      document.querySelectorAll('details[data-print-opened="true"]').forEach(function (el) {
        el.removeAttribute("open");
        el.removeAttribute("data-print-opened");
      });
    });
  }

  function init() {
    initToc();
    initBilingualToggle();
    wrapBareTables();
    renderOfflineMath();
    initPrintDetails();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
