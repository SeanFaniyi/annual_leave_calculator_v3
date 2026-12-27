# Development Roadmap

## Phase 1 - Database Foundation

### 1. Finalise SQLite schema

Implement:

* `payroll_months`
* `payroll_records`

Verify:

* Foreign keys
* Cascading deletes
* Unique month constraint

---

### 2. Complete file_loader.py

Ensure:

* User-supplied file paths are used.
* Columns are cleaned correctly.
* Hourly and pay reports merge successfully.
* Total hours and holiday hours are extracted correctly.

Goal:

```text
hourly.csv + pay.csv
        ↓
merged dataframe
```

---

### 3. Implement DataStore.insert_month()

Should:

1. Create a payroll month entry.
2. Loop through dataframe rows.
3. Insert employee records.
4. Commit changes.

Goal:

```text
DataFrame
      ↓
SQLite
```

---

### 4. Implement DataStore.delete_month()

Delete:

* Payroll month.
* All associated payroll records.

(using ON DELETE CASCADE)

---

### 5. Implement DataStore.replace_month()

Used by Page 2.

Process:

```text
Delete old month
        ↓
Insert corrected month
```

---

### 6. Implement DataStore.delete_oldest_month()

Used by Page 1.

When database exceeds 24 months:

```text
Delete oldest month
        ↓
Insert new month
```

---

# Phase 2 - GUI

### 7. Build Page 1 - New Entry

Features:

* Select hourly.csv
* Select pay.csv
* Select month/year
* Preview import
* Confirm

Workflow:

```text
CSV files
     ↓
DataFrame
     ↓
insert_month()
```

---

### 8. Build Page 2 - Edit Database

Features:

* Select month to replace
* Select corrected reports
* Confirm replacement

Workflow:

```text
delete_month()
       ↓
insert_month()
```

---

### 9. Build Page 4 - FAQ

Pure documentation page.

---

### 10. Build Page 5 - Tests

Uses known sample database and expected values.

Should provide:

```text
PASS
FAIL
```

for future regression testing.

---

# Phase 3 - Configuration Workbook

### 11. Design staff-information.xlsx

Worksheet:

#### Employee Information

Contains:

* Employee
* Effective Date
* Join Date
* Contract Type
* Contract Hours
* Carry Over

---

#### Special Case Hours

Contains:

* Employee
* Start Date
* End Date
* Weekly Hours
* Reason

---

### 12. Implement workbook loader

Load both sheets into memory.

---

# Phase 4 - Query Functions

### 13. Create database access functions

Examples:

```python
get_month()

get_employee_history()

get_last_52_weeks()

get_holiday_taken()

get_months()
```

These become the foundation of the calculator.

---

# Phase 5 - Holiday Calculator

Only begin once the database and workbook are complete.

Implement:

### Average weekly hours

### Contract history

### Carry over

### Accrued entitlement

### Remaining entitlement

### New starters

### Contracted employees

### Zero-hour employees

### Special case hours

---

# Phase 6 - Calculate YTD Page

Build export page.

Outputs:

* Annual entitlement
* Accrued hours
* Holiday taken
* Remaining hours

Export to Excel.

---

# Phase 7 - Utility Tools

### Frozen Hours Calculator

Given:

* Employee
* Date

Calculate:

```text
Previous 52-week average
```

Administrator manually enters the result into:

```text
Special Case Hours
```

sheet.

---

# Current Priority

## Work on these in order:

1. SQLite schema.
2. file_loader.py.
3. insert_month().
4. delete_month().
5. replace_month().
6. delete_oldest_month().
7. Page 1.
8. Page 2.

Ignore the Holiday Calculator until the data pipeline is complete.
