from datetime import date, timedelta

import requests
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from .models import Competition, Event, Platform, Sport
from .utils import mark_competition_sections

SPANISH_MONTHS = {
    1: "enero",
    2: "febrero",
    3: "marzo",
    4: "abril",
    5: "mayo",
    6: "junio",
    7: "julio",
    8: "agosto",
    9: "septiembre",
    10: "octubre",
    11: "noviembre",
    12: "diciembre",
}
SPANISH_WEEKDAYS = (
    "lunes",
    "martes",
    "miércoles",
    "jueves",
    "viernes",
    "sábado",
    "domingo",
)
TAB_ALIASES = {
    "enlaces": "links",
    "resultados": "results",
    "links": "links",
    "results": "results",
}
SPORT_ALIASES = {
    "todos": "all",
    "all": "all",
    "futbol": "futbol",
    "football": "futbol",
    "motor": "motor",
    "motorsport": "motor",
    "baloncesto": "baloncesto",
    "basketball": "baloncesto",
    "tenis": "tenis",
    "tennis": "tenis",
    "invierno": "invierno",
    "winter": "invierno",
    "winter_sports": "invierno",
}
SPORT_PARAMS = {
    "all": "todos",
    "futbol": "futbol",
    "motor": "motor",
    "baloncesto": "baloncesto",
    "tenis": "tenis",
    "invierno": "invierno",
}


def resolve_view_mode(request):
    raw_tab = request.GET.get("tab") or request.GET.get("view_mode") or "links"
    return TAB_ALIASES.get(raw_tab.lower(), "links")


def resolve_sport_slug(request, sports):
    raw_sport = request.GET.get("sport", "all").lower()
    slug = SPORT_ALIASES.get(raw_sport, raw_sport)
    valid_slugs = {sport.slug for sport in sports}
    return slug if slug == "all" or slug in valid_slugs else "all"


def query_params_for(view_mode, sport_slug, platform_slug, competition_slug, date_param=""):
    params = {
        "tab": "enlaces" if view_mode == "links" else "resultados",
        "sport": SPORT_PARAMS.get(sport_slug, sport_slug),
        "platform": platform_slug,
        "competition": competition_slug,
    }
    if date_param:
        params["date"] = date_param
    return params


def date_group_label(group_date, today, prefix=None):
    if group_date == today:
        day_label = "HOY"
    elif group_date == today + timedelta(days=1):
        day_label = "MAÑANA"
    elif group_date == today - timedelta(days=1):
        day_label = "AYER"
    else:
        day_label = SPANISH_WEEKDAYS[group_date.weekday()].upper()
    label = f"{day_label} · {group_date.day} {SPANISH_MONTHS[group_date.month].upper()}"
    return f"{prefix} · {label}" if prefix else label


def group_events_by_date(events, today, prefix=None):
    by_date = {}
    for event in events:
        event_date = timezone.localtime(event.start_datetime).date()
        by_date.setdefault(event_date, []).append(event)
    for event_date in by_date:
        by_date[event_date].sort(key=lambda item: item.start_datetime)
    return [
        {
            "date": event_date,
            "label": date_group_label(event_date, today, prefix),
            "events": by_date[event_date],
        }
        for event_date in sorted(by_date)
    ]


def build_date_links(groups, today, selected_date=None):
    links = []
    seen = set()
    for group in sorted(groups, key=lambda item: item["date"]):
        group_date = group["date"]
        iso = group_date.isoformat()
        if iso in seen:
            continue
        seen.add(iso)
        if group_date == today:
            label = "Hoy"
        elif group_date == today + timedelta(days=1):
            label = "Mañana"
        elif group_date == today - timedelta(days=1):
            label = "Ayer"
        else:
            weekday = SPANISH_WEEKDAYS[group_date.weekday()][:3].capitalize()
            month = SPANISH_MONTHS[group_date.month][:3]
            label = f"{weekday} {group_date.day} {month}"
        links.append(
            {
                "iso": iso,
                "label": label,
                "full_label": date_group_label(group_date, today),
                "is_active": selected_date is not None and group_date == selected_date,
            }
        )
    return links


def resolve_selected_date(groups, today, raw_date, prefer_latest=False):
    available = sorted({group["date"] for group in groups})
    if raw_date:
        try:
            candidate = date.fromisoformat(raw_date)
        except ValueError:
            candidate = None
        if candidate in available:
            return candidate
    # In links view (prefer_latest=False): default to today if available, else first
    # In results view (prefer_latest=True): default to today if available, else latest
    if today in available:
        return today
    if not available:
        return None
    return available[-1] if prefer_latest else available[0]


