# MCP Quick Reference for Sports Data

## Available MCPs & Connection Details

### 1. **Livescore MCP** (Football/Soccer) ⭐ FREE, NO KEY

**What it does**: Live match scores, team data, fixtures, standings from 1,000+ leagues

**When to use**:
- Discover upcoming football matches from ANY league worldwide
- Get live scores in real-time
- Find broadcasters and match details
- Get team standings and stats

**Installation**:
```bash
claude mcp add --transport http livescore https://livescoremcp.com/mcp
```

**Example queries**:
```
"Get all upcoming Champions League matches in December 2024"
"Show me live scores for La Liga today"
"Which teams are in the Premier League top 4?"
"Get fixtures for all Spanish teams this week"
```

**Useful data returned**:
- Match ID, home/away teams (official names)
- Start time (UTC)
- Competition name
- Live score (if ongoing)
- Status (scheduled, live, finished)
- Broadcaster information (channel, region)

**Rate limit**: 10 req/min (free, no registration needed) ✅

**What to extract for adapter**:
```python
{
    "external_id": f"livescore_{match['id']}",
    "title": f"{match['homeTeam']['name']} vs {match['awayTeam']['name']}",
    "sport_name": "Football",
    "competition_name": match['competition']['name'],
    "participant_home": match["homeTeam"]["name"],
    "participant_away": match["awayTeam"]["name"],
    "start_datetime": parse_iso(match["utcDate"]),
    "status": map_livescore_status(match["status"]),
    "score_home": match.get("score", {}).get("home"),
    "score_away": match.get("score", {}).get("away"),
    "broadcasts": [
        {
            "platform": normalize_platform(broadcast["channel"]),
            "language": get_language(broadcast.get("region", "ES")),
            "event_url": broadcast.get("url", "")
        }
        for broadcast in match.get("broadcasts", [])
    ]
}
```

---

### 2. **sportsdata-mcp** (Open Source — F1, Motor, Football) ⭐ FREE, 800+ TOOLS

**What it does**:
- F1 calendar, driver standings, live race data
- MotoGP, IndyCar, motorsports
- Football from 100+ leagues
- 40+ free data sources (NO API KEYS needed)
- 800+ tools for sports data

**Installation**:
```bash
claude mcp add sportsdata -- uvx sportsdata-mcp serve
```

**Repository**: https://github.com/DanielTomaro13/sportsdata-mcp

**Key Features**:
- ✅ **40+ free sources** (no authentication)
- ✅ **F1 live telemetry** (gaps, tire wear, positions)
- ✅ **MotoGP schedules** and results
- ✅ **Football from worldwide leagues**
- ✅ **Basketball, tennis, cricket**
- ✅ **Live race tracking**

**Example queries**:
```
"F1 2024 complete schedule with all races"
"Show me current F1 driver standings"
"MotoGP 2024 calendar and upcoming races"
"Get live F1 race data for today"
"Premier League standings"
"NBA games today with scores"
```

**What it covers**:
```
Motorsports:
  ├─ Formula 1 (calendar, standings, results, live data)
  ├─ MotoGP (schedule, standings, results)
  ├─ IndyCar (calendar, results)
  └─ Formula E (races, standings)

Football:
  ├─ Premier League, La Liga, Serie A, Bundesliga, Ligue 1
  ├─ Champions League, Europa League
  ├─ National teams (World Cup, Euros)
  └─ 100+ other leagues

Other Sports:
  ├─ Basketball (NBA, Euroleague)
  ├─ Tennis (ATP, WTA, Grand Slams)
  ├─ Cricket, Ice Hockey, Rugby
  └─ And many more...
```

**Rate limits**:
- Very generous (no documented limits)
- 40+ sources = distributed load
- No API keys = no quota issues ✅

**What to extract for F1 adapter**:
```python
{
    "external_id": f"f1_{season}_{round}",
    "title": f"{race['name']} - Formula 1",
    "sport_name": "Formula 1",
    "competition_name": f"Formula 1 World Championship {season}",
    "start_datetime": parse_iso(race["date"]),
    "participant_home": None,  # F1 uses drivers
    "participant_away": None,
    "status": map_f1_status(race["status"]),
    "broadcasts": [
        {
            "platform": "DAZN",
            "language": "es-ES",
            "event_url": f"https://www.dazn.com/es-ES/f1"
        }
    ],
    "result_text": get_f1_result(race)  # e.g., "1st Verstappen, 2nd Norris"
}
```

