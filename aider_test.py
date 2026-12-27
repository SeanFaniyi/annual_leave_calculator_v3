from datetime import date

from ingestion import staff_info_formatter
from ingestion import payroll_parser
from ingestion import metric_appender


def dump_staff_dict(staff_dict):

    print("\n" + "=" * 80)

    for name, employee in staff_dict.items():

        print(f"\n{name}")
        print("-" * 40)

        #
        # Config
        #
        if len(employee) >= 1:

            print("CONFIG")

            for key, value in employee[0].items():
                print(f"{key}: {value}")

        #
        # Payroll
        #
        if len(employee) >= 2:

            print("\nPAYROLL")

            for key, value in employee[1].items():
                print(f"{key}: {value}")

        #
        # Metrics
        #
        if len(employee) >= 3:

            print("\nMETRICS")

            for key, value in employee[2].items():
                print(f"{key}: {value}")

    print("\n" + "=" * 80)


def main():

    #
    # Actual file loader
    #
    records = staff_info_formatter.load_monthly_records(
        "data/test_hour.csv",
        "data/test_pay.csv"
    )

    #
    # Actual parser
    #
    staff_dict = payroll_parser.parse_data(
        records
    )

    print("\nPARSED STAFF DICT")
    dump_staff_dict(staff_dict)

    #
    # Actual metric appender
    #
    payroll_end_date = date(2025, 6, 30)
    staff_dict = metric_appender.append_metrics(
        staff_dict,
        payroll_end_date
    )

    print("\nSTAFF DICT WITH METRICS")
    dump_staff_dict(staff_dict)


if __name__ == "__main__":
    main()