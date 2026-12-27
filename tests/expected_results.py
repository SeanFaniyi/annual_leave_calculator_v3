"""Fixed results used to catch accidental changes to the calculation engine.

These are regression values for seed 612672. They match the current engine
and fixture. They should be changed only after the calculation rules have
been checked and the new answer has been independently verified.
"""

STANDARD_SEED = 612672
TOLERANCE = 0.000001

# A small sample is easier to understand and maintain than 33 copied results.
EXPECTED_RESULTS = {
    "John Anderson": {
        "effective_average_weekly_hours": 15.41917808219178,
        "contractual_yearly_entitlement_hours": 168.0,
        "current_fy_accrued_holiday": 106.9402,
        "estimated_holiday_taken_hours": 32.0,
        "tracker_entitlement_hours": 168.0,
        "remaining_holiday_hours": 136.0,
        "accrual_based": False,
        "has_left": False,
    },
    "Michael Brown": {
        "effective_average_weekly_hours": 49.632876712328766,
        "contractual_yearly_entitlement_hours": 277.9441095890411,
        "current_fy_accrued_holiday": 183.1019,
        "estimated_holiday_taken_hours": 32.0,
        "tracker_entitlement_hours": 277.9441095890411,
        "remaining_holiday_hours": 245.9441095890411,
        "accrual_based": False,
        "has_left": False,
    },
    "Olivia Davies": {
        "effective_average_weekly_hours": 27.463013698630135,
        "contractual_yearly_entitlement_hours": 153.79287671232873,
        "current_fy_accrued_holiday": 76.8859,
        "estimated_holiday_taken_hours": 32.0,
        "tracker_entitlement_hours": 76.8859,
        "remaining_holiday_hours": 44.88590000000001,
        "accrual_based": True,
        "has_left": False,
    },
    "Thomas Walker": {
        "effective_average_weekly_hours": 35.38356164383561,
        "contractual_yearly_entitlement_hours": 210.0,
        "current_fy_accrued_holiday": 133.4942,
        "estimated_holiday_taken_hours": 32.0,
        "tracker_entitlement_hours": 210.0,
        "remaining_holiday_hours": 178.0,
        "accrual_based": False,
        "has_left": False,
    },
    "Jack Thompson": {
        "effective_average_weekly_hours": 37.60821917808219,
        "contractual_yearly_entitlement_hours": 193.92876712328768,
        "current_fy_accrued_holiday": 193.92876712328768,
        "estimated_holiday_taken_hours": 56.0,
        "tracker_entitlement_hours": 193.92876712328768,
        "remaining_holiday_hours": 137.92876712328768,
        "accrual_based": False,
        "has_left": True,
    },
    "Noah Green": {
        "effective_average_weekly_hours": 33.160999999999994,
        "contractual_yearly_entitlement_hours": 196.0,
        "current_fy_accrued_holiday": 120.075981,
        "estimated_holiday_taken_hours": 24.0,
        "tracker_entitlement_hours": 120.075981,
        "remaining_holiday_hours": 96.075981,
        "accrual_based": True,
        "has_left": False,
    },
}

# These two employees should be excluded by the special-case workbook.
EXPECTED_EXCLUSIONS = {
    "Charlotte Hughes": "Maternity",
    "Oliver Bennett": "Sickness",
}
