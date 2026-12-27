from pathlib import Path
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import math
import shutil
import pandas as pd
from openpyxl import load_workbook, Workbook
from openpyxl.styles import Font, PatternFill, Alignment

BASE_DIR = Path(__file__).resolve().parent
STAFF_FILE = BASE_DIR / 'test_staff_info.xlsx'
MASTER_FILE = BASE_DIR / 'master_dataset.xlsx'
HOURLY_TEMPLATE = BASE_DIR / 'blank_hour.xlsx'
PAY_TEMPLATE = BASE_DIR / 'blank_pay.xlsx'
OUTPUT_DIR = BASE_DIR / 'generated'
EXPECTED_FILE = BASE_DIR / 'expected_results.xlsx'

CUTOFFS = {
    'Apr-2025': date(2025,4,25), 'May-2025': date(2025,5,30),
    'Jun-2025': date(2025,6,27), 'Jul-2025': date(2025,7,25),
    'Aug-2025': date(2025,8,29), 'Sep-2025': date(2025,9,26),
    'Oct-2025': date(2025,10,31), 'Nov-2025': date(2025,11,28),
    'Dec-2025': date(2025,12,26), 'Jan-2026': date(2026,1,30),
    'Feb-2026': date(2026,2,27), 'Mar-2026': date(2026,3,27),
}


