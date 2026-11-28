"""Helper functions used by the forms, models and views."""
from datetime import timedelta


def count_leave_days(from_date, to_date):
    """Return the number of leave days between two dates (both included).

    RULE: Sundays are NOT counted as leave days.
    """
    days = 0
    current = from_date
    while current <= to_date:
        if current.weekday() != 6:      # weekday(): Monday=0 ... Sunday=6
            days += 1
        current += timedelta(days=1)
    return days
