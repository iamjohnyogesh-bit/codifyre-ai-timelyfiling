"""US federal holidays and the business-day calendar built on them."""

from __future__ import annotations

import datetime as dt
from typing import Dict, Iterable, Optional, Set

Date = dt.date


def nth_weekday(year: int, month: int, weekday: int, count: int) -> Date:
    """The `count`-th `weekday` (0=Monday) of a month; count=-1 means the last one."""

    if count > 0:
        first = Date(year, month, 1)
        offset = (weekday - first.weekday()) % 7
        return first + dt.timedelta(days=offset + 7 * (count - 1))
    if month == 12:
        last = Date(year, 12, 31)
    else:
        last = Date(year, month + 1, 1) - dt.timedelta(days=1)
    offset = (last.weekday() - weekday) % 7
    return last - dt.timedelta(days=offset)


def observed(day: Date) -> Date:
    """The weekday the federal government observes a holiday that lands on a weekend."""

    if day.weekday() == 5:
        return day - dt.timedelta(days=1)
    if day.weekday() == 6:
        return day + dt.timedelta(days=1)
    return day


def us_federal_holidays(year: int) -> Dict[Date, str]:
    """Every US federal holiday for one year, keyed by the day it is observed."""

    fixed = {
        Date(year, 1, 1): "New Year's Day",
        Date(year, 6, 19): "Juneteenth National Independence Day",
        Date(year, 7, 4): "Independence Day",
        Date(year, 11, 11): "Veterans Day",
        Date(year, 12, 25): "Christmas Day",
    }
    floating = {
        nth_weekday(year, 1, 0, 3): "Martin Luther King Jr. Day",
        nth_weekday(year, 2, 0, 3): "Washington's Birthday",
        nth_weekday(year, 5, 0, -1): "Memorial Day",
        nth_weekday(year, 9, 0, 1): "Labor Day",
        nth_weekday(year, 10, 0, 2): "Columbus Day",
        nth_weekday(year, 11, 3, 4): "Thanksgiving Day",
    }
    calendar: Dict[Date, str] = {}
    for day, name in list(fixed.items()) + list(floating.items()):
        when = observed(day)
        label = name if when == day else name + " (observed)"
        calendar[when] = label
    return calendar


def holiday_calendar(years: Iterable[int]) -> Dict[Date, str]:
    """Merge the federal holiday calendars for several years."""

    merged: Dict[Date, str] = {}
    for year in years:
        merged.update(us_federal_holidays(year))
    return merged


def is_business_day(day: Date, holidays: Optional[Dict[Date, str]] = None) -> bool:
    """Monday to Friday and not a holiday."""

    if day.weekday() >= 5:
        return False
    if holidays and day in holidays:
        return False
    return True
