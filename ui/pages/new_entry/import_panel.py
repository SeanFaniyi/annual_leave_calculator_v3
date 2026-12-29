from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QPushButton,
    QComboBox,
    QHBoxLayout,
    QVBoxLayout
)

from ui.pages.utils import select_file
from ingestion import (
    import_checks,
    payroll_parser,
    metric_appender,
    staff_info_formatter
)
from ui.pages.new_entry.preview_panel import PreviewPanel
from pathlib import Path
from ui.signals import log_msg_bus
from datetime import date
from database.backup import backup_database
from database.month_handler import save_month

class ImportPanel(QFrame):

    def __init__(self):
        super().__init__()

        self.config = {
            "hourly_path": "",
            "basic_path": "",
        }

        self.setObjectName("card")

        self.setStyleSheet("""
        QFrame#card{
            background:white;
            border:1px solid #dddddd;
            border-radius:15px;
        }

        QLabel.heading{
            font-size:15px;
            font-weight:bold;
        }

        QPushButton{
            background:#6d31d6;
            color:white;
            border-radius:8px;
            padding:10px;
            min-width:140px;
        }

        QComboBox{
            padding:8px;
            min-width:130px;
            border:1px solid lightgray;
        }
        """)

        layout = QVBoxLayout(self)

        ##################################################
        # Top row
        ##################################################

        top = QHBoxLayout()

        day = QVBoxLayout()
        self.day_combo = QComboBox()

        day.addWidget(QLabel("Day"))
        day.addWidget(self.day_combo)
        for i in range(0,32):
            self.day_combo.addItems([str(i)])  

        top.addLayout(day,1)

        # Month
        month = QVBoxLayout()
        self.month_combo = QComboBox()

        month.addWidget(QLabel("Month"))
        month.addWidget(self.month_combo)
        self.month_combo.addItems([
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December"
        ])
        top.addLayout(month,2)
        

        # --- year
        year = QVBoxLayout()
        year.addWidget(QLabel("Year"))
        self.year_combo = QComboBox()  
        for i in range(2023,2040):
            self.year_combo.addItems([str(i)])   

        year.addWidget(self.year_combo)
        top.addLayout(year,2)

        # --- hourly file 
        hourly = QVBoxLayout()
        hourly.addWidget(QLabel("Hourly File"))

        h = QHBoxLayout()
        self.hourly_button = QPushButton("Select File")
        self.hourly_filename = QLabel("No file selected")

        self.hourly_button.clicked.connect(
            lambda: self.file_clicked("hourly")
        )

        h.addWidget(self.hourly_button)
        h.addWidget(self.hourly_filename)

        hourly.addLayout(h)
        top.addLayout(hourly,2)

        # --- main file
        main = QVBoxLayout()
        m = QHBoxLayout()

        main.addWidget(QLabel("Main File"))
        self.main_button = QPushButton("Select File")
        self.main_filename = QLabel("No file selected")

        self.main_button.clicked.connect(
            lambda: self.file_clicked("basic")
        )

        m.addWidget(self.main_button)
        m.addWidget(self.main_filename)

        main.addLayout(m)
        top.addLayout(main,2)

        ##################################################

        button_row = QHBoxLayout()

        button_row.addStretch()

        self.import_button = QPushButton("Import Month")
        self.import_button.setFixedWidth(250)

        self.import_button.clicked.connect(
            self.start_import
        )
        
        self.confirm_button = QPushButton("Stage Month")
        self.confirm_button.setFixedWidth(250)
        self.confirm_button.setEnabled(False)

        self.confirm_button.clicked.connect(
            self.confirm_import
        )
        

        button_row.addWidget(self.import_button)
        button_row.addWidget(self.confirm_button)

        button_row.addStretch()

        layout.addLayout(top)
        layout.addSpacing(40)
        layout.addLayout(button_row)

    def file_clicked(self,type):
        path = select_file( self,"Payroll Files (*.csv *.xlsx)")
        if not path:
            return None

        if type == "hourly":
            self.hourly_filename.setText(Path(path).name)
            self.config["hourly_path"] = Path(path)

        elif type == "basic":
            self.main_filename.setText(Path(path).name)
            self.config["basic_path"] = Path(path)

        print(self.config)


    
    def clear_staged_month(self):
        """Forget any loaded month so it cannot be saved by mistake."""
        self.staff_dict = None
        self.payroll_end_date = None
        self.confirm_button.setEnabled(False)
        self.confirm_button.setStyleSheet("")
        log_msg_bus.preview_requested.emit({})

    def start_import(self):
        self.clear_staged_month()

        try:
            payroll_end_date = date(
                int(self.year_combo.currentText()),
                self.month_combo.currentIndex() + 1,
                int(self.day_combo.currentText())
            )

            log_msg_bus.success("Beginning import")

            records = staff_info_formatter.load_monthly_records(
                self.config["hourly_path"],
                self.config["basic_path"]
            )

            staff_dict = payroll_parser.parse_data(
                records
            )

            staff_dict = metric_appender.append_metrics(
                staff_dict,
                payroll_end_date
            )

            # Checked last so these stay at the bottom of the log.
            import_checks.warn_about_wrong_month(
                records[1],
                staff_info_formatter.read_payroll_month(
                    self.config["basic_path"]
                ),
                payroll_end_date
            )
            import_checks.warn_about_existing_month(payroll_end_date)

            # Only keep the month once every step has worked.
            self.staff_dict = staff_dict
            self.payroll_end_date = payroll_end_date

            log_msg_bus.preview_requested.emit(self.staff_dict)
            self.confirm_button.setStyleSheet("background-color: green")
            self.confirm_button.setEnabled(True)

        except Exception as e:
            log_msg_bus.critical(f"Failed import\n\n{e}")

    
    def confirm_import(self):
        # import_panel.py

        try:
            backup_path = backup_database("before_save")

            if backup_path:
                log_msg_bus.info(f"Database backed up: {backup_path.name}")

            save_month(
                self.staff_dict,
                self.payroll_end_date
            )

            log_msg_bus.success(
                "Month saved successfully"
            )

            self.confirm_button.setEnabled(False)
            self.confirm_button.setStyleSheet("background-color: purple")

        except Exception as e:

            log_msg_bus.critical(
                f"Save failed\n\n{e}"
            )