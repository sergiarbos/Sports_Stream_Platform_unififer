"""
Sportsdata MCP Adapter

Fetches sports data from sportsdata-mcp (DanielTomaro13/sportsdata-mcp).
Covers: F1, MotoGP, Football, Basketball, Tennis, and 40+ free sources.
No API key required. Unlimited requests.

Installation:
  claude mcp add sportsdata -- uvx sportsdata-mcp serve

Repository:
  https://github.com/DanielTomaro13/sportsdata-mcp

Usage:
  python manage.py import_sportsdata_events

Data sources:
  - Formula 1 (calendar, driver standings, live telemetry)
  - MotoGP (schedule, standings, results)
  - Football (100+ leagues worldwide)
  - Basketball (NBA, Euroleague)
  - Tennis (ATP, WTA, Grand Slams)
  - 40+ free data sources (no authentication)
  - 800+ tools available
"""

import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


class SportsdataAdapter:
    """
    Adapter for Sportsdata MCP data source.

    Features:
    - 800+ tools across 40+ free data sources
    - F1, MotoGP, motorsports (live telemetry)
    - Football from 100+ leagues
    - Basketball, tennis, cricket
    - No API key required
    - Unlimited requests
    - Open source (Python-based)
    """

    SOURCE = "sportsdata_mcp"
    SPORTS = ["F1", "MotoGP", "Football", "Basketball", "Tennis"]

    # Platform name normalization
    PLATFORM_MAP = {
        "DAZN ES": "DAZN",
        "DAZN": "DAZN",
        "Movistar+": "Movistar Plus+",
        "Movistar Plus": "Movistar Plus+",
        "RTVE": "RTVE Play",
        "RTVE Play": "RTVE Play",
        "ESPN+": "ESPN+",
        "ESPN": "ESPN+",
        "Eurosport": "Eurosport Player",
    }

    # Language detection
    REGION_LANGUAGE_MAP = {
        "ES": "es-ES",
        "MX": "es-LA",
        "AR": "es-LA",
        "CO": "es-LA",
        "CL": "es-LA",
    }

    def __init__(self):
        # Sportsdata MCP would be called via Claude MCP in production
        self.timeout = 10
        self.cache = {}

    def fetch_events(self) -> list[dict]:
        """
        Fetch sports events from all available Sportsdata MCP sources.

        Returns list of normalized event dicts.
        """
        try:
            events = []

            # Fetch from each sport category
            events.extend(self._fetch_f1_events())
            events.extend(self._fetch_motogp_events())
            events.extend(self._fetch_football_events())
            events.extend(self._fetch_basketball_events())
            events.extend(self._fetch_tennis_events())

            logger.info(f"[{self.SOURCE}] Fetched {len(events)} events from Sportsdata MCP")
            return events

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error fetching events: {e}")
            return []

    # ═══════════════════════════════════════════════════════════════════════════
    # FORMULA 1
    # ═══════════════════════════════════════════════════════════════════════════

    def _fetch_f1_events(self) -> list[dict]:
        """
        Fetch Formula 1 calendar, standings, and results.

        Sportsdata MCP provides:
        - 2024 season calendar
        - Live race data (gaps, positions, tire wear)
        - Driver standings
        - Circuit information
        """
        try:
            logger.info(f"[{self.SOURCE}] Fetching F1 events...")

            # In production, would call sportsdata-mcp with:
            # tool_name: "get_f1_calendar" or similar
            # params: {"season": 2024, "include_live": True}

            events = []

            # Example F1 response structure from Sportsdata:
            # {
            #   "races": [
            #     {
            #       "round": 1,
            #       "name": "Bahrain Grand Prix",
            #       "date": "2024-03-02T13:00:00Z",
            #       "circuit": {
            #         "name": "Bahrain International Circuit",
            #         "location": "Sakhir, Bahrain"
            #       },
            #       "status": "scheduled" | "live" | "finished",
            #       "result": "1st Verstappen, 2nd Norris, ..."
            #     }
            #   ]
            # }

            # This would be populated by Claude Code using Sportsdata MCP
            # For now, return placeholder

            return events

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error fetching F1: {e}")
            return []

    def _normalize_f1_event(self, raw: dict) -> Optional[dict]:
        """Normalize F1 race to standard format."""
        try:
            race_name = raw.get("name", "")
            round_num = raw.get("round", "")
            start_datetime = datetime.fromisoformat(raw.get("date", "").replace("Z", "+00:00"))

            status_raw = raw.get("status", "scheduled").lower()
            if "live" in status_raw:
                status = "live"
            elif "finish" in status_raw:
                status = "finished"
            else:
                status = "scheduled"

            return {
                "external_id": f"{self.SOURCE}_f1_2024_{round_num}",
                "title": f"{race_name} - Formula 1",
                "sport_name": "Formula 1",
                "competition_name": "Formula 1 World Championship 2024",
                "participant_home": None,  # F1 uses drivers
                "participant_away": None,
                "start_datetime": start_datetime,
                "status": status,
                "result_text": raw.get("result", ""),
                "broadcasts": [
                    {
                        "platform": "DAZN",
                        "language": "es-ES",
                        "event_url": "https://www.dazn.com/es-ES/f1",
                        "vod_url": "",
                    }
                ],
            }

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error normalizing F1: {e}")
            return None

    # ═══════════════════════════════════════════════════════════════════════════
    # MOTOGP
    # ═══════════════════════════════════════════════════════════════════════════

    def _fetch_motogp_events(self) -> list[dict]:
        """
        Fetch MotoGP calendar, standings, and results.

        Sportsdata MCP provides:
        - 2024 season schedule
        - Rider standings
        - Live race tracking
        """
        try:
            logger.info(f"[{self.SOURCE}] Fetching MotoGP events...")

            # In production: tool_name: "get_motogp_schedule"
            events = []
            return events

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error fetching MotoGP: {e}")
            return []

    def _normalize_motogp_event(self, raw: dict) -> Optional[dict]:
        """Normalize MotoGP race to standard format."""
        try:
            race_name = raw.get("name", "")
            round_num = raw.get("round", "")
            start_datetime = datetime.fromisoformat(raw.get("date", "").replace("Z", "+00:00"))

            status_raw = raw.get("status", "scheduled").lower()
            if "live" in status_raw:
                status = "live"
            elif "finish" in status_raw:
                status = "finished"
            else:
                status = "scheduled"

            return {
                "external_id": f"{self.SOURCE}_motogp_2024_{round_num}",
                "title": f"{race_name} - MotoGP",
                "sport_name": "MotoGP",
                "competition_name": "MotoGP World Championship 2024",
                "start_datetime": start_datetime,
                "status": status,
                "result_text": raw.get("result", ""),
                "broadcasts": [
                    {
                        "platform": "DAZN",
                        "language": "es-ES",
                        "event_url": "https://www.dazn.com/es-ES/motogp",
                        "vod_url": "",
                    }
                ],
            }

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error normalizing MotoGP: {e}")
            return None

    # ═══════════════════════════════════════════════════════════════════════════
    # FOOTBALL
    # ═══════════════════════════════════════════════════════════════════════════

    def _fetch_football_events(self) -> list[dict]:
        """
        Fetch football matches from multiple leagues via Sportsdata.

        Covers:
        - Premier League, La Liga, Serie A, Bundesliga, Ligue 1
        - Champions League, Europa League
        - National teams
        - 100+ other leagues
        """
        try:
            logger.info(f"[{self.SOURCE}] Fetching football events...")

            # In production: tool_name: "get_football_matches"
            # params: {"leagues": ["premier_league", "la_liga", ...], "days_ahead": 30}

            events = []
            return events

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error fetching football: {e}")
            return []

    def _normalize_football_event(self, raw: dict) -> Optional[dict]:
        """Normalize football match to standard format."""
        try:
            home_team = raw.get("homeTeam", {}).get("name", "")
            away_team = raw.get("awayTeam", {}).get("name", "")
            league = raw.get("competition", {}).get("name", "Unknown")

            home_team = self._normalize_team_name(home_team)
            away_team = self._normalize_team_name(away_team)

            start_datetime = datetime.fromisoformat(raw.get("utcDate", "").replace("Z", "+00:00"))

            status_raw = raw.get("status", "TIMED").upper()
            if "LIVE" in status_raw:
                status = "live"
            elif "FINISHED" in status_raw:
                status = "finished"
            else:
                status = "scheduled"

            score_home = raw.get("score", {}).get("fullTime", {}).get("home")
            score_away = raw.get("score", {}).get("fullTime", {}).get("away")

            # Extract broadcasters
            broadcasts = self._extract_broadcasts(raw.get("broadcasts", []))

            return {
                "external_id": f"{self.SOURCE}_football_{raw.get('id', '')}",
                "title": f"{home_team} vs {away_team}",
                "sport_name": "Football",
                "competition_name": league,
                "participant_home": home_team,
                "participant_away": away_team,
                "start_datetime": start_datetime,
                "status": status,
                "score_home": score_home,
                "score_away": score_away,
                "broadcasts": broadcasts,
            }

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error normalizing football: {e}")
            return None

    # ═══════════════════════════════════════════════════════════════════════════
    # BASKETBALL
    # ═══════════════════════════════════════════════════════════════════════════

    def _fetch_basketball_events(self) -> list[dict]:
        """Fetch basketball games (NBA, Euroleague)."""
        try:
            logger.info(f"[{self.SOURCE}] Fetching basketball events...")
            # In production: tool_name: "get_nba_games"
            events = []
            return events
        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error fetching basketball: {e}")
            return []

    def _normalize_basketball_event(self, raw: dict) -> Optional[dict]:
        """Normalize basketball game to standard format."""
        try:
            home_team = raw.get("homeTeam", "")
            away_team = raw.get("awayTeam", "")
            start_datetime = datetime.fromisoformat(raw.get("gameTime", "").replace("Z", "+00:00"))

            status = "live" if raw.get("isLive") else "scheduled"
            score_home = raw.get("homeScore")
            score_away = raw.get("awayScore")

            return {
                "external_id": f"{self.SOURCE}_nba_{raw.get('gameId', '')}",
                "title": f"{home_team} vs {away_team}",
                "sport_name": "Basketball",
                "competition_name": "NBA",
                "participant_home": home_team,
                "participant_away": away_team,
                "start_datetime": start_datetime,
                "status": status,
                "score_home": score_home,
                "score_away": score_away,
                "broadcasts": [
                    {
                        "platform": "ESPN+",
                        "language": "en-US",
                        "event_url": "",
                    }
                ],
            }

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error normalizing basketball: {e}")
            return None

    # ═══════════════════════════════════════════════════════════════════════════
    # TENNIS
    # ═══════════════════════════════════════════════════════════════════════════

    def _fetch_tennis_events(self) -> list[dict]:
        """Fetch tennis matches (ATP, WTA, Grand Slams)."""
        try:
            logger.info(f"[{self.SOURCE}] Fetching tennis events...")
            # In production: tool_name: "get_tennis_matches"
            events = []
            return events
        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error fetching tennis: {e}")
            return []

    def _normalize_tennis_event(self, raw: dict) -> Optional[dict]:
        """Normalize tennis match to standard format."""
        try:
            player1 = raw.get("player1", "")
            player2 = raw.get("player2", "")
            tournament = raw.get("tournament", "")
            start_datetime = datetime.fromisoformat(raw.get("matchDate", "").replace("Z", "+00:00"))

            return {
                "external_id": f"{self.SOURCE}_tennis_{raw.get('matchId', '')}",
                "title": f"{player1} vs {player2}",
                "sport_name": "Tennis",
                "competition_name": tournament,
                "participant_home": player1,
                "participant_away": player2,
                "start_datetime": start_datetime,
                "status": "scheduled",
                "broadcasts": [],
            }

        except Exception as e:
            logger.error(f"[{self.SOURCE}] Error normalizing tennis: {e}")
            return None

    # ═══════════════════════════════════════════════════════════════════════════
    # UTILITY METHODS
    # ═══════════════════════════════════════════════════════════════════════════

    def _normalize_team_name(self, name: str) -> str:
        """Normalize team name while preserving siglas."""
        if not name:
            return ""

        MAPPINGS = {
            "Manchester City Football Club": "Manchester City",
            "Real Madrid Club de Fútbol": "Real Madrid",
            "FC Barcelona": "FC Barcelona",
        }

        return MAPPINGS.get(name, name)

    def _extract_broadcasts(self, broadcasts_raw: list[dict]) -> list[dict]:
        """Extract and normalize broadcaster information."""
        broadcasts = []

        for bc in broadcasts_raw:
            try:
                platform_raw = bc.get("channel", "")
                platform = self.PLATFORM_MAP.get(platform_raw, platform_raw)

                region = bc.get("region", "ES")
                language = self.REGION_LANGUAGE_MAP.get(region, "es-ES")

                broadcasts.append(
                    {
                        "platform": platform,
                        "language": language,
                        "event_url": bc.get("url", ""),
                        "vod_url": "",
                    }
                )
            except Exception as e:
                logger.error(f"[{self.SOURCE}] Error extracting broadcast: {e}")
                continue

        return (
            broadcasts
            if broadcasts
            else [
                {
                    "platform": "Unknown",
                    "language": "es-ES",
                    "event_url": "",
                    "vod_url": "",
                }
            ]
        )
