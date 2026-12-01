# Sports Data Seeder Skill

**Purpose**: Standardize how Claude Code generates, normalizes, and imports sports data into the Django backend using MCPs and management commands.

## When to Use This Skill

Invoke this skill when:
- Generating or syncing sports event data (football, F1, MotoGP, tennis, etc.)
- Writing new data source adapters (`schedule/services/adapters.py`)
- Creating or modifying management commands (`schedule/management/commands/`)
- Normalizing platform/broadcast names (DAZN, Movistar Plus+, RTVE Play, etc.)
- Building JSON fixtures or seed data for `loaddata`
- Setting up periodic data sync tasks (Celery or cron-based)

---

## Architecture Rules

### 1. **MCP Usage in Development**

Use MCPs to explore real data schemas and generate realistic adapters:

- **livescore MCP**: Football/soccer data (club names, match times, broadcasters)
- **sportsdata MCP**: F1 and motorsports (races, driver rankings, live telemetry)
- **thesportsdb MCP** (via adapter): NBA, tennis, MotoGP (public test key: `3`)
- **Jolpica F1 MCP** (native adapter): F1 calendar (no key required)

**Development workflow**:
1. Use MCPs via Claude Code to explore live API schemas
2. Generate mock event data and test normalization rules
3. Write the adapter class with `fetch_events()` method
4. Test locally with `python manage.py import_<sport>`
5. Commit the adapter and schema docs

### 2. **Data Normalization Rules**

#### Club/Team Names (Football)

Preserve official capitalization and format:
- **Siglas (keep uppercase)**: FC Barcelona → `FC Barcelona`, VfB Stuttgart → `VfB Stuttgart`, PSV Eindhoven → `PSV Eindhoven`, AFC Ajax → `AFC Ajax`
- **Consistency**: Store one normalized form in `Team.name` and an optional `Team.alternate_names` field for aliases
- **Example mapping**:
  ```python
  {
      "api_name": "Manchester City Football Club",
      "normalized": "Manchester City",
      "source": "football-data.org"
  }
  ```

#### Platform Names (Broadcasting)

Normalize to these canonical forms:
- **Spain**: `DAZN`, `Movistar Plus+`, `RTVE Play`, `La Liga TV`, `Eurosport Player`
- **Latin America**: Same platforms + regional variants (e.g., `ESPN+`, `Star+`)
- **Regional codes**: `Broadcast.language = "es-ES"` (Spain) or `"es-LA"` (Latin America)

**Mapping template** (in adapter):
```python
PLATFORM_MAP = {
    "DAZN ES": "DAZN",
    "Movistar+": "Movistar Plus+",
    "rtveplay": "RTVE Play",
    # Add as you discover new platform names
}
```

### 3. **Adapter Pattern (BaseSourceAdapter)**

All adapters inherit from `schedule/services/adapters.py:BaseSourceAdapter`:

```python
class MySourceAdapter(BaseSourceAdapter):
    """Adapter for [Source Name]."""

    SOURCE = "my_source"  # Unique identifier
    SPORT = "Football"     # or "F1", "MotoGP", etc.

    def fetch_events(self) -> list[dict]:
        """
        Fetch events and normalize to this schema:
        {
            "external_id": "unique_id_at_source",
            "sport": "Football",
            "competition": "Champions League",
            "home_team": "Real Madrid",
            "away_team": "FC Barcelona",
            "start_datetime": datetime,
            "platform": "DAZN",
            "language": "es-ES",
            "status": "scheduled",  # or "live", "finished"
            "broadcast_url": "https://..."  # optional
        }
        """
        # 1. Query the API or MCP
        # 2. Normalize team names
        # 3. Map platform names
        # 4. Return list of dicts
        pass
```

### 4. **Management Commands (Not Hardcoded Views)**

**Generate management commands, not controller logic**:

✅ **Good**: `python manage.py sync_football_events --source football-data.org`

❌ **Bad**: Hardcoding API calls in a view or signal

**Command template** (`schedule/management/commands/sync_<sport>.py`):
```python
from django.core.management.base import BaseCommand
from schedule.services.adapters import FootballDataAdapter
from schedule.models import Event, Broadcast

class Command(BaseCommand):
    help = "Sync football events from football-data.org"

    def handle(self, *args, **options):
        adapter = FootballDataAdapter()
        events = adapter.fetch_events()

        created = 0
        updated = 0

        for event_dict in events:
            obj, is_new = Event.objects.update_or_create(
                external_id=event_dict["external_id"],
                source=adapter.SOURCE,
                defaults={
                    "sport": event_dict["sport"],
                    "competition": event_dict["competition"],
                    "start_datetime": event_dict["start_datetime"],
                    # ...
                }
            )
            if is_new:
                created += 1
                # Create Broadcast records
            else:
                updated += 1

        self.stdout.write(f"Created: {created}, Updated: {updated}")
```

