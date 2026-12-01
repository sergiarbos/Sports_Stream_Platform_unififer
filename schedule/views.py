from datetime import date, timedelta

import requests
from django.conf import settings
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from .models import Competition, Event, Platform, Sport
from .utils import display_round, mark_competition_sections, now_label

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
            "is_today": event_date == today,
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
            label = "HOY"
        elif group_date == today + timedelta(days=1):
            label = "MAÑANA"
        elif group_date == today - timedelta(days=1):
            label = "AYER"
        else:
            weekday = SPANISH_WEEKDAYS[group_date.weekday()][:3].upper()
            month = SPANISH_MONTHS[group_date.month][:3].upper()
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


def resolve_selected_date(groups, today, raw_date, prefer_latest=False, prefer_future=False):
    available = sorted({group["date"] for group in groups})
    if raw_date:
        try:
            candidate = date.fromisoformat(raw_date)
        except ValueError:
            candidate = None
        if candidate in available:
            return candidate
    if today in available:
        return today
    if not available:
        return None
    if prefer_latest:
        return available[-1]
    if prefer_future:
        upcoming_dates = [group_date for group_date in available if group_date >= today]
        if upcoming_dates:
            return upcoming_dates[0]
        return available[-1]
    return available[0]


CANONICAL_SPORT_SLUGS = {"futbol", "baloncesto", "motor", "tenis", "invierno"}
SPORT_CATEGORIES = {
    Sport.CATEGORY_FOOTBALL,
    Sport.CATEGORY_BASKETBALL,
    Sport.CATEGORY_MOTORSPORT,
    Sport.CATEGORY_TENNIS,
    Sport.CATEGORY_WINTER,
}


def canonical_sports(categories=None):
    """One sport per category, preferring the canonical seeded record."""
    allowed = categories or SPORT_CATEGORIES
    grouped = {}
    for sport in Sport.objects.order_by("order", "name"):
        if sport.category not in allowed:
            continue
        if str(sport.name).strip().lower() in {"unknown", "desconocido"}:
            continue
        existing = grouped.get(sport.category)
        if existing is None or (
            sport.slug in CANONICAL_SPORT_SLUGS and existing.slug not in CANONICAL_SPORT_SLUGS
        ):
            grouped[sport.category] = sport
    return sorted(grouped.values(), key=lambda item: (item.order, item.name))


def apply_sport_filter(queryset, sport):
    if sport is None:
        return queryset
    if sport.category:
        return queryset.filter(competition__sport__category=sport.category)
    return queryset.filter(competition__sport__slug=sport.slug)


def unique_competitions(queryset):
    seen = set()
    competitions = []
    for competition in queryset:
        key = competition.slug or competition.name.lower()
        if key in seen:
            continue
        seen.add(key)
        competitions.append(competition)
    return competitions