**What to extract for MotoGP adapter**:
```python
{
    "external_id": f"motogp_{season}_{round}",
    "title": f"{race['name']} - MotoGP",
    "sport_name": "MotoGP",
    "competition_name": f"MotoGP World Championship {season}",
    "start_datetime": parse_iso(race["date"]),
    "status": map_motogp_status(race["status"]),
    "broadcasts": [
        {
            "platform": "DAZN",
            "language": "es-ES",
            "event_url": "https://www.dazn.com/es-ES/motogp"
        }
    ]
}
```

**What to extract for Football adapter**:
```python
{
    "external_id": f"sportsdata_football_{match['id']}",
    "title": f"{match['home']} vs {match['away']}",
    "sport_name": "Football",
    "competition_name": match["league"],
    "participant_home": match["home"],
    "participant_away": match["away"],
    "start_datetime": parse_iso(match["startTime"]),
    "status": map_football_status(match["status"]),
    "score_home": match.get("homeGoals"),
    "score_away": match.get("awayGoals"),
    "broadcasts": [
        {
            "platform": normalize_platform(broadcast),
            "language": "es-ES",
            "event_url": ""
        }
    ]
}
```

---

### 3. **TheSportsDB MCP** (NBA, Tennis, MotoGP, General Sports)

**What it does**: NBA games, tennis tournaments, MotoGP, Wimbledon, general sports data

**When to use**:
- NBA schedule and teams
- Tennis (ATP, WTA, Grand Slams like Wimbledon)
- MotoGP (as backup to sportsdata)
- Any other sports TheSportsDB covers

**Connection**:
```bash
npx @anthropic-ai/mcp-server-thesportsdb
```

**Public API key**: `3` (official test key, shared by TheSportsDB)

**Example query**:
```
"NBA schedule for December 2024"
"Wimbledon 2024 matches and broadcasters"
"MotoGP 2024 calendar"
```

**Useful endpoints**:
- `/eventslast.php?league=NBA` — recent NBA games
- `/eventnext.php?league=Wimbledon` — upcoming tennis
- `/eventsday.php?d=2024-12-01&league=NBA` — games on a specific day

**Rate limit**: Very restricted on free tier (~10 req/min); always use cache

**What to extract for adapter**:
```python
{
    "external_id": event["idEvent"],
    "home_team": event["strHomeTeam"],
    "away_team": event["strAwayTeam"],
    "start_datetime": parse_iso(event["dateEvent"]),
    "competition": event["strLeague"],
    "platforms": extract_broadcasters(event["strBroadcaster"]),
    "status": map_status(event["strStatus"])
}
```

---

### 4. **Jolpica F1 MCP** (F1 Only, Open)

**What it does**: F1 calendar, race results, driver standings (successor to Ergast)

**When to use**:
- Production-ready F1 data
- No authentication required
- Unlimited requests
- Highest reliability for F1

**Connection**:
```bash
npx @anthropic-ai/mcp-server-jolpica-f1
```

**Example query**:
```
"F1 2024 complete calendar with all races and UTC times"
"Driver standings after the last race"
```

**Useful endpoints**:
- `/races/2024` — entire 2024 season
- `/races/2024/{round}` — specific round details
- `/drivers/standings` — driver championship

**Rate limit**: Unlimited (open API)

**What to extract for adapter**:
```python
{
    "external_id": f"f1_2024_{race['round']}",
    "sport": "F1",
    "competition": "Formula 1 World Championship 2024",
    "home_team": None,
    "away_team": None,
    "start_datetime": parse_iso(race["date"]),
    "circuit": race["Circuit"]["name"],
    "location": f"{race['Circuit']['Location']['locality']}, {race['Circuit']['Location']['country']}",
    "platforms": [{"name": "DAZN", "region": "ES"}]
}
```

---

## 🎯 MCP Selection Guide

### For Football Data
**Use**: Livescore MCP (best coverage, real-time, 1,000+ leagues)
- ✅ No API key
- ✅ 10 req/min (plenty for sync cycles)
- ✅ Live scores, standings, broadcasts
- ✅ 1,000+ leagues worldwide

