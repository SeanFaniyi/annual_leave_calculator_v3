# Annual Leave Calculator Design

## Purpose

Desktop application extending Moneysoft payroll functionality to calculate annual leave entitlement and accrual for UK employees.

The system stores the last 24 months of payroll history and calculates annual leave using statutory minimum entitlement rules.

---

# Core Principles

* Store facts, not calculations.
* Moneysoft remains the source of truth.
* Annual leave values are derived and never stored.
* Exceptional cases are handled through configuration rather than hardcoded logic.

---

# GUI Pages

## Page 1 - New Entry

Imports a new payroll month.

Workflow:

1. Select hourly.csv.
2. Select pay.csv.
3. Merge reports.
4. Preview data.
5. Insert into database.
6. Remove oldest month if database exceeds 24 months.

---

## Page 2 - Edit Database

Correct previously imported months.

Workflow:

1. Select month to replace.
2. Select corrected hourly.csv and pay.csv.
3. Delete old month.
4. Insert corrected month.

---

## Page 3 - Calculate YTD

Calculates:

* Annual entitlement
* Accrued entitlement
* Holiday used
* Remaining holiday

Supports export.

---

## Page 4 - FAQ / Tutorial

Contains documentation and user guidance.

---

## Page 5 - Tests

Runs known sample payroll data against expected results to verify the calculator remains accurate.

---

# Database

The database stores payroll history only.

## payroll_months

Represents one payroll run.

Columns:

* id
* year
* month
* imported_date

---

## payroll_records

Represents one employee within a payroll month.

Columns:

* id
* payroll_month_id
* employee_name
* total_hours
* total_pay
* holiday_hours
* holiday_pay

Relationship:

```text
payroll_months
        ↓
payroll_records
```

Only two tables are required.

No:

* staging tables
* snapshot tables
* employee tables
* rate tables

---

# Data Import

Inputs:

* hourly.csv
* pay.csv

Process:

```text
hourly.csv + pay.csv
          ↓
load_monthly_records()
          ↓
merged dataframe
          ↓
insert_month()
          ↓
SQLite
```

Moneysoft R1 and R2 rates are discarded after calculating total hours worked.

Rates are implementation details and are not stored.

---

# Configuration Workbook

File:

```text
staff-information.xlsx
```

Contains two worksheets.

---

## Employee Information

Stores:

* Employee name
* Effective date
* Join date
* Contract type
* Contract hours
* Carry over hours

History is preserved by adding rows rather than overwriting existing values.

Contract changes and carry-over changes create new rows.

---

## Special Case Hours

Stores temporary baseline hours.

Columns:

* Employee
* Start Date
* End Date
* Weekly Hours
* Reason

Examples:

* Maternity leave
* Long-term sickness
* Adoption leave
* Shared parental leave

This sheet allows exceptional cases to be handled without special calculator logic.

---

# Data Ownership

## Database

Stores facts:

* Hours worked
* Holiday taken
* Payroll history

## Workbook

Stores metadata:

* Contract history
* Carry over hours
* Special cases

## Holiday Calculator

Responsible for all calculations.

Nothing calculated by the engine is permanently stored.

---

# Future Utility

A utility page will allow administrators to calculate frozen weekly hours based on the previous 52 weeks.

The resulting value is entered manually into the Special Case Hours worksheet.

This avoids embedding maternity and sickness rules directly into the calculator.

---

# Goal

Maintain a simple architecture:

```text
Moneysoft
     ↓
CSV Reports
     ↓
SQLite Database
     ↓
Holiday Calculator
     ↓
User Interface
```

The system should be easy to understand, maintain and adapt to future legislation changes.
