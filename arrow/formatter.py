"""Provides the :class:`Arrow <arrow.formatter.DateTimeFormatter>` class, an improved formatter for datetimes."""

import re
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Final, Optional, Pattern, cast

from arrow import locales
from arrow.constants import DEFAULT_LOCALE

FORMAT_ATOM: Final[str] = "YYYY-MM-DD HH:mm:ssZZ"
FORMAT_COOKIE: Final[str] = "dddd, DD-MMM-YYYY HH:mm:ss ZZZ"
FORMAT_RFC822: Final[str] = "ddd, DD MMM YY HH:mm:ss Z"
FORMAT_RFC850: Final[str] = "dddd, DD-MMM-YY HH:mm:ss ZZZ"
FORMAT_RFC1036: Final[str] = "ddd, DD MMM YY HH:mm:ss Z"
FORMAT_RFC1123: Final[str] = "ddd, DD MMM YYYY HH:mm:ss Z"
FORMAT_RFC2822: Final[str] = FORMAT_RFC1123
FORMAT_RFC3339: Final[str] = FORMAT_ATOM
FORMAT_RFC3339_STRICT: Final[str] = "YYYY-MM-DDTHH:mm:ssZZ"
FORMAT_RSS: Final[str] = FORMAT_RFC1123
FORMAT_W3C: Final[str] = FORMAT_ATOM


class DateTimeFormatter:
    # This pattern matches characters enclosed in square brackets are matched as
    # an atomic group. For more info on atomic groups and how to they are
    # emulated in Python's re library, see https://stackoverflow.com/a/13577411/2701578

    _FORMAT_RE: Final[Pattern[str]] = re.compile(
        r"(\[(?:(?=(?P<literal>[^]]))(?P=literal))*\]|"
        + r"YYY?Y?|MM?M?M?|Do|DD?D?D?|d?dd?d?|"
        + r"HH?|hh?|mm?|ss?|SS?S?S?S?S?|ZZ?Z?|a|A|X|x|W)"
    )

    _SIMPLE_FORMATS: Final[
        Dict[str, Callable[["DateTimeFormatter", datetime], Optional[str]]]
    ] = {
        "YYYY": lambda f, dt: f.locale.year_full(dt.year),
        "YY": lambda f, dt: f.locale.year_abbreviation(dt.year),
        "MMMM": lambda f, dt: f.locale.month_name(dt.month),
        "MMM": lambda f, dt: f.locale.month_abbreviation(dt.month),
        "MM": lambda f, dt: f"{dt.month:02d}",
        "M": lambda f, dt: f"{dt.month}",
        "DDDD": lambda f, dt: f"{dt.timetuple().tm_yday:03d}",
        "DDD": lambda f, dt: f"{dt.timetuple().tm_yday}",
        "DD": lambda f, dt: f"{dt.day:02d}",
        "D": lambda f, dt: f"{dt.day}",
        "Do": lambda f, dt: f.locale.ordinal_number(dt.day),
        "dddd": lambda f, dt: f.locale.day_name(dt.isoweekday()),
        "ddd": lambda f, dt: f.locale.day_abbreviation(dt.isoweekday()),
        "d": lambda f, dt: f"{dt.isoweekday()}",
        "HH": lambda f, dt: f"{dt.hour:02d}",
        "H": lambda f, dt: f"{dt.hour}",
        "hh": lambda f, dt: f"{dt.hour if 0 < dt.hour < 13 else abs(dt.hour - 12):02d}",
        "h": lambda f, dt: f"{dt.hour if 0 < dt.hour < 13 else abs(dt.hour - 12)}",
        "mm": lambda f, dt: f"{dt.minute:02d}",
        "m": lambda f, dt: f"{dt.minute}",
        "ss": lambda f, dt: f"{dt.second:02d}",
        "s": lambda f, dt: f"{dt.second}",
        "SSSSSS": lambda f, dt: f"{dt.microsecond:06d}",
        "SSSSS": lambda f, dt: f"{dt.microsecond // 10:05d}",
        "SSSS": lambda f, dt: f"{dt.microsecond // 100:04d}",
        "SSS": lambda f, dt: f"{dt.microsecond // 1000:03d}",
        "SS": lambda f, dt: f"{dt.microsecond // 10000:02d}",
        "S": lambda f, dt: f"{dt.microsecond // 100000}",
        "X": lambda f, dt: f"{dt.timestamp()}",
        "x": lambda f, dt: f"{dt.timestamp() * 1_000_000:.0f}",
        "ZZZ": lambda f, dt: dt.tzname(),
    }

    locale: locales.Locale

    def __init__(self, locale: str = DEFAULT_LOCALE) -> None:
        self.locale = locales.get_locale(locale)

    def format(cls, dt: datetime, fmt: str) -> str:
        # FIXME: _format_token() is nullable
        return cls._FORMAT_RE.sub(
            lambda m: cast(str, cls._format_token(dt, m.group(0))), fmt
        )

    def _format_token(self, dt: datetime, token: Optional[str]) -> Optional[str]:
        if token and token.startswith("[") and token.endswith("]"):
            return token[1:-1]

        simple_format = self._SIMPLE_FORMATS.get(token or "")
        if simple_format is not None:
            return simple_format(self, dt)

        if token in ["ZZ", "Z"]:
            separator = ":" if token == "ZZ" else ""
            tz = timezone.utc if dt.tzinfo is None else dt.tzinfo
            # `dt` must be aware object. Otherwise, this line will raise AttributeError
            # https://github.com/arrow-py/arrow/pull/883#discussion_r529866834
            # datetime awareness: https://docs.python.org/3/library/datetime.html#aware-and-naive-objects
            total_minutes = int(cast(timedelta, tz.utcoffset(dt)).total_seconds() / 60)

            sign = "+" if total_minutes >= 0 else "-"
            total_minutes = abs(total_minutes)
            hour, minute = divmod(total_minutes, 60)

            return f"{sign}{hour:02d}{separator}{minute:02d}"

        if token in ("a", "A"):
            return self.locale.meridian(dt.hour, token)

        if token == "W":
            year, week, day = dt.isocalendar()
            return f"{year}-W{week:02d}-{day}"