**Backup**: sportsdata-mcp (if Livescore fails)
- ✅ Free, 40+ sources
- ✅ Multiple football sources

### For Motorsports (F1, MotoGP)
**Use**: sportsdata-mcp (most comprehensive)
- ✅ No API key
- ✅ F1 live telemetry
- ✅ MotoGP, IndyCar
- ✅ 800+ tools

**Backup**: Jolpica F1 (if sportsdata fails)
- ✅ F1 specific
- ✅ Unlimited requests
- ✅ No dependencies

### For Basketball/Tennis
**Use**: TheSportsDB (good coverage)
- ✅ Public test key
- ✅ NBA, tennis, more
- ⚠️ 10 req/min (slower)

**Backup**: sportsdata-mcp (if TheSportsDB fails)
- ✅ Basketball, tennis included
- ✅ No API key

---

## Setup & Configuration

### Install All MCPs (Recommended)
```bash
# In Claude Code terminal:

# 1. Livescore (Football)
claude mcp add --transport http livescore https://livescoremcp.com/mcp

# 2. Sportsdata (F1, MotoGP, Football)
claude mcp add sportsdata -- uvx sportsdata-mcp serve

# 3. Jolpica F1 (Backup F1)
# (Usually pre-installed or via npx)

# 4. TheSportsDB (NBA, Tennis)
# (Usually pre-installed or via npx)
```

### Verify Installation
```bash
# In Claude Code, run:
claude mcp list

# Should show:
# livescore (HTTP)
# sportsdata (stdio)
# [other MCPs...]
```

---

## Workflow: "Add LiveScore Adapter"

**Step 1**: Use Livescore MCP to explore
```
me: "Use livescore MCP to show me all upcoming Champions League matches with broadcasters"
Claude: [Uses Livescore MCP to fetch data]
```

**Step 2**: Create adapter
```python
# schedule/services/livescore_adapter.py
class LivescoreAdapter(BaseSourceAdapter):
    SOURCE = "livescore"
    SPORT = "Football"

    def fetch_events(self):
        # Use Livescore API or MCP
        # Return normalized events
```

**Step 3**: Register in SyncManager
```python
# schedule/services/sync_manager.py
from schedule.services.livescore_adapter import LivescoreAdapter
adapters["livescore"] = LivescoreAdapter()
```

**Step 4**: Test
```bash
python manage.py sync_live_data --verbose
# Should now include Livescore events
```

**Step 5**: Verify on page
```
# Browser: http://127.0.0.1:8000
# Should see new football events from Livescore
```

---

## Production Deployment Checklist

- [ ] All MCPs installed locally (test first)
- [ ] Adapters created and tested
- [ ] Registered in SyncManager
- [ ] python manage.py sync_live_data runs without errors
- [ ] Events appear on page
- [ ] No API keys hardcoded (all MCPs are free)
- [ ] Deploy to Render
- [ ] Verify on production
- [ ] Set up cron job (optional)

---

## See Also

- Skill: `.claude/skills/sports-data-seeder/SKILL.md`
- Code: `schedule/services/adapters.py`
- Commands: `schedule/management/commands/`
- Models: `schedule/models.py` (Event, Broadcast, Platform)

**What it does**: F1 calendar, race results, driver standings (successor to Ergast)

**When to use**:
- Production-ready F1 data
- No authentication required
- Unlimited requests
- Highest reliability for F1

**Connection**:
```bash
npx @anthropic-ai/mcp-server-jolpica-f1
```

**Example query**:
```
"F1 2024 complete calendar with all races and UTC times"
"Driver standings after the last race"
```

**Useful endpoints**:
- `/races/2024` — entire 2024 season
- `/races/2024/{round}` — specific round details
- `/drivers/standings` — driver championship

**Rate limit**: Unlimited (open API)

**What to extract for adapter**:
```python
{
    "external_id": f"f1_2024_{race['round']}",
    "sport": "F1",
    "competition": "Formula 1 World Championship 2024",
    "home_team": None,
    "away_team": None,
    "start_datetime": parse_iso(race["date"]),
    "circuit": race["Circuit"]["name"],
    "location": f"{race['Circuit']['Location']['locality']}, {race['Circuit']['Location']['country']}",
    "platforms": [{"name": "DAZN", "region": "ES"}]  # You map this
}
```

