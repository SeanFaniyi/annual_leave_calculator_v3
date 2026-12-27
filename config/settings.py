
# FUNCTIONS
def getFilePath(TEST_INFO_SHEET):
    if TEST_INFO_SHEET:
        path = "tests/staff_information_test_data.xlsx"
    else:
        path = "tests/staff_information_test_data.xlsx"

    return path


# CONFIG

FILE_PATH = getFilePath(TEST_INFO_SHEET=False)
DEBUG_MODE = True



