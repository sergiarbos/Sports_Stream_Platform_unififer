"""
Sync Manager: Orchestrates periodic synchronization of sports data from all adapters.

This module runs all configured adapters, normalizes their output, and updates
the database with fresh event data. It's designed to be called by:
  1. Management commands (python manage.py sync_live_data)
  2. API endpoints (/api/v1/sync/)
  3. Scheduled tasks (cron on Render, Celery, APScheduler, etc.)

No real-time API calls happen in views — all data is cached in the DB
and refreshed via this manager.
"""

import logging

from schedule.utils import normalize_team_name

logger = logging.getLogger(__name__)

SPORT_CATEGORY_ALIASES = {
    "football": "football",
    "soccer": "football",
    "futbol": "football",
    "basketball": "basketball",
    "baloncesto": "basketball",
    "nba": "basketball",
    "formula 1": "motorsport",
    "formula one": "motorsport",
    "f1": "motorsport",
    "motogp": "motorsport",
    "motor": "motorsport",
    "motorsport": "motorsport",
    "tennis": "tennis",
    "tenis": "tennis",
    "winter sports": "winter_sports",
    "winter": "winter_sports",
    "ski": "winter_sports",
}


class SyncManager:
    """Orchestrates data synchronization from all adapters."""

    def __init__(self):
        self.stats = {
            "adapters_run": 0,
            "adapters_failed": 0,
            "events_created": 0,
            "events_updated": 0,
            "events_failed": 0,
            "broadcasts_created": 0,
            "broadcasts_updated": 0,
        }

    def sync_all(self, force=False) -> dict:
        """
        Run all configured adapters and sync events to the database.

        Args:
            force: If True, run all adapters regardless of last sync time.
                  (Useful for manual imports on deploy.)

        Returns:
            Dict with sync statistics and results per adapter.
        """

        # Import all adapters
        adapters = self._get_all_adapters()

        logger.info(f"Starting sync run with {len(adapters)} adapter(s)")

        for adapter_name, adapter in adapters.items():
            try:
                logger.info(f"[{adapter_name}] Fetching events...")
                events_data = adapter.fetch_events()

                if not events_data:
                    logger.info(f"[{adapter_name}] No events returned")
                    self.stats["adapters_run"] += 1
                    continue

                logger.info(f"[{adapter_name}] Processing {len(events_data)} event(s)...")

                for event_dict in events_data:
                    try:
                        self._save_event(event_dict, adapter_name)
                        self.stats["events_created"] += 1
                    except Exception as e:
                        logger.error(f"[{adapter_name}] Error saving event: {e}")
                        self.stats["events_failed"] += 1
                        continue

                self.stats["adapters_run"] += 1
                logger.info(f"[{adapter_name}] ✓ Sync complete")

            except Exception as e:
                logger.error(f"[{adapter_name}] FAILED: {e}")
                self.stats["adapters_failed"] += 1
                continue

        logger.info(f"Sync run complete: {self.stats}")
        return self.stats

    def _get_all_adapters(self) -> dict[str, object]:
        """
        Return a dict of all configured adapters (name -> instance).
        Import from schedule/services/{adapter_name}.py
        """
        adapters = {}

        # Import available adapters
        try:
            from schedule.services.jolpica_f1 import JolpicaF1Adapter

            adapters["jolpica_f1"] = JolpicaF1Adapter()
        except Exception as e:
            logger.warning(f"Could not load JolpicaF1Adapter: {e}")

        try:
            from schedule.services.football_data import FootballDataAdapter

            adapters["football_data"] = FootballDataAdapter()
        except Exception as e:
            logger.warning(f"Could not load FootballDataAdapter: {e}")

        try:
            from schedule.services.thesportsdb import TheSportsDBAdapter

            adapters["thesportsdb"] = TheSportsDBAdapter()
        except Exception as e:
            logger.warning(f"Could not load TheSportsDBAdapter: {e}")

        # NEW ADAPTERS (from MCPs)
        try:
            from schedule.services.livescore_adapter import LivescoreAdapter

            adapters["livescore"] = LivescoreAdapter()
        except Exception as e:
            logger.warning(f"Could not load LivescoreAdapter: {e}")

        try:
            from schedule.services.sportsdata_mcp_adapter import SportsdataAdapter

            adapters["sportsdata_mcp"] = SportsdataAdapter()
        except Exception as e:
            logger.warning(f"Could not load SportsdataAdapter: {e}")

        # Add more adapters here as you create them
        # try:
        #     from schedule.services.example_adapter import ExampleAdapter
        #     adapters["example"] = ExampleAdapter()
        # except Exception as e:
        #     logger.warning(f"Could not load ExampleAdapter: {e}")

        return adapters

    def _save_event(self, event_dict: dict, adapter_name: str) -> None:
        """
        Convert adapter output to Event + Broadcast records in the database.

        Expects event_dict to have:
            - external_id: unique ID at source
            - title: event name (e.g., "Real Madrid vs Barcelona")
            - competition_name: competition slug or name
            - sport_name: sport slug or name
            - start_datetime: Python datetime (UTC)
            - status: "scheduled", "live", or "finished"
            - broadcasts: list of dicts with {platform, language, event_url, vod_url}
            - participant_home: (optional) home team/driver
            - participant_away: (optional) away team/driver
            - score_home, score_away: (optional) current/final score
            - result_text: (optional) result summary (e.g., "1st Verstappen, 2nd Norris")
        """
        from schedule.models import Broadcast, Competition, Event, Platform, Sport

        # Find or create Sport, preferring an existing canonical sport by category
        sport_name = str(event_dict.get("sport_name") or "").strip()
        category = SPORT_CATEGORY_ALIASES.get(normalize_team_name(sport_name), "")
        sport = None
        if category:
            sport = Sport.objects.filter(category=category).order_by("order", "name").first()
        if sport is None and sport_name:
            sport, _ = Sport.objects.get_or_create(
                name=sport_name,
                defaults={
                    "slug": sport_name.lower().replace(" ", "-"),
                    "category": category,
                },
            )
        if sport is None:
            sport, _ = Sport.objects.get_or_create(
                name="Unknown", defaults={"slug": "unknown", "category": ""}
            )

        # Find or create Competition
        competition_name = event_dict.get("competition_name", "Unknown")
        competition, _ = Competition.objects.get_or_create(
            sport=sport,
            name=competition_name,
            defaults={
                "slug": competition_name.lower().replace(" ", "-"),
                "source": adapter_name,
                "external_id": event_dict.get("external_id", ""),
            },
        )

        # Create or update Event
        event, is_new = Event.objects.update_or_create(
            external_id=event_dict.get("external_id", ""),
            competition=competition,
            defaults={
                "title": event_dict.get("title", "Unknown Event"),
                "participant_home": event_dict.get("participant_home", ""),
                "participant_away": event_dict.get("participant_away", ""),
                "start_datetime": event_dict["start_datetime"],
                "status": event_dict.get("status", "scheduled"),
                "score_home": event_dict.get("score_home"),
                "score_away": event_dict.get("score_away"),
                "result_text": event_dict.get("result_text", ""),
            },
        )

        if is_new:
            self.stats["events_created"] += 1
        else:
            self.stats["events_updated"] += 1

        # Create Broadcast records for each platform
        broadcasts = event_dict.get("broadcasts", [])
        for broadcast_dict in broadcasts:
            platform_name = broadcast_dict.get("platform", "Unknown")
            platform, _ = Platform.objects.get_or_create(
                name=platform_name, defaults={"slug": platform_name.lower().replace(" ", "-")}
            )

            broadcast, bc_is_new = Broadcast.objects.update_or_create(
                event=event,
                platform=platform,
                defaults={
                    "language": broadcast_dict.get("language", "es-ES"),
                    "event_url": broadcast_dict.get("event_url", ""),
                    "vod_url": broadcast_dict.get("vod_url", ""),
                },
            )

            if bc_is_new:
                self.stats["broadcasts_created"] += 1
            else:
                self.stats["broadcasts_updated"] += 1
