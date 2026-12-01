/**
 * Live Data Sync Manager
 *
 * Automatically synchronizes sports data from the backend API and updates
 * the page in real-time without requiring a full page reload.
 *
 * Features:
 * - Polling every N seconds to sync data
 * - Updates live event badges
 * - Refreshes event cards (schedule, results, links)
 * - Shows sync status and timestamp
 * - Handles errors gracefully
 *
 * Usage:
 *   - Include in base.html
 *   - Configure sync interval in settings (default: 30s)
 *   - Automatically runs on page load
 */

class LiveDataSyncManager {
  constructor(options = {}) {
    this.syncInterval = options.syncInterval || 30000; // 30 seconds
    this.syncEndpoint = options.syncEndpoint || "/api/v1/sync/";
    this.eventsEndpoint = options.eventsEndpoint || "/api/v1/events/";
    this.liveStatusEndpoint = options.liveStatusEndpoint || "/api/live-status/";
    this.isActive = false;
    this.lastSyncTime = null;
    this.syncInProgress = false;
    this.stats = {
      syncs: 0,
      errors: 0,
      eventsCreated: 0,
      eventsUpdated: 0,
    };

    // Initialize when DOM is ready
    this.init();
  }

  /**
   * Initialize the sync manager and start polling
   */
  init() {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", () => this.start());
    } else {
      this.start();
    }
  }

  /**
   * Start the automatic sync polling
   */
  start() {
    if (this.isActive) return;
    this.isActive = true;

    console.log(
      `🔄 LiveDataSyncManager: Starting (interval: ${this.syncInterval}ms)`,
    );

    // Run once immediately
    this.syncNow();

    // Then run periodically
    this.pollInterval = setInterval(() => this.syncNow(), this.syncInterval);
  }

  /**
   * Stop the automatic sync polling
   */
  stop() {
    if (!this.isActive) return;
    this.isActive = false;
    clearInterval(this.pollInterval);
    console.log("🛑 LiveDataSyncManager: Stopped");
  }

  /**
   * Execute a sync cycle right now
   */
  async syncNow() {
    if (this.syncInProgress) {
      console.debug("ℹ️  Sync already in progress, skipping...");
      return;
    }

    this.syncInProgress = true;
    this.updateSyncStatus("syncing");

    try {
      // 1. Trigger data sync on the backend
      const syncResponse = await fetch(this.syncEndpoint);
      if (!syncResponse.ok) {
        throw new Error(`Sync API returned ${syncResponse.status}`);
      }

      const syncData = await syncResponse.json();
      console.log("✓ Backend sync complete:", syncData);

      // 2. Fetch fresh events data
      const eventsResponse = await fetch(this.eventsEndpoint);
      if (!eventsResponse.ok) {
        throw new Error(`Events API returned ${eventsResponse.status}`);
      }

      const eventsData = await eventsResponse.json();
      console.log("✓ Events data refreshed:", eventsData);

      // 3. Update the DOM with new events
      this.updateDOM(eventsData);

      // 4. Update sync status display
      this.lastSyncTime = new Date();
      this.updateSyncStatus("success");
      this.stats.syncs++;

      if (syncData.stats) {
        this.stats.eventsCreated += syncData.stats.events_created || 0;
        this.stats.eventsUpdated += syncData.stats.events_updated || 0;
      }

      console.log("✓ Sync cycle complete", this.stats);
    } catch (error) {
      console.error("❌ Sync error:", error);
      this.stats.errors++;
      this.updateSyncStatus("error", error.message);
    } finally {
      this.syncInProgress = false;
    }
  }

  /**
   * Update the page DOM with fresh event data
   *
   * This intelligently updates sections without full page reload:
   * - Live events section
   * - Upcoming events section
   * - Past/On-demand events section
   * - Links panel
   * - Featured strip
   */
  updateDOM(eventsData) {
    const { live = [], upcoming = [], on_demand = [] } = eventsData;

    // Update live section
    this.updateSection("live-section", live, "live");

    // Update upcoming section
    const upcomingSection = document.querySelector('[data-section="upcoming"]');
    if (upcomingSection) {
      this.updateEventsInSection(upcomingSection, upcoming);
    }

    // Update on-demand section
    const onDemandSection = document.querySelector(
      '[data-section="on-demand"]',
    );
    if (onDemandSection) {
      this.updateEventsInSection(onDemandSection, on_demand);
    }

    // Update links panel
    const linksPanel = document.querySelector(".links-col-body");
    if (linksPanel) {
      this.updateLinksPanel(linksPanel, [...live, ...upcoming, ...on_demand]);
    }

    // Update live badge/counter
    this.updateLiveCounter(live.length);
  }

  /**
   * Update a section with new events
   */
  updateSection(sectionId, events, cardType) {
    const section = document.getElementById(sectionId);
    if (!section) return;

    // Count current events
    const currentCount = section.querySelectorAll("[data-event-id]").length;
    const newCount = events.length;

    if (newCount === 0) {
      // No events — show empty message
      const emptyMsg = section.querySelector(".empty-note, .live-empty-strip");
      if (!emptyMsg && currentCount > 0) {
        section.innerHTML =
          '<div class="empty-note">No events available.</div>';
      }
    } else {
      // Update or rebuild event rows
      if (currentCount !== newCount || currentCount === 0) {
        // Significant change — rebuild entire section
        this.rebuildEventSection(section, events, cardType);
      } else {
        // Minor update — refresh individual rows
        this.updateEventRows(section, events);
      }
    }
  }

  /**
   * Rebuild an entire event section with new events
   */
  rebuildEventSection(section, events, cardType) {
    console.log(`📝 Rebuilding section with ${events.length} event(s)`);

    // Clear section but keep header
    const header = section.querySelector(".section-header, .live-header");
    section.innerHTML = header ? header.outerHTML : "";

    // Add event rows
    events.forEach((event) => {
      const row = this.createEventRow(event, cardType);
      section.appendChild(row);
    });
  }

  /**
   * Create an HTML element for a single event row
   */
  createEventRow(event, cardType) {
    const row = document.createElement("div");
    row.className = `schedule-row schedule-row--${cardType}`;
    row.setAttribute("data-event-id", event.id);

    const startTime = new Date(event.start_datetime);
    const timeStr = startTime.toLocaleTimeString("es-ES", {
      hour: "2-digit",
      minute: "2-digit",
    });

    const broadcasts = event.broadcasts
      .map(
        (b) =>
          `<span class="platform-badge" style="background: ${b.color || "#3B82F6"}">${b.platform}</span>`,
      )
      .join(" ");

    row.innerHTML = `
      <div class="schedule-cell schedule-time">${timeStr}</div>
      <div class="schedule-cell schedule-event">
        <div class="event-title">${event.title}</div>
        <div class="event-meta">${event.competition}</div>
      </div>
      <div class="schedule-cell schedule-platforms">
        ${broadcasts}
      </div>
      <div class="schedule-cell schedule-action">
        <a href="#links-panel-${event.id}" class="btn-get-links">Get links</a>
      </div>
    `;

    return row;
  }

  /**
   * Update individual event rows in a section
   */
  updateEventRows(section, events) {
    events.forEach((event) => {
      const existingRow = section.querySelector(
        `[data-event-id="${event.id}"]`,
      );
      if (existingRow) {
        // Update score, status, etc.
        const scoreCell = existingRow.querySelector(".schedule-score");
        if (
          scoreCell &&
          event.score_home !== null &&
          event.score_away !== null
        ) {
          scoreCell.textContent = `${event.score_home} - ${event.score_away}`;
        }
      }
    });
  }

  /**
   * Update events within a generic section container
   */
  updateEventsInSection(section, events) {
    const rows = section.querySelectorAll("[data-event-id]");
    if (rows.length !== events.length) {
      this.rebuildEventSection(section, events, "scheduled");
    }
  }

  /**
   * Update the links panel with fresh event links
   */
  updateLinksPanel(linksPanel, events) {
    console.log(`📍 Updating links panel with ${events.length} event(s)`);

    if (events.length === 0) {
      linksPanel.innerHTML =
        '<div class="empty-note">No events available for this filter.</div>';
      return;
    }

    // Clear and rebuild links
    linksPanel.innerHTML = "";

    events.forEach((event) => {
      const linkCard = document.createElement("div");
      linkCard.className = "link-card";
      linkCard.id = `links-panel-${event.id}`;
      linkCard.setAttribute("data-event-id", event.id);

      const broadcasts = event.broadcasts
        .map(
          (b) => `
        <div class="link-item">
          <a href="${b.event_url || b.vod_url || "#"}" target="_blank" class="link-platform" style="background: ${b.color || "#3B82F6"}">
            ${b.platform} ${b.is_latam ? "🌎" : ""}
          </a>
          <span class="link-type">${b.event_url ? "Live" : "VOD"}</span>
        </div>
      `,
        )
        .join("");

      linkCard.innerHTML = `
        <div class="link-header">
          <h4>${event.title}</h4>
          <span class="link-competition">${event.competition}</span>
        </div>
        <div class="link-body">
          ${broadcasts}
        </div>
      `;

      linksPanel.appendChild(linkCard);
    });
  }

  /**
   * Update the live event counter badge
   */
  updateLiveCounter(count) {
    // Update badge in bell icon or header
    const badges = document.querySelectorAll("[data-live-count]");
    badges.forEach((badge) => {
      const oldCount = parseInt(badge.textContent) || 0;
      if (oldCount !== count) {
        badge.textContent = count;
        badge.classList.add("pulse");
        setTimeout(() => badge.classList.remove("pulse"), 1000);
      }
    });

    // Show/hide live empty message
    const liveEmpty = document.querySelector(".live-empty-strip");
    if (count === 0 && !liveEmpty) {
      const liveSection = document.getElementById("live-section");
      if (liveSection) {
        const emptyMsg = document.createElement("div");
        emptyMsg.className = "live-empty-strip";
        emptyMsg.innerHTML =
          '<span class="live-dot-static"></span> Nothing live right now — check upcoming events.';
        liveSection.appendChild(emptyMsg);
      }
    } else if (count > 0 && liveEmpty) {
      liveEmpty.remove();
    }
  }

  /**
   * Update the sync status indicator in the UI
   */
  updateSyncStatus(status, errorMsg = null) {
    // Create/update status element if it doesn't exist
    let statusEl = document.getElementById("sync-status");
    if (!statusEl) {
      statusEl = document.createElement("div");
      statusEl.id = "sync-status";
      statusEl.className = "sync-status";
      document.body.appendChild(statusEl);
    }

    const now = new Date().toLocaleTimeString("es-ES");

    statusEl.className = `sync-status sync-status--${status}`;
    statusEl.innerHTML = `
      <span class="sync-icon">
        ${status === "syncing" ? "⏳" : status === "success" ? "✓" : "❌"}
      </span>
      <span class="sync-text">
        Last sync: ${this.lastSyncTime ? this.lastSyncTime.toLocaleTimeString("es-ES") : "never"}
        ${status === "syncing" ? " (syncing...)" : ""}
        ${errorMsg ? ` — ${errorMsg}` : ""}
      </span>
    `;

    // Auto-hide status after 5 seconds
    if (status === "success") {
      setTimeout(() => {
        if (statusEl.classList.contains("sync-status--success")) {
          statusEl.style.opacity = "0.5";
        }
      }, 5000);
    }
  }

  /**
   * Get sync statistics
   */
  getStats() {
    return { ...this.stats, lastSync: this.lastSyncTime };
  }

  /**
   * Reset statistics
   */
  resetStats() {
    this.stats = {
      syncs: 0,
      errors: 0,
      eventsCreated: 0,
      eventsUpdated: 0,
    };
  }
}

// Auto-initialize on page load (only in production)
// In development with SQLite, disable this to avoid database locking
const IS_PRODUCTION =
  window.location.hostname !== "localhost" &&
  window.location.hostname !== "127.0.0.1";

const syncManager = new LiveDataSyncManager({
  syncInterval: 30000, // Sync every 30 seconds
  syncEndpoint: "/api/v1/sync/",
  eventsEndpoint: "/api/v1/events/",
});

// Only start automatic polling in production
if (IS_PRODUCTION) {
  syncManager.start();
} else {
  console.log(
    "🛑 Automatic sync disabled in development (SQLite database locking prevention)",
  );
  console.log("💡 To manually sync, run: syncManager.syncNow()");
  console.log("💡 Or use: python manage.py sync_live_data");
}

// Expose globally for debugging & manual control
window.syncManager = syncManager;
