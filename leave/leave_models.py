from dataclasses import dataclass


@dataclass
class AuditRecord:

    payroll_month: str

    effective_hours: float

    included: bool

    reason: str


@dataclass
class LeaveSnapshot:

    employee_name: str

    snapshot_date: str

    average_weekly_hours: float

    entitlement_hours: float

    carry_over_hours: float

    total_available_hours: float


@dataclass
class EmployeeSummary:

    employee_name: str

    months_required: int

    months_found: int

    excluded_months: int

    total_effective_hours: float

    average_monthly_hours: float

    average_weekly_hours: float

    entitlement_hours: float

    carry_over_hours: float

    total_available_hours: float

    calculation_mode: str

    warning: str