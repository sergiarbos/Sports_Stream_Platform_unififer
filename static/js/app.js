(function () {
  "use strict";

  const BASE_TITLE = document.title;
  const BASE_OG_TITLE =
    (document.getElementById("og-title") || {}).content || BASE_TITLE;
  const BASE_OG_DESCRIPTION =
    (document.getElementById("og-description") || {}).content || "";

  function syncTopbarHeight() {
    const topbar = document.querySelector(".topbar");
    if (!topbar) return;
    document.documentElement.style.setProperty(
      "--topbar-h",
      topbar.offsetHeight + "px",
    );
  }

  syncTopbarHeight();
  window.addEventListener("load", syncTopbarHeight);
  window.addEventListener("resize", syncTopbarHeight);

  function currentParams() {
    return new URLSearchParams(window.location.search);
  }

  function eventIdFromUrl() {
    const fromQuery = currentParams().get("event");
    if (fromQuery) return fromQuery;
    if (window.location.hash.indexOf("#event-") === 0) {
      return window.location.hash.slice(1);
    }
    return "";
  }

  const input = document.getElementById("event-search");
  const rowEls = Array.from(
    document.querySelectorAll(".schedule-row[data-search]"),
  );
  const featured = document.querySelectorAll(".featured-card");

  let fuse = null;
  if (typeof Fuse !== "undefined" && rowEls.length) {
    const fuseData = rowEls.map((el, i) => ({
      i,
      text: el.dataset.search || "",
    }));
    fuse = new Fuse(fuseData, {
      keys: ["text"],
      threshold: 0.35,
      minMatchCharLength: 2,
    });
  }

  function normalize(text) {
    return text
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "");
  }

  function syncSubheaders() {
    document.querySelectorAll(".competition-subheader").forEach((header) => {
      let node = header.nextElementSibling;
      let hasVisibleRow = false;
      while (node && !node.classList.contains("competition-subheader")) {
        if (
          node.classList.contains("schedule-row") &&
          node.style.display !== "none"
        ) {
          hasVisibleRow = true;
          break;
        }
        node = node.nextElementSibling;
      }
      header.style.display = hasVisibleRow ? "" : "none";
    });
  }

  if (input) {
    input.addEventListener("input", function () {
      const query = input.value.trim();

      if (!query) {
        rowEls.forEach((row) => (row.style.display = ""));
        featured.forEach((card) => (card.style.display = ""));
        document
          .querySelectorAll(".competition-subheader")
          .forEach((header) => (header.style.display = ""));
        return;
      }

      featured.forEach((card) => (card.style.display = "none"));

      let matchSet;
      if (fuse) {
        const results = fuse.search(query);
        matchSet = new Set(results.map((r) => r.item.i));
      } else {
        const norm = normalize(query);
        matchSet = new Set(
          rowEls
            .map((el, i) =>
              normalize(el.dataset.search).includes(norm) ? i : -1,
            )
            .filter((i) => i >= 0),
        );
      }

      rowEls.forEach((row, i) => {
        row.style.display = matchSet.has(i) ? "" : "none";
      });
      syncSubheaders();
    });
  }

  /* ──────────────────────────────────────────────────────────────────────────
   * 1b. LANGUAGE SELECTOR DROPDOWN
   * ────────────────────────────────────────────────────────────────────────── */
  const langBtn = document.getElementById("lang-btn");
  const langDropdown = document.getElementById("lang-dropdown");

  if (langBtn && langDropdown) {
    langBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = !langDropdown.hidden;
      langDropdown.hidden = open;
      langBtn.setAttribute("aria-expanded", String(!open));
    });

    document.addEventListener("click", (e) => {
      if (
        !langDropdown.hidden &&
        !langDropdown.contains(e.target) &&
        e.target !== langBtn
      ) {
        langDropdown.hidden = true;
        langBtn.setAttribute("aria-expanded", "false");
      }
    });
  }

  /* ──────────────────────────────────────────────────────────────────────────
   * 2. LINKS PANEL + MOBILE BOTTOM SHEET + URL QUERY SYNC
   * ────────────────────────────────────────────────────────────────────────── */
  const linksCol = document.querySelector(".links-col");
  const linksBackdrop = document.querySelector(".links-backdrop");
  const allLinkCards = Array.from(document.querySelectorAll(".link-card"));
  const allRows = Array.from(
    document.querySelectorAll(".schedule-row[data-event-id]"),
  );

  function isMobileView() {
    return window.matchMedia("(max-width: 1023px)").matches;
  }

  function setEventInUrl(id, push) {
    const url = new URL(window.location.href);
    if (id) {
      url.searchParams.set("event", id);
    } else {
      url.searchParams.delete("event");
    }
    url.hash = "";
    const method = push ? "pushState" : "replaceState";
    window.history[method]({ event: id || null }, "", url.toString());
  }

  function setMeta(id, value) {
    const el = document.getElementById(id);
    if (el) el.setAttribute("content", value);
  }

  function updateDocumentMeta(id) {
    if (!id) {
      document.title = BASE_TITLE;
      setMeta("og-title", BASE_OG_TITLE);
      setMeta("og-description", BASE_OG_DESCRIPTION);
      return;
    }
    const row = allRows.find((item) => item.dataset.eventId === id);
    const card = allLinkCards.find((item) => item.id === id);
    const cardTitle = card
      ? (card.querySelector(".link-card-title") || {}).textContent
      : "";
    const title =
      (row && row.dataset.eventTitle) ||
      (cardTitle ? cardTitle.trim() : "") ||
      id;
    const competition =
      (card && (card.querySelector(".link-card-comp") || {}).textContent) || "";
    document.title = title + " — " + BASE_TITLE;
    setMeta("og-title", title);
    setMeta(
      "og-description",
      "Dónde ver " +
        title +
        (competition ? " (" + competition.trim() + ")" : "") +
        " en directo o a la carta.",
    );
  }

  function openSheet() {
    if (!linksCol) return;
    linksCol.classList.add("is-open");
    linksCol.setAttribute("aria-hidden", "false");
    if (linksBackdrop) linksBackdrop.classList.add("is-visible");
    document.body.classList.add("links-open");
  }

  function closeSheet() {
    if (!linksCol) return;
    linksCol.classList.remove("is-open");
    if (isMobileView()) linksCol.setAttribute("aria-hidden", "true");
    if (linksBackdrop) linksBackdrop.classList.remove("is-visible");
    document.body.classList.remove("links-open");
  }

  function selectEvent(id, scrollIntoView) {
    allLinkCards.forEach((card) =>
      card.classList.toggle("is-active", card.id === id),
    );
    allRows.forEach((row) =>
      row.classList.toggle("is-selected", row.dataset.eventId === id),
    );
    updateDocumentMeta(id);

    if (id) {
      if (isMobileView()) {
        openSheet();
      } else if (scrollIntoView) {
        const card = document.getElementById(id);
        if (card) {
          card.scrollIntoView({ behavior: "smooth", block: "nearest" });
        } else if (linksCol) {
          linksCol.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      }
    } else {
      closeSheet();
    }
  }

  function closeSelection() {
    setEventInUrl(null, true);
    selectEvent(null, false);
  }

  document.querySelectorAll('a[href^="#event-"]').forEach((btn) => {
    btn.addEventListener("click", function (e) {
      e.preventDefault();
      const id = this.getAttribute("href").slice(1);
      setEventInUrl(id, true);
      selectEvent(id, true);
    });
  });

  allRows.forEach((row) => {
    row.addEventListener("click", function (e) {
      if (e.target.closest("button, a")) return;
      const id = row.dataset.eventId;
      setEventInUrl(id, true);
      selectEvent(id, true);
    });
  });

  document.querySelectorAll(".link-card-close").forEach((btn) => {
    btn.addEventListener("click", function (e) {
      e.preventDefault();
      closeSelection();
    });
  });

  document.querySelectorAll("[data-close-links]").forEach((btn) => {
    btn.addEventListener("click", closeSelection);
  });

  window.addEventListener("popstate", () =>
    selectEvent(eventIdFromUrl(), false),
  );

  window.addEventListener("resize", function () {
    if (!isMobileView()) {
      closeSheet();
      if (linksCol) linksCol.setAttribute("aria-hidden", "false");
    }
  });

  const initialEventId = eventIdFromUrl();
  if (initialEventId) {
    if (!currentParams().get("event")) setEventInUrl(initialEventId, false);
    selectEvent(initialEventId, false);
  } else if (linksCol && isMobileView()) {
    linksCol.setAttribute("aria-hidden", "true");
  }

  /* ──────────────────────────────────────────────────────────────────────────
   * 2b. DATE CAROUSEL → query param ?date=YYYY-MM-DD
   * ────────────────────────────────────────────────────────────────────────── */
  const dateNav = document.querySelector(".date-nav");
  if (dateNav) {
    const pills = Array.from(dateNav.querySelectorAll(".date-pill"));

    function activeIndex() {
      return pills.findIndex((pill) => pill.classList.contains("is-active"));
    }

    function goToDate(iso) {
      if (!iso) return;
      const url = new URL(window.location.href);
      url.searchParams.set("date", iso);
      url.searchParams.delete("event");
      url.hash = "";
      window.location.assign(url.toString());
    }

    pills.forEach((pill) =>
      pill.addEventListener("click", () => goToDate(pill.dataset.dateIso)),
    );

    dateNav.querySelectorAll(".date-nav-arrow").forEach((btn) => {
      btn.addEventListener("click", () => {
        const step = parseInt(btn.dataset.dateStep, 10) || 0;
        const idx = activeIndex();
        if (idx < 0) return;
        const target = pills[idx + step];
        if (target) goToDate(target.dataset.dateIso);
      });
    });

    const active = pills[activeIndex()];
    if (active && active.parentElement) {
      const container = active.parentElement;
      container.scrollLeft =
        active.offsetLeft - container.clientWidth / 2 + active.clientWidth / 2;
    }
  }

  /* ──────────────────────────────────────────────────────────────────────────
   * 3. LIVE BELL DROPDOWN + AJAX POLLING
   * ────────────────────────────────────────────────────────────────────────── */
  const bellBtn = document.getElementById("live-bell-btn");
  const bellDropdown = document.getElementById("bell-dropdown");
  const bellList = document.getElementById("bell-dropdown-list");
  const bellEmpty = document.getElementById("bell-dropdown-empty");
  const bellCount = document.getElementById("live-bell-count");
  const bellCta = document.getElementById("bell-dropdown-cta");

  function closeLiveDropdown() {
    if (!bellDropdown) return;
    bellDropdown.hidden = true;
    if (bellBtn) bellBtn.setAttribute("aria-expanded", "false");
  }

  if (bellBtn && bellDropdown) {
    function updateBadge(count) {
      if (count > 0) {
        bellCount.textContent = count;
        bellCount.style.display = "flex";
        bellBtn.classList.add("live-bell--active");
        bellBtn.setAttribute(
          "aria-label",
          count + " evento" + (count !== 1 ? "s" : "") + " en directo",
        );
      } else {
        bellCount.style.display = "none";
        bellBtn.classList.remove("live-bell--active");
        bellBtn.setAttribute("aria-label", "No hay eventos en directo");
      }
    }

    function escHtml(str) {
      return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }

    function renderDropdownItems(events) {
      bellList.innerHTML = "";
      if (events && events.length > 0) {
        bellEmpty.hidden = true;
        events.forEach((ev) => {
          const li = document.createElement("li");
          const href = "?view_mode=links&event=event-" + ev.id;
          li.innerHTML =
            '<a class="bell-dropdown-item" href="' +
            href +
            '">' +
            '<span class="bell-dropdown-item-icon" aria-hidden="true">' +
            (ev.sport_icon || "🔴") +
            "</span>" +
            '<span class="bell-dropdown-item-body">' +
            '<span class="bell-dropdown-item-comp">' +
            escHtml(ev.competition) +
            "</span>" +
            '<span class="bell-dropdown-item-title">' +
            escHtml(ev.title) +
            "</span>" +
            "</span>" +
            '<span class="bell-dropdown-item-live" aria-hidden="true">' +
            '<span class="live-dot" style="width:6px;height:6px;flex-shrink:0"></span>LIVE' +
            "</span>" +
            "</a>";
          bellList.appendChild(li);
        });
        if (bellCta) bellCta.style.display = "";
      } else {
        bellEmpty.hidden = false;
        if (bellCta) bellCta.style.display = "none";
      }
    }

    function openDropdown() {
      bellDropdown.hidden = false;
      bellBtn.setAttribute("aria-expanded", "true");
      renderDropdownItems(window._liveBellEvents || []);
    }

    bellBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      bellDropdown.hidden ? openDropdown() : closeLiveDropdown();
    });

    document.addEventListener("click", (e) => {
      if (
        !bellDropdown.hidden &&
        !bellDropdown.contains(e.target) &&
        e.target !== bellBtn
      ) {
        closeLiveDropdown();
      }
    });

    function fetchLiveStatus() {
      fetch("/api/live-status/")
        .then((res) => (res.ok ? res.json() : null))
        .then((data) => {
          if (!data) return;
          window._liveBellEvents = data.events || [];
          updateBadge(data.live_count || 0);
          if (!bellDropdown.hidden) renderDropdownItems(window._liveBellEvents);
        })
        .catch(() => {});
    }

    const initialCount = parseInt(bellCount.textContent, 10) || 0;
    window._liveBellEvents = window._liveBellEvents || [];
    updateBadge(initialCount);
    setInterval(fetchLiveStatus, 60000);
    fetchLiveStatus();
  }

  /* ──────────────────────────────────────────────────────────────────────────
   * 4. REMINDER BELLS (Service Worker integration)
   * ────────────────────────────────────────────────────────────────────────── */
  document.querySelectorAll(".bell-btn, .reminder-bell-btn").forEach((btn) => {
    btn.addEventListener("click", function (e) {
      e.stopPropagation();

      const row = btn.closest(".schedule-row");
      const id = btn.dataset.eventId || "";
      const title =
        btn.dataset.title || (row && row.dataset.eventTitle) || "Evento";
      const comp = (row && row.dataset.eventComp) || "";
      const startIso = (row && row.dataset.eventStart) || "";

      if (btn.classList.contains("is-set")) {
        btn.classList.remove("is-set");
        btn.title = "Recordatorio";
        btn.setAttribute("aria-label", "Programar recordatorio");
        btn.textContent = "🔔";
        if (typeof window.cancelReminder === "function")
          window.cancelReminder(id);
      } else {
        btn.classList.add("is-set");
        btn.title = "Recordatorio activo — pulsa para cancelar";
        btn.setAttribute("aria-label", "Cancelar recordatorio");
        btn.textContent = "🔕";

        if (typeof window.scheduleReminder === "function") {
          window.scheduleReminder({
            id,
            title,
            comp,
            startIso,
            url: "?view_mode=links&event=" + id,
          });
        }
      }
    });
  });

  /* ──────────────────────────────────────────────────────────────────────────
   * 5. KEYBOARD SHORTCUTS (A11y)
   * ────────────────────────────────────────────────────────────────────────── */
  document.addEventListener("keydown", function (e) {
    const tag = (document.activeElement || {}).tagName || "";
    const inInput = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";

    if (e.key === "/" && !inInput) {
      e.preventDefault();
      if (input) {
        input.focus();
        input.select();
      }
    }

    if (e.key === "Escape") {
      if (langDropdown && !langDropdown.hidden) {
        langDropdown.hidden = true;
        if (langBtn) langBtn.setAttribute("aria-expanded", "false");
      } else if (bellDropdown && !bellDropdown.hidden) {
        closeLiveDropdown();
        if (bellBtn) bellBtn.focus();
      } else if (linksCol && linksCol.classList.contains("is-open")) {
        closeSelection();
      } else if (document.querySelector(".link-card.is-active")) {
        closeSelection();
      } else if (inInput && input) {
        input.value = "";
        input.dispatchEvent(new Event("input"));
        input.blur();
      }
    }

    if ((e.key === "ArrowUp" || e.key === "ArrowDown") && !inInput) {
      const visibleRows = allRows.filter((r) => r.style.display !== "none");
      if (!visibleRows.length) return;

      const current = document.querySelector(".schedule-row.is-selected");
      let idx = visibleRows.indexOf(current);

      if (e.key === "ArrowDown") {
        idx = idx < visibleRows.length - 1 ? idx + 1 : 0;
      } else {
        idx = idx > 0 ? idx - 1 : visibleRows.length - 1;
      }

      const target = visibleRows[idx];
      if (target) {
        const id = target.dataset.eventId;
        setEventInUrl(id, true);
        selectEvent(id, true);
        e.preventDefault();
      }
    }

    if (e.key === "Enter" && !inInput) {
      const focusedRow = (document.activeElement || {}).closest
        ? document.activeElement.closest(".schedule-row")
        : null;
      const selected =
        focusedRow || document.querySelector(".schedule-row.is-selected");
      if (selected) {
        const btn = selected.querySelector('a[href^="#event-"]');
        if (btn) btn.click();
        e.preventDefault();
      }
    }
  });
})();