def money(v):
    return float(Decimal(str(v)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def payroll_periods():
    result = {}
    previous = None
    for month, end in CUTOFFS.items():
        start = end - timedelta(days=29) if previous is None else previous + timedelta(days=1)
        result[month] = (start, end)
        previous = end
    return result


def load_staff():
    ws = load_workbook(STAFF_FILE, data_only=True)['Employee Information']
    staff = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row[0]:
            continue
        rates = []
        for i in range(3):
            d, r = row[4 + i*2], row[5 + i*2]
            if d is not None and r is not None:
                rates.append((pd.to_datetime(d).date(), float(r)))
        rates.sort()
        staff[str(row[0]).strip()] = {
            'join': pd.to_datetime(row[1]).date(),
            'weekly': float(row[2] or 0),
            'carry': float(row[3] or 0),
            'rates': rates,
        }
    return staff


def rate_segments(info, start, end):
    effective_start = max(start, info['join'])
    if effective_start > end:
        return []
    rates = info['rates']
    if not rates:
        return [(effective_start, end, 0.0)]
    segments = []
    for i, (rate_start, rate) in enumerate(rates):
        rate_end = rates[i+1][0] - timedelta(days=1) if i+1 < len(rates) else end
        s = max(effective_start, rate_start)
        e = min(end, rate_end)
        if s <= e:
            segments.append((s, e, rate))
    return segments


def weighted_rate(info, start, end):
    segs = rate_segments(info, start, end)
    total_days = (end - max(start, info['join'])).days + 1
    if total_days <= 0:
        return 0.0
    return sum(((e-s).days+1) * r for s,e,r in segs) / total_days


def split_hours(total_hours, segments):
    if not segments:
        return []
    days = [((e-s).days+1) for s,e,_ in segments]
    total_days = sum(days)
    raw = [total_hours * d / total_days for d in days]
    rounded = [round(x, 6) for x in raw]
    # Preserve exact total after 6-decimal allocation.
    rounded[-1] += total_hours - sum(rounded)
    return rounded


def active_employee_names(staff, start, end):
    return [name for name, info in staff.items() if info['join'] <= end]


def build_scenario(master_df, staff, periods):
    rows = []
    for month, group in master_df.groupby('Payroll Month', sort=False):
        if month not in periods:
            raise ValueError(f'Unknown month: {month}')
        start, end = periods[month]
        for rec in group.to_dict('records'):
            name = str(rec['Employee']).strip()
            if name not in staff:
                raise ValueError(f'{month}: {name} is not in test_staff_info.xlsx')
            rows.append({
                'Payroll Month': month,
                'Employee': name,
                'Effective Hours': float(rec['Effective Hours']),
                'Holiday Hours': float(rec['Holiday Hours']),
                'Payroll Hours Override': float(rec['Payroll Hours Override']),
            })
    # Validate population: payroll can contain a configured employee only; no unknowns.
    df = pd.DataFrame(rows)
    return df


def build_hour_row(rec, info, start, end):
    effective = rec['Effective Hours']
    holiday = rec['Holiday Hours']
    segs = rate_segments(info, start, end)
    hour_parts = split_hours(effective, segs)
    holiday_parts = split_hours(holiday, segs)
    pay_parts = [money(h*r) for h, (_,_,r) in zip(hour_parts, segs)]
    holiday_pay_parts = [money(h*r) for h, (_,_,r) in zip(holiday_parts, segs)]
    normal_pay = money(sum(pay_parts))
    holiday_pay = money(sum(holiday_pay_parts))
    total_pay = money(normal_pay + holiday_pay)

    row = [''] * 21
    row[0] = rec['Employee']
    row[1] = rec['Payroll Hours Override']
    row[2] = normal_pay
    # R1 bucket is the first actual rate segment; R2 is the second, etc.
    if len(segs) >= 1:
        row[3] = segs[0][2]; row[4] = hour_parts[0]; row[5] = pay_parts[0]
        row[6] = segs[0][2]; row[7] = holiday_parts[0]; row[8] = holiday_pay_parts[0]
    if len(segs) >= 2:
        row[9] = segs[1][2]; row[10] = hour_parts[1]; row[11] = pay_parts[1]
    if len(segs) >= 3:
        row[18] = segs[2][2]; row[19] = hour_parts[2]; row[20] = pay_parts[2]
    return row, {
        'normal_pay': normal_pay,
        'holiday_pay': holiday_pay,
        'total_payments': total_pay,
        'weighted_rate_exact': weighted_rate(info, start, end),
        'rate_segments': '; '.join(f'{s.isoformat()} to {e.isoformat()} @ £{r:.2f}' for s,e,r in segs),
        'rate_segment_days': '; '.join(str((e-s).days+1) for s,e,_ in segs),
        'rate_segment_hours': '; '.join(f'{h:.6f}' for h in hour_parts),
        'rate_segment_pay': '; '.join(f'{p:.2f}' for p in pay_parts),
    }


def write_hour_file(month, rows, cutoff):
    wb = load_workbook(HOURLY_TEMPLATE)
    ws = wb.active
    ws['A1'] = 'Carmand Limited 2025-26'
    ws['A3'] = cutoff
    total_row = 7
    for row in rows:
        ws.insert_rows(total_row)
        for c, value in enumerate(row, start=1):
            ws.cell(total_row, c).value = value
        total_row += 1
    wb.save(OUTPUT_DIR / f'{month}_hour.xlsx')


def write_pay_file(month, records, cutoff):
    wb = load_workbook(PAY_TEMPLATE)
    ws = wb.active
    ws['A1'] = 'Carmand Limited 2025-26'
    ws['A3'] = cutoff
    rownum = 7
    for rec in records:
        ws.insert_rows(rownum)
        ws.cell(rownum,1).value = rec['Employee']
        ws.cell(rownum,2).value = rec['total_payments']
        rownum += 1
    wb.save(OUTPUT_DIR / f'{month}_pay.xlsx')


def convert_csv(xlsx_file):
    wb = load_workbook(xlsx_file, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    pd.DataFrame(rows).to_csv(xlsx_file.with_suffix('.csv'), index=False, header=False)


def write_expected(results):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Monthly Expected'
    headers = list(results[0].keys())
    ws.append(headers)
    for r in results:
        ws.append([r[h] for h in headers])
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    ws.column_dimensions['A'].width = 15
    ws.column_dimensions['B'].width = 24
    for col in range(3, len(headers)+1):
        ws.column_dimensions[chr(64+col) if col <= 26 else 'Z'].width = 18

    annual = wb.create_sheet('Annual Totals')
    annual_headers = ['Employee','Months Present','Total Effective Hours','Total Holiday Hours','Total Normal Pay','Total Holiday Pay','Total Payments','Average Expected Rate (unweighted by hours)']
    annual.append(annual_headers)
    df = pd.DataFrame(results)
    for name, g in df.groupby('Employee', sort=False):
        annual.append([
            name, len(g), round(g['Engine Effective Hours'].sum(),2), round(g['Holiday Hours'].sum(),2),
            round(g['Normal Pay'].sum(),2), round(g['Holiday Pay'].sum(),2), round(g['Total Payments'].sum(),2),
            round(g['Expected Rate'].mean(),4)
        ])
    for cell in annual[1]: cell.font = Font(bold=True)
    annual.freeze_panes = 'A2'
    annual.auto_filter.ref = annual.dimensions
    wb.save(EXPECTED_FILE)


def main():
    staff = load_staff()
    periods = payroll_periods()
    master = pd.read_excel(MASTER_FILE)
    # Bob MissingConfig was an intentional negative-case row in the old dataset.
    # The canonical evidence year must contain only employees from the staff fixture.
    master = master[master['Employee'].astype(str).str.strip() != 'Bob MissingConfig'].copy()
    scenario = build_scenario(master, staff, periods)

    # Remove old generated files only; do not touch source templates.
    OUTPUT_DIR.mkdir(exist_ok=True)
    for p in OUTPUT_DIR.glob('*'):
        if p.is_file(): p.unlink()

    results = []
    for month, group in scenario.groupby('Payroll Month', sort=False):
        start, end = periods[month]
        hour_rows = []
        pay_records = []
        for rec in group.to_dict('records'):
            info = staff[rec['Employee']]
            hour_row, calc = build_hour_row(rec, info, start, end)
            hour_rows.append(hour_row)
            pay_records.append({'Employee': rec['Employee'], **calc})
            # Expected engine output is calculated from the generated payroll, not copied from the master.
            engine_effective = 0 if calc['weighted_rate_exact'] == 0 else calc['normal_pay'] / calc['weighted_rate_exact']
            results.append({
                'Payroll Month': month,
                'Period Start': start,
                'Period End': end,
                'Employee': rec['Employee'],
                'Target Effective Hours': rec['Effective Hours'],
                'Engine Effective Hours': round(engine_effective, 6),
                'Payroll Hours Override': rec['Payroll Hours Override'],
                'Holiday Hours': rec['Holiday Hours'],
                'Expected Rate': round(calc['weighted_rate_exact'], 6),
                'Expected Rate (displayed)': money(calc['weighted_rate_exact']),
                'Normal Pay': calc['normal_pay'],
                'Holiday Pay': calc['holiday_pay'],
                'Total Payments': calc['total_payments'],
                'Rate Segments': calc['rate_segments'],
                'Rate Segment Days': calc['rate_segment_days'],
                'Rate Segment Hours': calc['rate_segment_hours'],
                'Rate Segment Pay': calc['rate_segment_pay'],
            })
        write_hour_file(month, hour_rows, end)
        write_pay_file(month, pay_records, end)

    for f in OUTPUT_DIR.glob('*.xlsx'):
        convert_csv(f)
    write_expected(results)

    print(f'Generated {len(list(OUTPUT_DIR.glob("*_hour.xlsx")))} hourly files and {len(list(OUTPUT_DIR.glob("*_pay.xlsx")))} pay files')
    print(f'Expected results: {EXPECTED_FILE}')

if __name__ == '__main__':
    main()
