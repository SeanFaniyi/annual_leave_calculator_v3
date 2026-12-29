from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


# FUNCTIONS
def getFilePath(TEST_INFO_SHEET):
    if TEST_INFO_SHEET:
        return BASE_DIR / "tests" / "staff_information_test_data.xlsx"

    return BASE_DIR / "config" / "staff_information.xlsx"


# CONFIG

# False = live staff sheet and live database.
# True  = test staff sheet and test database.
DEBUG_MODE = True
FILE_PATH = getFilePath(TEST_INFO_SHEET=DEBUG_MODE)

# True  = round leave to the nearest hour on each payroll (regulation 15B).
# False = add up the exact figures and round up once at the end.
ROUND_LEAVE_EACH_PAYROLL = True
