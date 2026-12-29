import sys
from pathlib import Path

# True when running as the built .exe instead of from Python.
IS_EXE = getattr(sys, "frozen", False)

# The folder that holds "config" and "database".
# For the .exe, that is the folder the .exe is in.
if IS_EXE:
    BASE_DIR = Path(sys.executable).resolve().parent
else:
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

# The .exe always uses live data, whatever is set above.
if IS_EXE:
    DEBUG_MODE = False

FILE_PATH = getFilePath(TEST_INFO_SHEET=DEBUG_MODE)

# True  = round leave to the nearest hour on each payroll (regulation 15B).
# False = add up the exact figures and round up once at the end.
ROUND_LEAVE_EACH_PAYROLL = True
