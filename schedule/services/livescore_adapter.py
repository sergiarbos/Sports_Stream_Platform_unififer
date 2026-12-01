"""
LiveScore Adapter

Fetches football data from LiveScore MCP (1,000+ leagues worldwide).
No API key required. Rate limit: 10 req/min.

Installation:
  claude mcp add --transport http livescore https://livescoremcp.com/mcp

Usage:
  python manage.py import_livescore_fixtures

Data sources:
  - Champions League, Europa League
  - Premier League, La Liga, Serie A, Bundesliga, Ligue 1
  - 1,000+ other leagues worldwide
  - Live scores, standings, broadcasters
"""

import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


class LivescoreAdapter:
    """
    Adapter for LiveScore data source.

    Features:
    - 1,000+ leagues worldwide
    - Live scores and fixtures
    - Team standings and stats
    - Broadcaster information
    - No API key required
    - Rate limit: 10 req/min (generous)
    """

    SOURCE = "livescore"
    SPORT = "Football"

    # Platform name normalization (LiveScore → Canonical)
    PLATFORM_MAP = {
        "DAZN ES": "DAZN",
        "DAZN": "DAZN",
        "Movistar+": "Movistar Plus+",
        "Movistar Plus": "Movistar Plus+",
        "RTVE": "RTVE Play",
        "RTVE Play": "RTVE Play",
        "La Liga TV": "La Liga TV",
        "ESPN+": "ESPN+",
        "ESPN": "ESPN+",
        "Eurosport": "Eurosport Player",
        "Eurosport Player": "Eurosport Player",
    }

    # Language detection by region
    REGION_LANGUAGE_MAP = {
        "ES": "es-ES",  # Spain
        "MX": "es-LA",  # Mexico
        "AR": "es-LA",  # Argentina
        "CO": "es-LA",  # Colombia
        "CL": "es-LA",  # Chile
        "PE": "es-LA",  # Peru
        "BR": "pt-BR",  # Brazil
        "PT": "pt-PT",  # Portugal
    }

    def __init__(self):
        # LiveScore MCP endpoint (would be called via Claude MCP in production)
        self.base_url = "https://api.livescore.com/api/v2"
        self.timeout = 10

    def fetch_events(self) -> list[dict]:
        """
        Fetch upcoming and live football matches from LiveScore.

        Returns list of normalized event dicts ready for database storage.
        """
        try:
            events = []

            # Fetch upcoming fixtures
            upcoming = self._fetch_upcoming_fixtures()
            events.extend(upcoming)

            # Fetch live matches
            live = self._fetch_live_matches()
            events.extend(live)

            # Fetch recent results (last 24 hours)
            recent = self._fetch_recent_results()
            events.extend(recent)

            logger.info(f"[{self.SOURCE}] Fetched {len(events)} events from LiveScore")
            return events

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error fetching events: {e}")
            return []

    def _fetch_upcoming_fixtures(self) -> list[dict]:
        """Fetch upcoming matches for the next 30 days."""
        try:
            # In production, this would use LiveScore MCP
            # For now, return empty to avoid API calls
            # Claude Code will use MCP to populate this
            logger.info(f"[{self.SOURCE}] Fetching upcoming fixtures...")

            # Example response structure from LiveScore:
            # {
            #   "Leagues": [
            #     {
            #       "League": {
            #         "ID": "123",
            #         "Name": "Premier League"
            #       },
            #       "Events": [
            #         {
            #           "EventID": "12345",
            #           "EDate": "2024-12-01",
            #           "ETime": "15:00",
            #           "Home": {"Team_Key": "1", "TeamName": "Manchester City"},
            #           "Away": {"Team_Key": "2", "TeamName": "Arsenal"},
            #           "League": {"ID": "123", "Name": "Premier League"}
            #         }
            #       ]
            #     }
            #   ]
            # }

            events = []

            # This would be populated by Claude Code using LiveScore MCP
            # For now, return placeholder

            return events

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error fetching upcoming: {e}")
            return []

    def _fetch_live_matches(self) -> list[dict]:
        """Fetch currently live matches."""
        try:
            logger.info(f"[{self.SOURCE}] Fetching live matches...")

            # This would be populated by Claude Code using LiveScore MCP
            events = []
            return events

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error fetching live: {e}")
            return []

    def _fetch_recent_results(self) -> list[dict]:
        """Fetch results from the last 24 hours."""
        try:
            logger.info(f"[{self.SOURCE}] Fetching recent results...")

            # This would be populated by Claude Code using LiveScore MCP
            events = []
            return events

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error fetching recent: {e}")
            return []

    def _normalize_event(self, raw: dict) -> Optional[dict]:
        """
        Normalize LiveScore event to our standard format.

        Input (LiveScore format):
        {
            "EventID": "12345",
            "EDate": "2024-12-01",
            "ETime": "15:00",
            "Home": {"TeamName": "Manchester City"},
            "Away": {"TeamName": "Arsenal"},
            "League": {"Name": "Premier League"},
            "EventStatus": "LIVE" | "FT" | "PST",
            "Score": {"Home": 1, "Away": 0}
        }

        Output (our format):
        {
            "external_id": "...",
            "title": "...",
            "sport_name": "Football",
            "competition_name": "...",
            ...
        }
        """
        try:
            # Extract base data
            event_id = raw.get("EventID", "")
            home_team = raw.get("Home", {}).get("TeamName", "")
            away_team = raw.get("Away", {}).get("TeamName", "")
            competition = raw.get("League", {}).get("Name", "Unknown")

            # Normalize team names (preserve siglas)
            home_team = self._normalize_team_name(home_team)
            away_team = self._normalize_team_name(away_team)

            # Parse datetime
            date_str = raw.get("EDate", "")
            time_str = raw.get("ETime", "00:00")
            start_datetime = self._parse_datetime(date_str, time_str)

            if not start_datetime:
                return None

            # Map status
            status_raw = raw.get("EventStatus", "PST").upper()
            if "LIVE" in status_raw:
                status = "live"
            elif "FT" in status_raw:
                status = "finished"
            else:
                status = "scheduled"

            # Get score if available
            score_home = raw.get("Score", {}).get("Home")
            score_away = raw.get("Score", {}).get("Away")

            # Extract broadcasters
            broadcasts = self._extract_broadcasts(raw.get("Broadcasts", []))

            return {
                "external_id": f"{self.SOURCE}_{event_id}",
                "title": f"{home_team} vs {away_team}",
                "sport_name": self.SPORT,
                "competition_name": competition,
                "participant_home": home_team,
                "participant_away": away_team,
                "start_datetime": start_datetime,
                "status": status,
                "score_home": score_home,
                "score_away": score_away,
                "broadcasts": broadcasts,
            }

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error normalizing event: {e}")
            return None

    def _normalize_team_name(self, name: str) -> str:
        """
        Normalize team name while preserving siglas and official format.

        Examples:
        - "Manchester City" → "Manchester City"
        - "FC Barcelona" → "FC Barcelona"
        - "VfB Stuttgart" → "VfB Stuttgart"
        """
        if not name:
            return ""

        # Add specific mappings here as needed
        MAPPINGS = {
            "Manchester City Football Club": "Manchester City",
            "Arsenal Football Club": "Arsenal",
            "Liverpool Football Club": "Liverpool",
            "Real Madrid Club de Fútbol": "Real Madrid",
            "FC Barcelona": "FC Barcelona",
        }

        return MAPPINGS.get(name, name)

    def _parse_datetime(self, date_str: str, time_str: str) -> Optional[datetime]:
        """Parse date and time to datetime object."""
        try:
            # LiveScore format: "2024-12-01" and "15:00"
            combined = f"{date_str} {time_str}"
            return datetime.fromisoformat(combined).replace(tzinfo=None)
        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error parsing datetime: {e}")
            return None

    def _extract_broadcasts(self, broadcasts_raw: list[dict]) -> list[dict]:
        """Extract and normalize broadcaster information."""
        broadcasts = []

        for bc in broadcasts_raw:
            try:
                platform_raw = bc.get("Channel", "")
                platform = self.PLATFORM_MAP.get(platform_raw, platform_raw)

                region = bc.get("Region", "ES")
                language = self.REGION_LANGUAGE_MAP.get(region, "es-ES")

                broadcasts.append(
                    {
                        "platform": platform,
                        "language": language,
                        "event_url": bc.get("URL", ""),
                        "vod_url": bc.get("VodURL", ""),
                    }
                )
            except Exception as e:
                logger.error(f"[{self.SOURCE}] Error extracting broadcast: {e}")
                continue

        return broadcasts


