"""Translate the existing minute/hour/weekday settings into systemd calendars."""
import os
import re

# Check daily weather archives after the observed morning UTC publication
# window, with a second afternoon check for delayed files.
DEFAULT_SCHEDULES = {"pegelonline": "*/15 * *", "uba": "5/15 * *", "dwd": "30 11,15 *"}
DAYS = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")


def values(field, maximum):
    result = set()
    for part in field.split(','):
        bounds, separator, step = part.partition('/')
        stride = int(step) if separator else 1
        if stride <= 0:
            raise ValueError("schedule step must be positive")
        if bounds == '*':
            first, last = 0, maximum
        elif '-' in bounds:
            first, last = map(int, bounds.split('-'))
        else:
            first = int(bounds)
            last = maximum if separator else first
        if not 0 <= first <= last <= maximum:
            raise ValueError("schedule value outside range")
        result.update(range(first, last + 1, stride))
    return sorted(result)


def calendar(source):
    minute, hour, weekday = os.getenv(f"DROPLET_{source.upper()}_SCHEDULE", DEFAULT_SCHEDULES[source]).split()
    minutes = ','.join(f'{item:02}' for item in values(minute, 59))
    hours = ','.join(f'{item:02}' for item in values(hour, 23))
    weekday = re.sub(r'[A-Za-z]+', lambda match: str(DAYS.index(match[0].title())), weekday)
    weekdays = '' if weekday == '*' else ','.join(DAYS[item] for item in values(weekday, 6)) + ' '
    return f'{weekdays}*-*-* {hours}:{minutes}:00 Europe/Berlin'
