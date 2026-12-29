
from PyQt6.QtWidgets import (
    QFrame,
    QVBoxLayout,
    QPushButton,
)
from PyQt6.QtCore import pyqtSignal

from config import settings


class SidePanel(QFrame):

    page_requested = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.construct_ui()

    def construct_ui(self):

        self.setStyleSheet("""
        QFrame {
            background-color: #4d1d95;
        }
        """)

        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(15)

        pages = [
            "New Entry",
            "Edit Database",
            "Special Cases",
            "Calculate YTD",
            "Engine Tests",
            "Tutorial"
        ]

        self.buttons = []

        for index, text in enumerate(pages):

            button = NavigationButton(text, index)

            button.page_requested.connect(
                self.page_requested.emit
            )

            # The tests need Python, so they cannot run from the .exe.
            if text == "Engine Tests" and settings.IS_EXE:
                button.hide()

            self.buttons.append(button)

            self.layout.addWidget(button)

        self.layout.addStretch()


class NavigationButton(QPushButton):

    page_requested = pyqtSignal(int)

    def __init__(self, text: str, index: int):
        super().__init__(text)

        self.index = index

        self.setMinimumHeight(60)

        self.setStyleSheet("""
        QPushButton {

            background-color: #6328c7;

            color: white;

            font-size: 16px;

            font-weight: bold;

            border: none;

            border-radius: 12px;

            padding-left: 20px;

            text-align: left;
        }

        QPushButton:hover {

            background-color: #7338d7;
        }

        QPushButton:pressed {

            background-color: #5621b0;
        }
        """)

        self.clicked.connect(
            lambda: self.page_requested.emit(self.index)
        )