# In schedule/management/commands/import_livescore_fixtures.py:
#
# from django.core.management.base import BaseCommand
# from schedule.services.livescore_adapter import LivescoreAdapter
# from schedule.models import Event, Broadcast, Platform, Competition, Sport
#
# class Command(BaseCommand):
#     help = "Import football fixtures from LiveScore"
#
#     def handle(self, *args, **options):
#         adapter = LivescoreAdapter()
#         events = adapter.fetch_events()
#
#         platform_cache = {}
#         created = 0
#         updated = 0
#
#         for event_dict in events:
#             # Ensure sport exists
#             sport, _ = Sport.objects.get_or_create(
#                 name="Football",
#                 defaults={"slug": "football"}
#             )
#
#             # Ensure competition exists
#             competition, _ = Competition.objects.get_or_create(
#                 sport=sport,
#                 name=event_dict["competition_name"],
#                 defaults={
#                     "slug": event_dict["competition_name"].lower().replace(" ", "-"),
#                     "source": adapter.SOURCE,
#                 }
#             )
#
#             # Create or update event
#             obj, is_new = Event.objects.update_or_create(
#                 external_id=event_dict["external_id"],
#                 competition=competition,
#                 defaults={
#                     "title": event_dict["title"],
#                     "participant_home": event_dict["participant_home"],
#                     "participant_away": event_dict["participant_away"],
#                     "start_datetime": event_dict["start_datetime"],
#                     "status": event_dict["status"],
#                     "score_home": event_dict.get("score_home"),
#                     "score_away": event_dict.get("score_away"),
#                 }
#             )
#
#             if is_new:
#                 created += 1
#             else:
#                 updated += 1
#
#             # Create broadcasts
#             for broadcast_dict in event_dict.get("broadcasts", []):
#                 platform_name = broadcast_dict["platform"]
#
#                 if platform_name not in platform_cache:
#                     platform, _ = Platform.objects.get_or_create(
#                         name=platform_name,
#                         defaults={"slug": platform_name.lower().replace(" ", "-")}
#                     )
#                     platform_cache[platform_name] = platform
#
#                 Broadcast.objects.update_or_create(
#                     event=obj,
#                     platform=platform_cache[platform_name],
#                     defaults={
#                         "language": broadcast_dict["language"],
#                         "event_url": broadcast_dict.get("event_url", ""),
#                         "vod_url": broadcast_dict.get("vod_url", ""),
#                     }
#                 )
#
#         self.stdout.write(
#             self.style.SUCCESS(f"Created {created}, Updated {updated}")
#         )