def build_panel_hint(link_events, now):
    if not link_events:
        return None
    event = next((item for item in link_events if item.status == Event.STATUS_LIVE), None)
    if event is None:
        event = next(
            (
                item
                for item in link_events
                if item.status == Event.STATUS_SCHEDULED and item.start_datetime > now
            ),
            None,
        )
    if event is None:
        event = link_events[0]

    if event.status == Event.STATUS_LIVE:
        meta = "EN DIRECTO · pulsa para ver las emisiones"
    elif event.status == Event.STATUS_FINISHED:
        meta = "Último evento · pulsa para ver la repetición"
    else:
        minutes = max(0, int((event.start_datetime - now).total_seconds() // 60))
        meta = f"En {minutes} min" if minutes < 60 else f"En {minutes // 60} h {minutes % 60} min"
    return {"id": event.id, "title": event.title, "meta": meta}


def home(request):
    """
    Home page ("Split Screen & Multi-View" layout):
      - Left column: compact schedule (live / upcoming / on-demand).
      - Right column: fixed links panel showing direct links for each event.

    Business rules applied here (see Event.is_visible in models.py):
      1. Only events with at least one Spanish-language broadcast are listed.
      2. Future or live events -> always visible, with their scheduled time.
      3. Past events -> only visible if they have a replay/VOD AND occurred
         within the last Event.ARCHIVE_WINDOW_DAYS days.

    Available querystring filters:
      ?sport=<slug>     filters by sport (or "all").
      ?platform=<slug>  filters to events broadcast in Spanish on that
                        platform (or "all"). Only platforms that actually
                        have at least one Spanish broadcast are listed
                        to avoid empty options.
      ?competition=<slug> filters by competition (or "all"). Options are
                        limited to the selected sport so the filter only
                        shows competitions that actually have events.
    """
    sports = Sport.objects.all()
    platforms = (
        Platform.objects.filter(broadcasts__language__startswith="es").distinct().order_by("name")
    )

    view_mode = resolve_view_mode(request)
    if view_mode == "results":
        sports = sports.filter(category__in=[Sport.CATEGORY_FOOTBALL, Sport.CATEGORY_MOTORSPORT])

    selected_sport_slug = resolve_sport_slug(request, sports)
    selected_platform_slug = request.GET.get("platform", "all")
    selected_competition_slug = request.GET.get("competition", "all")
    tab_param = "enlaces" if view_mode == "links" else "resultados"
    sport_param = SPORT_PARAMS.get(selected_sport_slug, selected_sport_slug)
    for sport in sports:
        sport.query_slug = SPORT_PARAMS.get(sport.slug, sport.slug)

    competitions = Competition.objects.none()
    if selected_sport_slug != "all":
        competition_filters = {
            "sport__slug": selected_sport_slug,
            "events__broadcasts__language__startswith": "es",
        }
        if view_mode == "results":
            competition_filters["events__start_datetime__gte"] = timezone.now() - timedelta(days=14)
        else:
            competition_filters["events__start_datetime__lte"] = timezone.now() + timedelta(
                days=Event.UPCOMING_WINDOW_DAYS
            )
        competitions = Competition.objects.filter(**competition_filters).distinct().order_by("name")

    if view_mode == "results":
        from django.db.models import Q

        now_dt = timezone.now()
        LIVE_WINDOW = timezone.timedelta(hours=2, minutes=30)
        cutoff = now_dt - timezone.timedelta(days=14)

        condition = Q(competition__sport__category=Sport.CATEGORY_MOTORSPORT) | Q(
            competition__sport__category=Sport.CATEGORY_FOOTBALL, start_datetime__gte=cutoff
        )

        # Use start_datetime < now - LIVE_WINDOW to determine finished events
        # so results are always accurate without relying on the DB status field.
        qs = (
            Event.objects.select_related("competition", "competition__sport")
            .filter(start_datetime__lt=now_dt - LIVE_WINDOW)
            .filter(condition)
        )
        if selected_sport_slug != "all":
            qs = qs.filter(competition__sport__slug=selected_sport_slug)
        if selected_competition_slug != "all":
            qs = qs.filter(competition__slug=selected_competition_slug)

        all_results_events = list(qs.order_by("start_datetime"))
        today = timezone.localtime(now_dt).date()
        all_results_groups = group_events_by_date(all_results_events, today)
        selected_date_param = request.GET.get("date", "")
        selected_date = resolve_selected_date(
            all_results_groups, today, selected_date_param, prefer_latest=True
        )
        results_groups = [group for group in all_results_groups if group["date"] == selected_date]
        results_events = [event for group in results_groups for event in group["events"]]
        for group in results_groups:
            mark_competition_sections(group["events"])

        # Compute live_count so the bell badge is populated in results view too
        live_count = Event.objects.filter(status=Event.STATUS_LIVE).count()

        context = {
            "sports": sports,
            "platforms": platforms,
            "selected_sport_slug": selected_sport_slug,
            "selected_platform_slug": selected_platform_slug,
            "selected_competition_slug": selected_competition_slug,
            "competitions": competitions,
            "view_mode": view_mode,
            "tab_param": tab_param,
            "sport_param": sport_param,
            "results_events": results_events,
            "results_groups": results_groups,
            "date_links": build_date_links(all_results_groups, today, selected_date),
            "active_date": selected_date,
            "selected_date_param": selected_date_param,
            "live_count": live_count,
        }
        return render(request, "schedule/home.html", context)

    events_qs = (
        Event.objects.select_related("competition", "competition__sport")
        .prefetch_related("broadcasts__platform")
        .exclude(
            status=Event.STATUS_SCHEDULED,
            start_datetime__gt=(
                timezone.now() + timezone.timedelta(days=Event.UPCOMING_WINDOW_DAYS)
            ),
        )
    )
    if selected_sport_slug != "all":
        events_qs = events_qs.filter(competition__sport__slug=selected_sport_slug)
    if selected_competition_slug != "all":
        events_qs = events_qs.filter(competition__slug=selected_competition_slug)
    if selected_platform_slug != "all":
        events_qs = events_qs.filter(
            broadcasts__platform__slug=selected_platform_slug,
            broadcasts__language__startswith="es",
        ).distinct()

    now = timezone.now()
    LIVE_WINDOW = timezone.timedelta(hours=2, minutes=30)

    live, upcoming, past = [], [], []
    for event in events_qs:
        # Compute effective status dynamically from start_datetime so the
        # schedule is always accurate even without Huey running in production.
        if event.start_datetime <= now and event.start_datetime >= now - LIVE_WINDOW:
            effective_status = Event.STATUS_LIVE
        elif event.start_datetime < now - LIVE_WINDOW:
            effective_status = Event.STATUS_FINISHED
        else:
            effective_status = Event.STATUS_SCHEDULED

        # Temporarily override the DB value for this request
        event.status = effective_status

        if not event.is_visible:
            continue
        if effective_status == Event.STATUS_LIVE:
            live.append(event)
        elif effective_status == Event.STATUS_FINISHED:
            past.append(event)
        else:
            upcoming.append(event)

    upcoming.sort(key=lambda e: e.start_datetime)
    past.sort(key=lambda e: e.start_datetime, reverse=True)
    for events in (live, upcoming, past):
        mark_competition_sections(events)

    today = timezone.localtime(now).date()
    upcoming_groups = group_events_by_date(upcoming, today)
    past_groups = group_events_by_date(past, today, "A LA CARTA")
    all_groups = upcoming_groups + past_groups
    selected_date_param = request.GET.get("date", "")
    # In links view: prefer today if available in upcoming, else first upcoming date
    # This ensures we show the next upcoming event, not past events
    selected_date = resolve_selected_date(upcoming_groups, today, selected_date_param)

    # Featured strip (top banner): prioritises currently live events;
    # fills up with the nearest upcoming ones if there aren't enough.
    featured = []
    featured_ids = set()
    for event in live + upcoming:
        if event.id in featured_ids:
            continue
        featured.append(event)
        featured_ids.add(event.id)
        if len(featured) == 2:
            break

    # Links panel (right column): same order as the left-hand schedule
    # so that the "Get links" anchor always stays in view.
    link_events = live + upcoming + past

    platform_counts = {}
    for event in link_events:
        if timezone.localtime(event.start_datetime).date() != selected_date:
            continue
        for broadcast in event.broadcasts.all():
            if broadcast.language.startswith("es"):
                platform_counts[broadcast.platform_id] = (
                    platform_counts.get(broadcast.platform_id, 0) + 1
                )
    platform_filters = [
        {
            "platform": platform,
            "slug": platform.slug,
            "name": platform.name,
            "color": platform.color,
            "count": platform_counts.get(platform.id, 0),
            "is_free": not platform.requires_subscription,
        }
        for platform in platforms
    ]

    context = {
        "date_links": build_date_links(all_groups, today, selected_date),
        "active_date": selected_date,
        "selected_date_param": selected_date_param,
        "platform_filters": platform_filters,
        "panel_hint": build_panel_hint(link_events, now),
        "sports": sports,
        "platforms": platforms,
        "selected_sport_slug": selected_sport_slug,
        "selected_platform_slug": selected_platform_slug,
        "selected_competition_slug": selected_competition_slug,
        "competitions": competitions,
        "view_mode": view_mode,
        "tab_param": tab_param,
        "sport_param": sport_param,
        "live_events": live,
        "upcoming_events": upcoming,
        "upcoming_groups": upcoming_groups,
        "past_events": past,
        "past_groups": past_groups,
        "live_count": len(live),
        "featured_events": featured,
        "link_events": link_events,
        "archive_window_days": Event.ARCHIVE_WINDOW_DAYS,
    }
    return render(request, "schedule/home.html", context)


def event_details(request, event_id):
    """
    Shows detailed API data for an event when clicking VER DETALLES COMPLETOS.
    Currently supports api_football and jolpica_f1.
    """
    event = get_object_or_404(Event.objects.select_related("competition"), pk=event_id)
    api_data = None

    if event.competition.source == "api_football" and event.external_id:
        api_key = settings.API_FOOTBALL_KEY
        if api_key:
            headers = {"x-apisports-key": api_key}
            params = {"id": event.external_id}
            try:
                response = requests.get(
                    "https://v3.football.api-sports.io/fixtures",
                    headers=headers,
                    params=params,
                    timeout=10,
                )
                if response.status_code == 200:
                    resp_json = response.json()
                    data = resp_json.get("response", [])
                    if data:
                        api_data = data[0]
            except Exception:
                pass

    elif event.competition.source == "jolpica_f1" and event.external_id:
        # e.g. external_id = "f1-2026-8-race"
        parts = event.external_id.split("-")
        if len(parts) >= 3:
            season = parts[1]
            round_val = parts[2]
            try:
                # the user specifically asked for API data, Jolpica's result endpoint for a specific round is:
                url = f"https://api.jolpi.ca/ergast/f1/{season}/{round_val}/results.json"
                res = requests.get(url, timeout=10)
                if res.status_code == 200:
                    res_json = res.json()
                    races = res_json.get("MRData", {}).get("RaceTable", {}).get("Races", [])
                    if races:
                        api_data = races[0]
            except Exception:
                pass

    context = {
        "event": event,
        "api_data": api_data,
    }
    return render(request, "schedule/event_details.html", context)


@require_GET
def events_api(request):
    """
    JSON endpoint for the Android WebView/mobile wrapper.
    Returns the same visible events the web UI exposes, but in an app-friendly
    structure so a native client can consume them without parsing HTML.
    """
    now = timezone.now()
    LIVE_WINDOW = timezone.timedelta(hours=2, minutes=30)

    event_list = []
    for event in (
        Event.objects.select_related("competition", "competition__sport")
        .prefetch_related("broadcasts__platform")
        .order_by("start_datetime")
    ):
        if event.start_datetime <= now and event.start_datetime >= now - LIVE_WINDOW:
            effective_status = Event.STATUS_LIVE
        elif event.start_datetime < now - LIVE_WINDOW:
            effective_status = Event.STATUS_FINISHED
        else:
            effective_status = Event.STATUS_SCHEDULED

        event.status = effective_status
        if not event.is_visible:
            continue

        broadcasts = [
            {
                "id": broadcast.id,
                "platform": broadcast.platform.name,
                "language": broadcast.language,
                "event_url": broadcast.event_url,
                "vod_url": broadcast.vod_url,
                "is_latam": broadcast.is_latam,
            }
            for broadcast in event.broadcasts.all()
            if broadcast.language.startswith("es")
        ]
        if not broadcasts:
            continue

        event_list.append(
            {
                "id": event.id,
                "title": event.title,
                "competition": event.competition.name,
                "sport": event.competition.sport.name,
                "sport_icon": event.competition.sport.icon,
                "start_datetime": event.start_datetime.isoformat(),
                "status": effective_status,
                "broadcasts": broadcasts,
                "participant_home": event.participant_home,
                "participant_away": event.participant_away,
                "score_home": event.score_home,
                "score_away": event.score_away,
            }
        )

    return JsonResponse({"count": len(event_list), "events": event_list})


def live_status_api(request):
    """
    Lightweight JSON endpoint used by the front-end bell dropdown.
    Returns live_count and a list of events currently live so the badge
    and the popover can be updated via AJAX polling every 60 seconds.
    """
    now = timezone.now()
    LIVE_WINDOW = timezone.timedelta(hours=2, minutes=30)
    live_events = Event.objects.select_related("competition", "competition__sport").filter(
        start_datetime__lte=now,
        start_datetime__gte=now - LIVE_WINDOW,
    )
    data = {
        "live_count": live_events.count(),
        "events": [
            {
                "id": e.id,
                "title": e.title,
                "competition": e.competition.name,
                "sport_icon": e.competition.sport.icon,
                "start_datetime": e.start_datetime.isoformat(),
            }
            for e in live_events
        ],
    }
    return JsonResponse(data)


# ===========================================================================
# REST API — consumed by the Flutter mobile app
# ===========================================================================
# All endpoints are read-only and require no authentication.
# Business rules (is_visible, dynamic status, 14-day archive window) are
# applied here exactly as they are in the home() web view.
# ===========================================================================

from rest_framework.response import Response  # noqa: E402
from rest_framework.views import APIView  # noqa: E402

from .serializers import EventSerializer, SportSerializer  # noqa: E402


class SportListAPIView(APIView):
    """
    GET /api/v1/sports/

    Returns all sports with their emoji icon and slug.
    Used to populate the sport-filter picker in the mobile app.
    """

    def get(self, request):
        from .models import Sport

        sports = Sport.objects.all()
        serializer = SportSerializer(sports, many=True)
        return Response(serializer.data)


class EventListAPIView(APIView):
    """
    GET /api/v1/events/

    Returns events grouped into three sections:
      - live      → events happening right now
      - upcoming  → scheduled events (up to UPCOMING_WINDOW_DAYS ahead)
      - on_demand → finished events within the ARCHIVE_WINDOW_DAYS window

    Optional query params:
      ?sport=<slug>     filter by sport slug (or omit / "all" for all sports)
      ?platform=<slug>  filter to events broadcast on that platform in Spanish
    """

    def get(self, request):
        selected_sport_slug = request.GET.get("sport", "all")
        selected_platform_slug = request.GET.get("platform", "all")

        events_qs = (
            Event.objects.select_related("competition", "competition__sport")
            .prefetch_related("broadcasts__platform")
            .exclude(
                status=Event.STATUS_SCHEDULED,
                start_datetime__gt=(
                    timezone.now() + timezone.timedelta(days=Event.UPCOMING_WINDOW_DAYS)
                ),
            )
        )

        if selected_sport_slug not in ("all", ""):
            events_qs = events_qs.filter(competition__sport__slug=selected_sport_slug)
        if selected_platform_slug not in ("all", ""):
            events_qs = events_qs.filter(
                broadcasts__platform__slug=selected_platform_slug,
                broadcasts__language__startswith="es",
            ).distinct()

        now = timezone.now()
        LIVE_WINDOW = timezone.timedelta(hours=2, minutes=30)

        live, upcoming, past = [], [], []
        for event in events_qs:
            # Dynamic status computation — identical to home() web view.
            if event.start_datetime <= now and event.start_datetime >= now - LIVE_WINDOW:
                effective_status = Event.STATUS_LIVE
            elif event.start_datetime < now - LIVE_WINDOW:
                effective_status = Event.STATUS_FINISHED
            else:
                effective_status = Event.STATUS_SCHEDULED

            event.status = effective_status
            # Attach as a regular attribute so EventSerializer can read it.
            event.effective_status = effective_status

            if not event.is_visible:
                continue

            if effective_status == Event.STATUS_LIVE:
                live.append(event)
            elif effective_status == Event.STATUS_FINISHED:
                past.append(event)
            else:
                upcoming.append(event)

        upcoming.sort(key=lambda e: e.start_datetime)
        past.sort(key=lambda e: e.start_datetime, reverse=True)

        data = {
            "live": EventSerializer(live, many=True).data,
            "upcoming": EventSerializer(upcoming, many=True).data,
            "on_demand": EventSerializer(past, many=True).data,
            "live_count": len(live),
            "generated_at": now,
        }
        return Response(data)


class EventDetailAPIView(APIView):
    """
    GET /api/v1/events/<id>/

    Returns full detail for a single event including all broadcasts.
    Used by the EventDetailScreen in Flutter.
    """

    def get(self, request, event_id):
        from django.shortcuts import get_object_or_404

        event = get_object_or_404(
            Event.objects.select_related("competition", "competition__sport").prefetch_related(
                "broadcasts__platform"
            ),
            pk=event_id,
        )
        now = timezone.now()
        LIVE_WINDOW = timezone.timedelta(hours=2, minutes=30)

        if event.start_datetime <= now and event.start_datetime >= now - LIVE_WINDOW:
            event.effective_status = Event.STATUS_LIVE
        elif event.start_datetime < now - LIVE_WINDOW:
            event.effective_status = Event.STATUS_FINISHED
        else:
            event.effective_status = Event.STATUS_SCHEDULED
        event.status = event.effective_status

        serializer = EventSerializer(event)
        return Response(serializer.data)