---

## Adapter Template (Copy & Adapt)

```python
"""
schedule/services/adapters.py — Add this to the file

MySourceAdapter: Template for a new data source.
Replace "MySource", "MyDomain", and the fetch logic.
"""

import os
from datetime import datetime
from typing import Optional
from abc import ABC, abstractmethod

import requests


class BaseSourceAdapter(ABC):
    """Base class for all sports data adapters."""

    SOURCE = None  # Override: "football_data", "jolpica_f1", etc.
    SPORT = None   # Override: "Football", "F1", "NBA", etc.

    @abstractmethod
    def fetch_events(self) -> list[dict]:
        """
        Fetch events from source and return normalized list.

        Each dict must have:
        - external_id: unique ID at source
        - sport: "Football", "F1", "NBA", etc.
        - competition: "Champions League", "Formula 1", etc.
        - home_team: team name or None (for individual sports)
        - away_team: team name or None
        - start_datetime: Python datetime (UTC)
        - platform: "DAZN", "Movistar Plus+", etc.
        - language: "es-ES", "es-LA", etc.
        - status: "scheduled", "live", "finished"
        - broadcast_url: (optional) link to watch
        """
        pass


class MySourceAdapter(BaseSourceAdapter):
    """
    Adapter for [MySource Name/API].

    Rate limits: [describe free tier limits]
    Authentication: [API key required? Optional docs link]
    Coverage: [what sports/competitions]
    """

    SOURCE = "my_source"
    SPORT = "Football"  # or "F1", "NBA", etc.

    # Platform name mapping (API → canonical)
    PLATFORM_MAP = {
        "DAZN ES": "DAZN",
        "Movistar+": "Movistar Plus+",
        "rtve": "RTVE Play",
        "eurosport": "Eurosport Player",
    }

    def __init__(self):
        # Read API key from .env if required
        self.api_key = os.getenv("MY_SOURCE_API_KEY", "")
        self.base_url = "https://api.mysource.com/v1"

    def fetch_events(self) -> list[dict]:
        """Fetch events from MySource API and normalize."""
        try:
            response = requests.get(
                f"{self.base_url}/events",
                headers={
                    "Authorization": f"Bearer {self.api_key}" if self.api_key else None,
                    "Accept": "application/json"
                },
                timeout=10
            )
            response.raise_for_status()
        except requests.RequestException as e:
            print(f"[{self.SOURCE}] API error: {e}")
            return []

        events = []

        for raw_event in response.json().get("data", []):
            try:
                event = self._normalize_event(raw_event)
                if event:
                    events.append(event)
            except KeyError as e:
                print(f"[{self.SOURCE}] Skipping malformed event: {e}")
                continue

        print(f"[{self.SOURCE}] Fetched {len(events)} events")
        return events

    def _normalize_event(self, raw: dict) -> Optional[dict]:
        """Convert raw API response to normalized event dict."""

        # Extract teams (normalize names)
        home_team = raw.get("homeTeam", {}).get("name", "")
        away_team = raw.get("awayTeam", {}).get("name", "")

        # Normalize team names (preserve siglas, official format)
        home_team = self._normalize_team_name(home_team)
        away_team = self._normalize_team_name(away_team)

        # Extract start time (convert to UTC datetime)
        start_str = raw.get("utcDate") or raw.get("startTime")
        if not start_str:
            return None

        start_datetime = datetime.fromisoformat(start_str.replace("Z", "+00:00"))

        # Extract platform info
        broadcaster = raw.get("broadcast", {}).get("channel", "")
        platform = self.PLATFORM_MAP.get(broadcaster, broadcaster)

        # Determine language (heuristic: check broadcast region or IP)
        language = self._detect_language(raw)

        # Determine status
        status_raw = raw.get("status", "").lower()
        if "live" in status_raw:
            status = "live"
        elif "finish" in status_raw or "completed" in status_raw:
            status = "finished"
        else:
            status = "scheduled"

        return {
            "external_id": raw.get("id"),
            "sport": self.SPORT,
            "competition": raw.get("competition", {}).get("name", "Unknown"),
            "home_team": home_team,
            "away_team": away_team,
            "start_datetime": start_datetime,
            "platform": platform,
            "language": language,
            "status": status,
            "broadcast_url": raw.get("broadcast", {}).get("url"),
        }

    def _normalize_team_name(self, name: str) -> str:
        """
        Normalize team name while preserving siglas and official format.

        Examples:
        - "VfB Stuttgart" → "VfB Stuttgart" (keep as is)
        - "FC Barcelona" → "FC Barcelona"
        - "Manchester City Football Club" → "Manchester City"
        """
        # Add specific mappings here
        MAPPINGS = {
            "Manchester City Football Club": "Manchester City",
            "Arsenal Football Club": "Arsenal",
            # ...
        }
        return MAPPINGS.get(name, name)

    def _detect_language(self, raw: dict) -> str:
        """Detect language from broadcast info or region."""
        # Heuristic: check broadcaster region
        region = raw.get("broadcast", {}).get("region", "ES")
        if region == "ES":
            return "es-ES"
        elif region in ["MX", "AR", "CO", "CL"]:
            return "es-LA"
        else:
            return "es-ES"  # default


# In schedule/management/commands/import_my_source.py:
#
# from django.core.management.base import BaseCommand
# from schedule.services.adapters import MySourceAdapter
# from schedule.models import Event, Broadcast, Platform
#
# class Command(BaseCommand):
#     help = "Import events from MySource API"
#
#     def handle(self, *args, **options):
#         adapter = MySourceAdapter()
#         events = adapter.fetch_events()
#
#         platform_cache = {}
#         created = 0
#         updated = 0
#
#         for event_dict in events:
#             # Ensure platform exists
#             platform_name = event_dict["platform"]
#             if platform_name not in platform_cache:
#                 platform, _ = Platform.objects.get_or_create(
#                     name=platform_name
#                 )
#                 platform_cache[platform_name] = platform
#
#             # Create or update event
#             obj, is_new = Event.objects.update_or_create(
#                 external_id=event_dict["external_id"],
#                 source=adapter.SOURCE,
#                 defaults={
#                     "sport": event_dict["sport"],
#                     "competition": event_dict["competition"],
#                     "home_team": event_dict["home_team"],
#                     "away_team": event_dict["away_team"],
#                     "start_datetime": event_dict["start_datetime"],
#                     "status": event_dict["status"],
#                 }
#             )
#
#             if is_new:
#                 created += 1
#             else:
#                 updated += 1
#
#             # Create broadcast record
#             Broadcast.objects.update_or_create(
#                 event=obj,
#                 platform=platform_cache[platform_name],
#                 defaults={
#                     "language": event_dict["language"],
#                     "broadcast_url": event_dict.get("broadcast_url"),
#                 }
#             )
#
#         self.stdout.write(
#             self.style.SUCCESS(f"Created {created}, Updated {updated}")
#         )
```

