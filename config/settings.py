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
DEBUG_MODE = False
FILE_PATH = getFilePath(TEST_INFO_SHEET=DEBUG_MODE)



