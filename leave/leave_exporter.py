from openpyxl import Workbook


def create_snapshot_sheet(
        workbook,
        snapshots
):
    """
    Sheet 1
    Leave Snapshot
    """

    pass


def create_audit_sheet(
        workbook,
        audit_records
):
    """
    Sheet 2
    Calculation Audit
    """

    pass


def create_exceptions_sheet(
        workbook,
        exceptions
):
    """
    Sheet 3
    Exceptions Used
    """

    pass


def create_summary_sheet(
        workbook,
        summaries
):
    """
    Sheet 4
    Employee Summary
    """

    pass


def export_workbook(
        output_path,
        snapshots,
        audit_records,
        exceptions,
        summaries
):
    """
    Generate annual leave workbook.
    """

    workbook = Workbook()

    create_snapshot_sheet(
        workbook,
        snapshots
    )

    create_audit_sheet(
        workbook,
        audit_records
    )

    create_exceptions_sheet(
        workbook,
        exceptions
    )

    create_summary_sheet(
        workbook,
        summaries
    )

    workbook.save(
        output_path
    )