---

## Workflow: "Add LiveScore as Adapter"

**Step 1**: Read livescore MCP schema via Claude Code
```
me: "Use the livescore MCP to show me the fixture schema for upcoming Champions League matches in December"
```

**Step 2**: Claude Code (using this template) writes `LivescoreAdapter`:
- Maps `homeTeam.name` → `home_team` (normalized)
- Maps `broadcast.channel` via `PLATFORM_MAP`
- Extracts `utcDate` → `start_datetime`

**Step 3**: Create management command
```bash
python manage.py import_livescore_fixtures --competition "Champions League"
```

**Step 4**: Verify in DB
```bash
python manage.py shell
>>> Event.objects.filter(source="livescore").count()
# Should see >0 events with correct platforms
```

---

## Production Deployment Checklist

- [ ] API keys are in `.env` (never hardcoded)
- [ ] Free tier limits documented in adapter docstring
- [ ] Adapter tested locally with 3-5 real events
- [ ] Management command runs without errors
- [ ] Events created with correct `external_id`, `sport`, `platform`
- [ ] Broadcasts linked with correct `language` ("es-ES" or "es-LA")
- [ ] On Render, management command runs in build step (not on each request)
- [ ] Cron job or scheduler calls the import command periodically
- [ ] No real-time API calls in view handlers (all cached in DB)

---

## See Also

- Skill: `.claude/skills/sports-data-seeder/SKILL.md`
- Code: `schedule/services/adapters.py`
- Commands: `schedule/management/commands/import_*.py`
- Models: `schedule/models.py` (Event, Broadcast, Platform)