def annotate_platform_counts(platforms, events):
    counts = {}
    for event in events:
        for broadcast in event.broadcasts.all():
            if broadcast.language.startswith("es"):
                counts[broadcast.platform_id] = counts.get(broadcast.platform_id, 0) + 1
    for platform in platforms:
        platform.broadcast_count = counts.get(platform.id, 0)
    return platforms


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
    """
    now = timezone.now()
    today = timezone.localtime(now).date()
    LIVE_WINDOW = timedelta(hours=2, minutes=30)

    view_mode = request.GET.get("view_mode", "links")
    if view_mode not in ("links", "results"):
        view_mode = "links"

    selected_sport_slug = request.GET.get("sport", "all")
    selected_platform_slug = request.GET.get("platform", "all")
    selected_competition_slug = request.GET.get("competition", "all")
    selected_date_param = request.GET.get("date", "")
    live_filter = request.GET.get("live") in ("1", "true", "on")
    following_filter = request.GET.get("following") in ("1", "true", "on")

    result_categories = {Sport.CATEGORY_FOOTBALL, Sport.CATEGORY_MOTORSPORT}
    sports = canonical_sports(result_categories if view_mode == "results" else None)
    selected_sport = next((item for item in sports if item.slug == selected_sport_slug), None)
    if selected_sport is None and selected_sport_slug not in ("all", ""):
        selected_sport = Sport.objects.filter(slug=selected_sport_slug).first()

    # Build competition filter options for the selected sport
    competitions = []
    if selected_sport is not None:
        competitions = unique_competitions(
            Competition.objects.filter(
                sport__category=selected_sport.category,
                events__broadcasts__language__startswith="es",
            )
            .distinct()
            .order_by("name")
        )

    platforms = []
    if view_mode != "results":
        platforms = list(
            Platform.objects.filter(broadcasts__language__startswith="es")
            .distinct()
            .order_by("name")
        )

    global_live_count = Event.objects.filter(
        start_datetime__lte=now, start_datetime__gte=now - LIVE_WINDOW
    ).count()

    if view_mode == "results":
        cutoff = now - timedelta(days=Event.ARCHIVE_WINDOW_DAYS)
        condition = Q(competition__sport__category=Sport.CATEGORY_MOTORSPORT) | Q(
            competition__sport__category=Sport.CATEGORY_FOOTBALL,
            start_datetime__gte=cutoff,
        )

        qs = (
            Event.objects.select_related("competition", "competition__sport")
            .filter(start_datetime__lt=now - LIVE_WINDOW)
            .filter(condition)
            .exclude(competition__sport__category="")
            .exclude(title__icontains="Free Practice")
            .exclude(title__icontains="Qualifying")
            .exclude(title__icontains="Sprint Qualifying")
        )
        qs = apply_sport_filter(qs, selected_sport)
        if selected_competition_slug not in ("all", ""):
            qs = qs.filter(competition__slug=selected_competition_slug)

        results_events = list(qs.order_by("-start_datetime"))
        for event in results_events:
            event.round_display = display_round(event.round_name)

        # Build date links from every result, then filter and regroup so the
        # selected pill always matches the rows rendered below it.
        pool_groups = group_events_by_date(results_events, today)
        selected_date = resolve_selected_date(
            pool_groups, today, selected_date_param, prefer_latest=True
        )
        date_links = build_date_links(pool_groups, today, selected_date)

        if selected_date:
            results_events = [
                event
                for event in results_events
                if timezone.localtime(event.start_datetime).date() == selected_date
            ]
        results_groups = group_events_by_date(results_events, today)
        for group in results_groups:
            mark_competition_sections(group["events"])

        context = {
            "sports": sports,
            "platforms": platforms,
            "competitions": competitions,
            "selected_sport_slug": selected_sport_slug,
            "selected_platform_slug": selected_platform_slug,
            "selected_competition_slug": selected_competition_slug,
            "view_mode": view_mode,
            "results_events": results_events,
            "results_groups": results_groups,
            "date_links": date_links,
            "active_date": selected_date,
            "selected_date_param": selected_date_param,
            "live_count": global_live_count,
            "current_time_label": now_label(),
        }
        return render(request, "schedule/home.html", context)

    events_qs = (
        Event.objects.select_related("competition", "competition__sport")
        .prefetch_related("broadcasts__platform")
        .exclude(competition__sport__category="")
        .exclude(
            status=Event.STATUS_SCHEDULED,
            start_datetime__gt=now + timedelta(days=Event.UPCOMING_WINDOW_DAYS),
        )
    )
    events_qs = apply_sport_filter(events_qs, selected_sport)
    if selected_competition_slug not in ("all", ""):
        events_qs = events_qs.filter(competition__slug=selected_competition_slug)

    visible_events = []
    for event in events_qs:
        # Compute effective status dynamically from start_datetime so the
        # schedule is always accurate even without Huey running in production.
        if event.start_datetime <= now and event.start_datetime >= now - LIVE_WINDOW:
            effective_status = Event.STATUS_LIVE
        elif event.start_datetime < now - LIVE_WINDOW:
            effective_status = Event.STATUS_FINISHED
        else:
            effective_status = Event.STATUS_SCHEDULED

        event.status = effective_status
        event.round_display = display_round(event.round_name)

        if not event.is_visible:
            continue
        visible_events.append(event)

    platforms = annotate_platform_counts(platforms, visible_events)

    if selected_platform_slug not in ("all", ""):
        visible_events = [
            event
            for event in visible_events
            if any(
                broadcast.platform.slug == selected_platform_slug
                and broadcast.language.startswith("es")
                for broadcast in event.broadcasts.all()
            )
        ]

    if following_filter:
        visible_events = []

    live, upcoming, past = [], [], []
    for event in visible_events:
        event.is_favorite = False
        if event.status == Event.STATUS_LIVE:
            live.append(event)
        elif event.status == Event.STATUS_FINISHED:
            past.append(event)
        else:
            upcoming.append(event)

    upcoming.sort(key=lambda event: event.start_datetime)
    past.sort(key=lambda event: event.start_datetime, reverse=True)

    live_pill_count = len(live)
    featured_pool = upcoming + live

    if live_filter:
        upcoming = []
        past = []
        selected_date = today
        date_links = []
        upcoming_groups = []
        past_groups = []
    else:
        # Build the date carousel from every visible event, then filter the
        # lists and regroup so the active pill always matches the rows shown.
        pool_groups = group_events_by_date(live + upcoming + past, today)
        selected_date = resolve_selected_date(
            pool_groups, today, selected_date_param, prefer_future=True
        )

        # Deep links can carry ?event=event-<id> without a date: jump to the
        # date that contains that event so its detail card is rendered.
        event_param = request.GET.get("event", "")
        if not selected_date_param and event_param.startswith("event-"):
            raw_event_id = event_param[6:]
            if raw_event_id.isdigit():
                target_start = (
                    Event.objects.filter(pk=int(raw_event_id))
                    .values_list("start_datetime", flat=True)
                    .first()
                )
                if target_start:
                    target_date = timezone.localtime(target_start).date()
                    if target_date in {group["date"] for group in pool_groups}:
                        selected_date = target_date

        date_links = build_date_links(pool_groups, today, selected_date)

        if selected_date:
            live = [
                event
                for event in live
                if timezone.localtime(event.start_datetime).date() == selected_date
            ]
            upcoming = [
                event
                for event in upcoming
                if timezone.localtime(event.start_datetime).date() == selected_date
            ]
            past = [
                event
                for event in past
                if timezone.localtime(event.start_datetime).date() == selected_date
            ]

        upcoming_groups = group_events_by_date(upcoming, today)
        past_groups = group_events_by_date(past, today)

    for group in upcoming_groups + past_groups:
        mark_competition_sections(group["events"])
    for event in live:
        event.is_competition_start = False

    # Featured strip: upcoming first so it can read as "PRÓXIMAMENTE",
    # falling back to live events when there is nothing scheduled.
    featured = featured_pool[:2]

    # Links panel (right column): same order as the left-hand schedule
    # so that the "Get links" anchor always stays in view.
    link_events = live + upcoming + past

    context = {
        "sports": sports,
        "platforms": platforms,
        "competitions": competitions,
        "selected_sport_slug": selected_sport_slug,
        "selected_platform_slug": selected_platform_slug,
        "selected_competition_slug": selected_competition_slug,
        "view_mode": view_mode,
        "live_events": live,
        "upcoming_events": upcoming,
        "past_events": past,
        "upcoming_groups": upcoming_groups,
        "past_groups": past_groups,
        "live_count": global_live_count,
        "live_pill_count": live_pill_count,
        "following_count": 0,
        "live_filter_active": live_filter,
        "following_active": following_filter,
        "featured_events": featured,
        "link_events": link_events,
        "archive_window_days": Event.ARCHIVE_WINDOW_DAYS,
        "date_links": date_links,
        "active_date": selected_date,
        "selected_date_param": selected_date_param,
        "current_time_label": now_label(),
        "show_now_divider": selected_date == today and bool(upcoming) and not live_filter,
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
