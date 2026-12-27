from PyQt6.QtWidgets import QFrame, QLabel, QHBoxLayout


class StatusBar(QFrame):

    def __init__(self):
        super().__init__()

        self.setStyleSheet("""
        QFrame{
            background:white;
            border:1px solid lightgray;
            border-radius:10px;
        }
        """)

        layout = QHBoxLayout(self)

        self.status_label = QLabel("Ready")

        layout.addWidget(self.status_label)

        layout.addStretch()

        self.database_label = QLabel(
            "Database: leave_calculator.db"
        )

        layout.addWidget(self.database_label)

        self.connection_label = QLabel(
            "● Connected"
        )

        self.connection_label.setStyleSheet("""
        color:green;
        border:none;
        """)

        layout.addWidget(self.connection_label)