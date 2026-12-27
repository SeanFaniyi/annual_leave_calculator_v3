#from ingestion.file_loader import load_monthly_records
from ingestion.staff_info_formatter import load_monthly_records, load_staff_info
import pandas
from ui.signals import log_msg_bus
from config.settings import FILE_PATH as STAFF_INFO_PATH

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def parse_data(
        record,
        staff_path=STAFF_INFO_PATH
):

    staff_config = load_staff_info(
        staff_path
    )

    payroll_df, date = record

    staff_dict = {}


    print("\nPAYROLL DF")
    print(payroll_df.head())
    print(payroll_df.columns)
        
    # Build dictionary from config
    for _, row in staff_config.iterrows():
        name = str(row["Employee"]).strip()

        if name in staff_dict:
            raise ValueError(
                f"{name} appears more than once on the staff sheet."
            )

        staff_dict[name] = []

        # [0] = config row
        staff_dict[name].append(row)

    # Append monthly records to dictionary
    for _, row in payroll_df.iterrows():

        name = str(row["Employee"]).strip()
        print(
            "PAYROLL EMPLOYEE:",
            row["Employee"]
        )
        # Ignore payroll employees not in config
        if name not in staff_dict:
            log_msg_bus.critical(
                f"{name}: paid £{row['Total Payments']} but not on the "
                "staff sheet. NOT imported."
            )
            continue

        # [1] = payroll row
        staff_dict[name].append(row)

    # Listing
    for name, employee in staff_dict.items():

        if len(employee) < 2:
            log_msg_bus.warning(f"{name}: Has no payroll data")
            continue    # No payroll data found

        info = employee[0]
        payroll = employee[1]

        # ACCESSING
        #info['R2 Date']
        #payroll['Total Payments']

    return staff_dict

    
def verify_float(v):
    if pandas.isna(v):
        return 0
    if isinstance(v, str) and v.strip() == "":
        return 0
    return float(v)

def calculate_hours(row, type, rate):
    rate_value = verify_float(row[f"{type} (R{rate}) Rate"] )
    pay = verify_float(row[f"{type} (R{rate}) Pay"] )
    
    try:
        return pay / rate_value
    except ZeroDivisionError:
        return 0