### 5. **Production Data Flow**

**In development** (interactive exploration):
1. Use MCPs directly via Claude Code to understand API schemas
2. Write and test adapters locally
3. Run `python manage.py import_<sport>` to populate DB

**In production** (serverless/Render):
1. **Avoid** real-time API calls on every HTTP request
2. **Use** scheduled syncs (management command + cron or Celery):
   - Render: Add a `cron-job.com` external service to call the endpoint
   - Or: Scheduled Celery task (requires worker dyno)
   - Or: Periodic `import_all_sports` on deployment build step
3. **Cache** in PostgreSQL (`Event` table)
4. **Free APIs** preferred for production:
   - **F1**: Jolpica (Ergast successor) or OpenF1 — no key required
   - **Football**: Football-Data.org free tier (25 requests/min)
   - **Basketball/Tennis/MotoGP**: TheSportsDB test key `3` is public
   - **Motorsports**: Static calendar dicts bypass rate limits

### 6. **JSON Fixtures & loaddata**

For repeatable demo data or testing:

```json
[
  {
    "model": "schedule.event",
    "pk": 1,
    "fields": {
      "external_id": "f1_2024_bahrain",
      "source": "jolpica_f1",
      "sport": "F1",
      "competition": "Formula 1 World Championship",
      "home_team": "Ferrari",
      "away_team": null,
      "start_datetime": "2024-03-02T13:00:00Z",
      "status": "scheduled"
    }
  }
]
```

Then: `python manage.py loaddata events.json`

---

## Naming Conventions

| Entity | Rule | Example |
|--------|------|---------|
| **Adapter class** | `{Source}Adapter` | `JolpicaF1Adapter`, `FootballDataAdapter` |
| **Management command** | `import_<sport>_<source>` or `sync_<sport>` | `import_f1_calendar`, `sync_football_events` |
| **Model external_id** | `{sport}_{competition}_{date}_{home_vs_away}` | `football_laliga_2024_12_01_realmadrid_vs_barcelona` |
| **Broadcast.platform** | Canonical form (see Platform Names above) | `DAZN`, `Movistar Plus+` |
| **Broadcast.language** | ISO 639-1 + region | `es-ES` (Spain), `es-LA` (Latin America), `pt-BR` (Brazil) |

---

## Checklist for New Data Source

When Claude Code writes a new adapter or command:

- [ ] Adapter inherits from `BaseSourceAdapter`
- [ ] `SOURCE`, `SPORT` attributes are defined
- [ ] `fetch_events()` returns normalized dict list
- [ ] Team/club names use official capitalization (preserve siglas)
- [ ] Platforms mapped via `PLATFORM_MAP` to canonical names
- [ ] Language codes are ISO 639-1 format
- [ ] Management command uses `update_or_create()` (not bulk_create)
- [ ] No API keys hardcoded (use `.env` via `os.getenv()`)
- [ ] Command tested locally: `python manage.py import_<name>`
- [ ] Writes docstring explaining data source, rate limits, free tier limits
- [ ] JSON fixture created if repeatable demo data is needed

---

## Example Workflow

**Task**: "Add Bundesliga support using Football-Data.org"

**Claude Code should**:
1. Read current adapters (`schedule/services/adapters.py`)
2. Check Football-Data schema via MCP or docs
3. Write `BundesligaAdapter(BaseSourceAdapter)`:
   - Normalize team names (e.g., `VfB Stuttgart` → keep as is)
   - Map platform to `DAZN` or `Eurosport Player`
   - Use `FOOTBALL_DATA_TOKEN` from `.env`
4. Create `schedule/management/commands/import_bundesliga.py`
5. Test: `python manage.py import_bundesliga`
6. Verify 3-5 events are in DB with correct platforms
7. Add fixture JSON for reproducible test data
8. Document rate limits and free tier constraints

---

## MCP Connection Notes

When using MCPs directly (not via adapters):
- **livescore**: Returns live match state; use for real-time status updates, not event discovery
- **sportsdata**: Rate-limited on free tier; cache responses aggressively
- **thesportsdb**: Test key `3` is public but rate-limited; upgrade only if paid Patreon tier
- **Jolpica F1**: No rate limit, 100% open; ideal for production use

Always **prefer free, open APIs** in production. MCPs are for exploration and adapter development.

---

## See Also

- `schedule/models.py` — Event, Broadcast, Sport, Platform models
- `schedule/services/adapters.py` — BaseSourceAdapter and existing adapters
- `schedule/management/commands/` — Existing import commands as templates
- `README.md` — API credentials and legal notes on DAZN/Movistar+ scraping
