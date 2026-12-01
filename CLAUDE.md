# Sports Stream Platform — Architecture & Development Guide

**Live Demo**: [sports-stream-platform-unififer.onrender.com](https://sports-stream-platform-unififer.onrender.com)

This document defines architecture rules, naming conventions, and workflows for the Sports Stream Platform. Claude Code reads this file to maintain consistency across all changes.

---

## Project Overview

**Purpose**: Aggregator of live and on-demand sports broadcasts in Spanish, telling users which platform (DAZN, Movistar Plus+, RTVE Play, etc.) shows each event.

**Tech Stack**:
- **Backend**: Django 4.2+ with DRF (Django REST Framework)
- **Frontend**: Django templates + vanilla HTML/CSS
- **Mobile**: Flutter app (Phase 2) consuming the same REST API
- **Database**: PostgreSQL (production), SQLite (development)
- **Deployment**: Render.com (serverless)
- **Data sources**: Football-Data.org, TheSportsDB, Jolpica F1, LiveScore (via MCPs in development)

**Core Business Rules** (implemented in `schedule/models.py`):
1. Only events with **at least one Spanish-language broadcast** are shown
2. Events are grouped by status: **Upcoming** (live badge or date), **On Demand** (past 14 days only), **Finished** (hidden after 14 days)
3. Latin American Spanish broadcasts show a 🌎 icon

---

## Directory Structure

```
.
├── manage.py                           # Django entry point
├── requirements.txt                    # Python dependencies
├── .env.example                        # Public template for config
├── CLAUDE.md                           # This file
├── .claude/
│   └── skills/
│       └── sports-data-seeder/         # ← Use this skill for data import tasks
│           ├── SKILL.md
│           └── MCP_REFERENCE.md
├── streamsync/                         # Django project config
│   ├── settings.py                     # Settings (DB, apps, cache, etc.)
│   ├── urls.py                         # URL router
│   └── wsgi.py
├── schedule/                           # Main app
│   ├── models.py                       # Event, Broadcast, Platform, Sport
│   ├── views.py                        # Single index view (home page)
│   ├── admin.py                        # Django admin customization
│   ├── apps.py
│   ├── urls.py
│   ├── templates/
│   │   └── schedule/
│   │       ├── home.html               # Main page
│   │       └── _event_card.html        # Event card partial
│   ├── static/
│   │   └── css/
│   │       └── style.css               # All styling
│   ├── services/                       # Data import layer
│   │   ├── adapters.py                 # BaseSourceAdapter + all specific adapters
│   │   ├── jolpica_f1.py               # F1 adapter (working)
│   │   ├── api_football.py             # Football-Data.org adapter (skeleton)
│   │   ├── thesportsdb.py              # TheSportsDB adapter (skeleton)
│   │   ├── static_calendar.py          # MotoGP static calendar
│   │   └── api_tennis.py               # Tennis adapter (skeleton)
│   └── management/
│       └── commands/
│           ├── seed_demo_data.py       # Create demo sports/platforms/events
│           ├── import_all_sports.py    # Run all adapters in sequence
│           └── import_f1_calendar.py   # F1 import example
├── templates/
│   └── base.html                       # Shared HTML template
└── static/
    ├── css/
    │   └── style.css                   # Shared styles
    ├── fonts/                          # Custom fonts
    └── images/                         # Logos, icons

flutter_app/                            # Phase 2: Flutter mobile app
├── lib/
│   └── models/api_client.dart          # Consumes /api/v1/events/
└── pubspec.yaml
```

---

## Database Models

### Event

```python
class Event(models.Model):
    external_id      # Unique ID from source (e.g., "football-data.org:12345")
    source           # Adapter name (e.g., "football_data", "jolpica_f1")
    sport            # FK to Sport
    competition      # FK to Competition
    home_team        # CharField (normalized name, e.g., "FC Barcelona")
    away_team        # CharField (or null for individual sports)
    start_datetime   # DateTime (UTC)
    status           # "scheduled", "live", "finished"
    created_at       # Auto timestamp
    updated_at       # Auto timestamp

    @property
    def is_visible   # True if has ≥1 Spanish broadcast + not expired
    @property
    def spanish_broadcasts  # Filtered to es-ES or es-LA only
```

### Broadcast

```python
class Broadcast(models.Model):
    event            # FK to Event
    platform         # FK to Platform
    language         # "es-ES" (Spain) or "es-LA" (Latin America)
    broadcast_url    # Optional link to watch
    created_at
    updated_at
```

### Platform

```python
class Platform(models.Model):
    name             # Canonical name ("DAZN", "Movistar Plus+", "RTVE Play")
```

### Sport & Competition

```python
class Sport(models.Model):
    name             # "Football", "F1", "NBA", etc.

class Competition(models.Model):
    name             # "Champions League", "Formula 1", "NBA", etc.
    sport            # FK to Sport
```

---

## Architecture Principles

### 1. **Adapter Pattern for Data Sources**

All external data (APIs, scrapers, static files) is abstracted behind a **BaseSourceAdapter**:

```python
class BaseSourceAdapter(ABC):
    SOURCE = "unique_name"
    SPORT = "Football"

    @abstractmethod
    def fetch_events(self) -> list[dict]:
        """Return normalized event dicts."""
```

**Benefits**:
- Swap data sources without touching views or templates
- Test each adapter independently
- Easy to add new sports/competitions

**Never**:
- Make API calls in view handlers
- Hardcode event data in templates
- Skip normalization (team names, platform names, etc.)

### 2. **Management Commands, Not Scheduled Tasks**

Data import happens via **management commands**, not Celery or background tasks:

```bash
# Development (manual)
python manage.py import_f1_calendar
python manage.py import_football_events --source football-data.org

# Production (Render build step or cron)
python manage.py import_all_sports
```

**Why**:
- Render doesn't support free background workers
- Keeps deployment simple and stateless
- Easy to run on-demand or on a schedule
- Clear audit trail in deployment logs

### 3. **Data Normalization is Mandatory**

All adapters must normalize:

#### Team/Club Names
- **Preserve siglas in uppercase**: `VfB Stuttgart`, `FC Barcelona`, `PSV Eindhoven`, `AFC Ajax`
- **Store one canonical form** in `Event.home_team` / `Event.away_team`
- **Example mapping**:
  ```python
  TEAM_MAPPINGS = {
      "Manchester City Football Club": "Manchester City",
      "Real Madrid Club de Fútbol": "Real Madrid",
  }
  ```

#### Platform Names
Normalize to these canonical forms:

| Canonical | Aliases |
|-----------|---------|
| `DAZN` | "DAZN ES", "dazn-spain", "DAZN España" |
| `Movistar Plus+` | "Movistar+", "o2 Telefónica" |
| `RTVE Play` | "rtveplay", "RTVE" |
| `La Liga TV` | "laliga-tv" |
| `Eurosport Player` | "eurosport" |

**Mapping pattern** (in each adapter):
```python
PLATFORM_MAP = {
    "DAZN ES": "DAZN",
    "Movistar+": "Movistar Plus+",
    "rtveplay": "RTVE Play",
}
```

#### Language Codes
- `"es-ES"` — Spanish (Spain)
- `"es-LA"` — Spanish (Latin America)
- Determined by broadcast region, not by team location

### 4. **No Real-Time API Calls in Views**

✅ **Good**:
```python
# views.py
def index(request):
    events = Event.objects.filter(is_visible=True)
    # Data is cached in DB, refreshed by management command
    return render(request, "schedule/home.html", {"events": events})
```

❌ **Bad**:
```python
def index(request):
    adapter = SomeAdapter()
    events = adapter.fetch_events()  # DON'T: blocks request, hits rate limits
    return render(...)
```

### 5. **Versioned REST API (Separate from Views)**

The REST API is a parallel layer for mobile apps:

```
GET /api/v1/events/           # List events (filtered by status)
GET /api/v1/events/{id}/      # Event details
GET /api/v1/platforms/        # Available broadcast platforms
```

**Rules**:
- Never hardcode data in API responses
- Reuse `Event.is_visible` and `Event.spanish_broadcasts` logic
- Support same filtering as web UI (live/upcoming/on-demand)

---

## Naming Conventions

| Entity | Rule | Example |
|--------|------|---------|
| **Adapter class** | `{Source}Adapter` | `JolpicaF1Adapter`, `FootballDataAdapter`, `LivescoreAdapter` |
| **Management command** | `import_<sport>[_<source>]` or `sync_<sport>` | `import_f1_calendar`, `import_football_events`, `sync_all_sports` |
| **Model external_id** | `{source}:{id}` or just the API's ID | `football-data.org:12345` or `12345` |
| **Source name (SOURCE constant)** | kebab-case or snake_case | `"football_data"`, `"jolpica_f1"`, `"livescore"` |
| **Platform name** | Canonical form (see above) | `"DAZN"`, `"Movistar Plus+"`, `"RTVE Play"` |
| **Language code** | ISO 639-1 + region | `"es-ES"`, `"es-LA"`, `"pt-BR"` |

---

## Development Workflow

### Adding a New Sport/Competition

**Example**: "Add basketball (NBA) using TheSportsDB"

#### 1. Explore the Data Source (Using MCPs)

```
me: "Use the thesportsdb MCP to show me NBA games in December 2024, normalized to our schema"
```

Claude Code (with this CLAUDE.md) will:
- Use the thesportsdb MCP to fetch live schema
- Extract team names, start times, broadcasters
- Show you a few normalized events

#### 2. Write the Adapter

**File**: `schedule/services/adapters.py` → add `NBAAdapter` class

```python
class NBAAdapter(BaseSourceAdapter):
    SOURCE = "thesportsdb"
    SPORT = "Basketball"

    def fetch_events(self) -> list[dict]:
        # 1. Query TheSportsDB
        # 2. Normalize team names (preserve siglas)
        # 3. Map platforms (ESPN+ → "ESPN+", etc.)
        # 4. Return list of dicts with schema: external_id, sport, competition, home_team, away_team, start_datetime, platform, language, status
```

#### 3. Create a Management Command

**File**: `schedule/management/commands/import_nba.py`

```python
from django.core.management.base import BaseCommand
from schedule.services.adapters import NBAAdapter
from schedule.models import Event, Broadcast, Platform

class Command(BaseCommand):
    help = "Import NBA games from TheSportsDB"

    def handle(self, *args, **options):
        adapter = NBAAdapter()
        events = adapter.fetch_events()

        # Use update_or_create to avoid duplicates
        for event_dict in events:
            Event.objects.update_or_create(
                external_id=event_dict["external_id"],
                source=adapter.SOURCE,
                defaults={...}
            )
            Broadcast.objects.update_or_create(...)

        self.stdout.write("Imported X events")
```

#### 4. Test Locally

```bash
python manage.py import_nba
python manage.py shell
>>> Event.objects.filter(source="thesportsdb").count()
# Should see >0 events
```

#### 5. Add to `import_all_sports.py`

```python
# schedule/management/commands/import_all_sports.py

def handle(self, *args, **options):
    adapters = [
        JolpicaF1Adapter(),
        FootballDataAdapter(),
        NBAAdapter(),  # ← Add this
        # ... others
    ]

    for adapter in adapters:
        try:
            events = adapter.fetch_events()
            # ... save to DB
        except Exception as e:
            self.stderr.write(f"Error with {adapter.SOURCE}: {e}")
```

#### 6. Deploy to Render

The build command already runs:
```bash
python manage.py import_all_sports
```

Your new adapter will be called automatically on each deployment.

---

## MCP Usage for Development

**When to use MCPs**:
- Exploring a new API's schema before writing an adapter
- Testing normalization rules (team names, platform names)
- Generating mock data for testing
- Understanding rate limits and free tier constraints

**MCPs available** (see `.claude/skills/sports-data-seeder/MCP_REFERENCE.md`):
- **livescore**: Football/soccer fixtures, teams, broadcasters
- **sportsdata**: F1, MotoGP, motorsports calendars
- **thesportsdb**: NBA, tennis, general sports
- **jolpica_f1**: F1 (open, production-ready)

**MCPs are for development only**:
- Use in Claude Code to explore and generate adapters
- Don't hardcode MCP calls in production code
- All production data comes from cached DB, refreshed by management commands

---

## Production Deployment (Render)

### Build Command

```bash
pip install -r requirements.txt \
  && python manage.py migrate \
  && python manage.py createcachetable \
  && python manage.py collectstatic --noinput \
  && python manage.py seed_demo_data --no-events \
  && python manage.py import_all_sports
```

**What it does**:
1. Install dependencies
2. Run migrations
3. Set up cache table
4. Collect static files (CSS, fonts, images)
5. Create sports and platforms (demo data) but no events
6. Run all adapters to populate events from live APIs

### Start Command

```bash
gunicorn streamsync.wsgi:application
```

### Environment Variables (Set in Render Dashboard)

| Name | Example | Required? |
|------|---------|-----------|
| `DJANGO_SECRET_KEY` | `abc123...` (generate with Django) | ✅ Yes |
| `DJANGO_DEBUG` | `False` | ✅ Yes |
| `DJANGO_ALLOWED_HOSTS` | `sports-stream-platform-unififer.onrender.com` | ✅ Yes |
| `FOOTBALL_DATA_TOKEN` | `your_token_here` | ⚠️ Optional (for Football-Data.org) |
| `THESPORTSDB_KEY` | `3` | ⚠️ Optional (test key is public) |
| `API_TENNIS_KEY` | `your_key` | ⚠️ Optional (for tennis) |

---

## REST API (Phase 2)

The Flutter app consumes this API:

### Endpoints

```
GET /api/v1/events/
    ?status=live|upcoming|ondemand
    ?sport=Football|F1|NBA
    ?competition=Champions%20League

GET /api/v1/events/{id}/

GET /api/v1/platforms/

GET /api/v1/sports/
```

### Response Format

```json
{
  "count": 42,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "external_id": "football-data.org:12345",
      "sport": "Football",
      "competition": "Champions League",
      "home_team": "FC Barcelona",
      "away_team": "Real Madrid",
      "start_datetime": "2024-12-01T20:00:00Z",
      "status": "scheduled",
      "broadcasts": [
        {
          "platform": "DAZN",
          "language": "es-ES",
          "broadcast_url": "https://..."
        }
      ]
    }
  ]
}
```

---

## Code Review Checklist

Before committing changes to `schedule/services/adapters.py` or management commands:

- [ ] Adapter inherits from `BaseSourceAdapter`
- [ ] `SOURCE` and `SPORT` constants are set
- [ ] `fetch_events()` returns a list of normalized dicts (or empty list on error)
- [ ] Team names use official capitalization (preserve siglas: `VfB`, `AFC`, `PSV`, etc.)
- [ ] Platform names are mapped to canonical forms via `PLATFORM_MAP`
- [ ] Language codes are ISO 639-1 format (`"es-ES"`, `"es-LA"`)
- [ ] No API keys are hardcoded (use `os.getenv()`)
- [ ] Error handling catches API failures gracefully
- [ ] Adapter docstring explains rate limits and free tier constraints
- [ ] Management command uses `update_or_create()` (never `create()` alone)
- [ ] Command tested locally: `python manage.py import_<name>`
- [ ] No duplicate events in DB (check `external_id` uniqueness)
- [ ] JSON fixture created if repeatable demo data is needed

---

## Resources & Links

- **Models**: `schedule/models.py`
- **Adapters**: `schedule/services/adapters.py`
- **Commands**: `schedule/management/commands/`
- **Templates**: `schedule/templates/schedule/`
- **Styles**: `static/css/style.css`
- **Skill (Claude Code)**: `.claude/skills/sports-data-seeder/SKILL.md`
- **MCP Reference**: `.claude/skills/sports-data-seeder/MCP_REFERENCE.md`
- **README**: `README.md` (user-facing docs, legal notes on DAZN/Movistar+)

---

## Common Tasks

### "Import events from [new API]"

1. Read `.claude/skills/sports-data-seeder/MCP_REFERENCE.md`
2. Use MCPs to explore the API schema
3. Create adapter in `schedule/services/adapters.py`
4. Create management command in `schedule/management/commands/`
5. Test: `python manage.py import_<sport>`
6. Add to `import_all_sports.py`

### "Fix event visibility or status logic"

Edit `schedule/models.py:Event.is_visible` and `Event.spanish_broadcasts` properties.

### "Change platform name or broadcast mapping"

Edit adapter's `PLATFORM_MAP` dict or add normalization in `_normalize_event()` method.

### "Deploy to Render"

Push to `main` branch. Render auto-deploys using the build/start commands above.

---

## Notes

- **Data freshness**: Events are synced on each deployment. For more frequent updates, set up a Render cron job or external service.
- **Rate limits**: Free APIs have limits. Cache aggressively in the DB; never call APIs on every request.
- **Scraping DAZN/Movistar+**: Not recommended. See `README.md` for legal notes. Manual `/admin/` entry is safer.
- **Flutter app**: Consumes `/api/v1/events/` only. No direct DB access.

---

**Last updated**: 2026-12-01
