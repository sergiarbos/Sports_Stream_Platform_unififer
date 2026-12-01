from django import template

from schedule.utils import (
    broadcast_meta as broadcast_meta_util,
)
from schedule.utils import (
    competition_flag,
    short_team_name,
    team_colors,
    team_initials,
)
from schedule.utils import (
    display_round as display_round_util,
)
from schedule.utils import (
    favorite_key as favorite_key_util,
)
from schedule.utils import (
    favorite_keys as favorite_keys_util,
)
from schedule.utils import (
    featured_date_label as featured_date_label_util,
)
from schedule.utils import (
    language_label as language_label_util,
)
from schedule.utils import (
    live_minute as live_minute_util,
)
from schedule.utils import (
    live_progress as live_progress_util,
)
from schedule.utils import (
    local_timezone_label as local_timezone_label_util,
)
from schedule.utils import (
    now_label as now_label_util,
)
from schedule.utils import (
    platform_code as platform_code_util,
)
from schedule.utils import (
    result_detail as result_detail_util,
)
from schedule.utils import (
    result_note as result_note_util,
)
from schedule.utils import (
    session_label as session_label_util,
)
from schedule.utils import (
    url_domain as url_domain_util,
)

register = template.Library()


@register.filter
def team_short(name):
    """Short, widely used club name (full name is kept in the title tooltip)."""
    return short_team_name(name)


@register.filter
def team_code(name):
    return team_initials(name)


@register.filter
def team_gradient(name):
    """CSS custom properties with the club's two main colours."""
    return team_colors(name)


@register.filter
def comp_flag(competition):
    return competition_flag(competition)


@register.filter
def platform_code(platform):
    return platform_code_util(platform)


@register.filter
def broadcast_meta(broadcast):
    return broadcast_meta_util(broadcast)


@register.filter
def live_minute(event):
    return live_minute_util(event)


@register.filter
def result_detail(event):
    return result_detail_util(event)


@register.filter
def es_broadcasts(event):
    broadcasts = event.broadcasts.all()
    return [broadcast for broadcast in broadcasts if broadcast.language.startswith("es")][:2]


@register.filter
def panel_broadcasts(event):
    """Spanish broadcasts ordered free-to-air first, then by platform name."""
    broadcasts = [
        broadcast for broadcast in event.broadcasts.all() if broadcast.language.startswith("es")
    ]
    return sorted(
        broadcasts,
        key=lambda broadcast: (
            bool(broadcast.platform.requires_subscription),
            broadcast.platform.name.lower(),
        ),
    )


@register.filter
def display_round(value):
    return display_round_util(value)


@register.filter
def language_label(broadcast):
    return language_label_util(broadcast)


@register.filter
def url_domain(url):
    return url_domain_util(url)


@register.filter
def live_progress(event):
    return live_progress_util(event)


@register.simple_tag
def now_label():
    return now_label_util()


@register.filter
def session_label(event):
    return session_label_util(event)


@register.filter
def result_note(event):
    return result_note_util(event)


@register.simple_tag
def local_timezone_label():
    return local_timezone_label_util()


@register.filter
def favorite_key(value):
    return favorite_key_util(value)


@register.filter
def favorite_keys(event):
    return favorite_keys_util(event)


@register.filter
def featured_date(event):
    return featured_date_label_util(event)
