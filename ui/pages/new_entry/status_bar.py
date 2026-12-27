from PyQt6.QtWidgets import QFrame, QLabel, QHBoxLayout

from config import settings
from database.month_handler import get_database_path


class StatusBar(QFrame):
    """Show whether the app is using real or test data."""

    def __init__(self):
        super().__init__()

        self.setStyleSheet("""
        QFrame{
            background:white;
            border:1px solid lightgray;
            border-radius:10px;
        }
        """)

        if settings.DEBUG_MODE:
            text, color = "● TEST DATA", "#d35400"
        else:
            text, color = "● REAL DATA", "green"

        layout = QHBoxLayout(self)

        self.mode_label = QLabel(text)
        self.mode_label.setStyleSheet(
            f"color:{color}; font-weight:bold; border:none;"
        )
        layout.addWidget(self.mode_label)

        layout.addStretch()

        self.database_label = QLabel(
            f"Database: {get_database_path().name}"
        )
        self.database_label.setStyleSheet("border:none;")
        layout.addWidget(self.database_label)
