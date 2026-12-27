from src.ingestion.file_loader import load_monthly_records
from src.ingestion.file_loader import load_staff_info
from src.ingestion.employee_constructer import construct_employees
from src.store.data_store import DataStore

FILE_PATH = "config/staff-information.xlsx"
TEMP_HOUR = "data/records/hourly.csv"
TEMP_PAY = "data/records/pay.csv"



if __name__ == "__main__":
    #TODO Create GUI

    #TODO Main GUI has 2 start up options. Enter records / View Records

    #TODO Move this into a seperte script. Main will call GUI thread.
    #Once clicked, check if month/year drop downs are selected, execute below
    #Also conditional to file paths being valid. Paths from GUI clicking.


    # ---------------------------
    # ---- ENTER RECORDS --------

    staff_info = load_staff_info(FILE_PATH)
    monthly_record = load_monthly_records(TEMP_HOUR, TEMP_PAY)

    database = DataStore('payroll.db')
    database.stage_month(None, monthly_record)
    employee_list = construct_employees(monthly_record)

    record = [
        (employee.name, employee.hourly_rate, employee.total_hours, employee.total_pay) for employee in employee_list
    ]

    #TODO ask user to confirm selection. 
    for employee in employee_list:
        if employee["name"] in staff_info:
            pass
            



    #TODO flag some anonymies. Staff who isn't on list but got paid aka joiners/leavers.
    # Highlught employees who took holiday + hours
    # Highlight employees who did not work
    # Flag date != this month OR not chronological (which can hbe gracefully handled)

    # ------------------------------
    #-------- VIEW RECORDS =========

    employee_list = construct_employees(monthly_record)


    #TODO Load employee list
    #TODO Create new employee class with variables for calculations
    #TODO For each employee, iterate through the entire database

    #TODO Iterate through the entire 1st year. Gather metrics for each staff.
    # Cumulative Metrics.Snapshot yr
    # NOTE: MAKE SURE TO DEDUCT HOLIDAY TAKEN * HOLIDAY RATE FROM TOTAL


    #TODO Replicate for the 2nd year. Current yr. 

    #OUTPUT = 2 lists of employee classes.
    # ALGORITHM:
    # 

    #TODO DROP employees not on the employee list from both

    #TODO Recieve current month from GUI
    #TODO When clicked:
    # Check current month !raise "warning" fo all empty, and to double check month. 
    # Call functions

    #=-------------------------
    #-------ENGINEEEE----------
    #==========================
    

    #TODO Iterate employee lists. Use algorithms for outputs
    # NOTE: ALL ANONAMIES WITH HOLIDAY CARRY OVER WILL BE APPLIED DURING 
    # LIST CREATION. NOT HANDLED HERE, INFORMATION WILL ALRDY BE ADJUSTED
    # IN FINAL FIGURES. INCLUDES ANY WEEKS NOT WORKED, ALL ON THE STAFF LIST

    #FOR ALL EMPLOYEES:
    #  LOOK AT THEIR START DATE
    #  CALCULATE PERCENTAGE OF YEAR EMPLOYEED
    #  DIVIDE TOTAL WAGES BY HOURLY RATE, PROVIDES HOURS WORKED
    #  DIVIDE HOURS WORKED BY (0.YR% * 52.143Weeks) = AVG WEEKLY
    #  ------
    #  IF ENTITLEMENT < CONTRACTED HOURS, ENTITLEMENT = CONTRACTED HOURS. 
    #  USE WEEKLY AVG TO CALCULATE ANNUAL ENTITLEMENT 
    #  OR * HOURS WORKED BY 0.1207. BOTH NEEDED? 
    #  LOGGED TO SEPERATE COLUMN ON DB.
    #--------------------
    #  ANYONE 0 HOURS WHO HOURS < STATUTORY MINIMUM = STATUTORY MINIMUM AS ENTITLEMENT
    #  ANYONE > STATUTORY MINIMUM GETS HOURS *0.1207. 

    # TODO COMPARE THIS YEAR TO LAST YEAR. SEE HOW MUCH AL HAS BEEN USED,
    # HOW MUCH LEFT, HOW MUCH ACCRUED, HOW MUCH MAXIMUM ETC

    # TODO OUTPUT TO A FOLDER. PANDA -> DB TO XLSX. USE NAME FROM DATE SELECTED IN GUI.

    print(record)  