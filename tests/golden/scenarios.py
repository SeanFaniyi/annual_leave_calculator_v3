"""Small, explicit inputs for the golden calculation tests."""

from datetime import date


CURRENT_FY_START_YEAR = 2026
CURRENT_FY_START = date(2026, 4, 1)
CURRENT_FY_END = date(2027, 3, 31)
REFERENCE_FY_START = date(2025, 4, 1)
REFERENCE_FY_END = date(2026, 3, 31)


def employee(name, start_date, contracted_hours):
    return {
        "name": name,
        "start_date": start_date.isoformat(),
        "date_left": None,
        "contracted_weekly_hours": contracted_hours,
    }


def payroll_record(name, start, end, normal_hours, holiday_hours=0):
    days = (end - start).days + 1
    return {
        "name": name,
        "payroll_period_start": start,
        "payroll_period_end": end,
        "payroll_period_day_count": days,
        "normal_effective_hours": normal_hours,
        "estimated_holiday_hours": holiday_hours,
    }


def full_year_record(name, financial_year_start, hours, holiday_hours=0):
    end = date(financial_year_start.year + 1, 3, 31)
    return payroll_record(name, financial_year_start, end, hours, holiday_hours)
