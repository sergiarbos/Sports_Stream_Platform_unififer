"""
Update scores for finished events that are missing them.

This command re-fetches finished events from all adapters and updates
their scores in the database. Useful when adapters have been fixed to
return scores that were previously missing.

Usage:
    python manage.py update_scores              # Update all sports
    python manage.py update_scores --sport la-liga  # Update specific league
    python manage.py update_scores --sport nba      # Update specific sport
"""

import time

from django.core.management.base import BaseCommand

from schedule.models import Competition, Event
from schedule.services.football_data import FootballDataAdapter
from schedule.services.jolpica_f1 import JolpicaF1Adapter
from schedule.services.static_calendar import StaticCalendarAdapter
from schedule.services.thesportsdb import TheSportsDBAdapter

# Competition slug → (adapter_instance, fetch_kwargs)
ADAPTERS_BY_COMPETITION = {
    "f1": (JolpicaF1Adapter(), {"season": "2026"}),
    "motogp": (StaticCalendarAdapter(), {"competition_slug": "motogp"}),
    "champions-league": (FootballDataAdapter(), {"competition_slug": "champions-league"}),
    "europa-league": (TheSportsDBAdapter(), {"competition_slug": "europa-league"}),
    "la-liga": (FootballDataAdapter(), {"competition_slug": "la-liga"}),
    "premier-league": (FootballDataAdapter(), {"competition_slug": "premier-league"}),
    "serie-a": (FootballDataAdapter(), {"competition_slug": "serie-a"}),
    "bundesliga": (FootballDataAdapter(), {"competition_slug": "bundesliga"}),
    "ligue-1": (FootballDataAdapter(), {"competition_slug": "ligue-1"}),
    "nba": (TheSportsDBAdapter(), {"competition_slug": "nba"}),
    "wimbledon": (TheSportsDBAdapter(), {"competition_slug": "wimbledon"}),
}


class Command(BaseCommand):
    help = "Re-fetch and update scores for finished events missing score data."

    def add_arguments(self, parser):
        parser.add_argument(
            "--sport",
            default="all",
            help="Update specific competition (e.g., 'la-liga', 'nba') or 'all' for everything.",
        )

    def handle(self, *args, **options):
        sport_filter = options["sport"].lower()

        total_updated = 0
        total_checked = 0

        for comp_slug, (adapter, fetch_kwargs) in ADAPTERS_BY_COMPETITION.items():
            if sport_filter != "all" and sport_filter != comp_slug:
                continue

            try:
                competition = Competition.objects.get(slug=comp_slug)
            except Competition.DoesNotExist:
                self.stdout.write(
                    self.style.WARNING(f"  ⚠️  Competition '{comp_slug}' not found. Skipping.")
                )
                continue

            self.stdout.write(f"\n🔄 Updating scores for {competition.name}…")

            try:
                events_data = adapter.fetch_events(**fetch_kwargs)
            except Exception as exc:
                self.stderr.write(f"  ✗ Error fetching data: {exc}")
                continue

            if not events_data:
                self.stdout.write(self.style.WARNING("  ⚠️  Adapter returned no events."))
                continue

            updated_in_comp = 0

            for event_data in events_data:
                # Only update finished events
                if event_data.get("status") != "finished":
                    continue

                total_checked += 1

                # Find existing event
                try:
                    event = Event.objects.get(
                        competition=competition,
                        external_id=event_data["external_id"],
                    )
                except Event.DoesNotExist:
                    continue

                # Update scores if they exist in the new data
                score_home = event_data.get("score_home")
                score_away = event_data.get("score_away")
                result_text = event_data.get("result_text", "")

                updated = False

                if score_home is not None and event.score_home != score_home:
                    event.score_home = score_home
                    updated = True

                if score_away is not None and event.score_away != score_away:
                    event.score_away = score_away
                    updated = True

                if result_text and event.result_text != result_text:
                    event.result_text = result_text
                    updated = True

                if updated:
                    event.save(update_fields=["score_home", "score_away", "result_text"])
                    updated_in_comp += 1
                    total_updated += 1

            self.stdout.write(self.style.SUCCESS(f"  ✓ Updated {updated_in_comp} events."))

            # Respect rate limits
            if "football_data" in str(type(adapter).__name__).lower():
                time.sleep(6)
            elif "thesportsdb" in str(type(adapter).__name__).lower():
                time.sleep(2)

        self.stdout.write(
            "\n"
            + self.style.SUCCESS(
                f"✅ Update complete: Checked {total_checked} events, updated {total_updated} with scores."
            )
        )
