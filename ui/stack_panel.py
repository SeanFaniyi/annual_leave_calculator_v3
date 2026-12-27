from PyQt6.QtWidgets import QStackedWidget, QFrame, QVBoxLayout, QLabel

from ui.pages.new_entry.new_entry import EntryPage
from ui.pages.edit_db.edit_database import EditDatabasePage
from ui.pages.ytd.year_to_date import YearToDatePage
from ui.pages.engine_tests import EngineTestsPage
from ui.pages.tutorial.tutorial import TutorialPage 


class StackPanel(QFrame):

    def __init__(self):
        super().__init__()
        self.construct_ui()

    def construct_ui(self):
        self.stack = QStackedWidget()

        self.layout = QVBoxLayout()
        self.setLayout(self.layout)
        self.layout.addWidget(self.stack)

        # Page 0: New Entry
        self.page_1_frame = EntryPage()

        # Page 1: Edit Database
        self.page_2_frame = EditDatabasePage()

        # Page 2: Special Cases (existing placeholder)
        self.page_3_frame = QFrame()
        self.page_3_frame.setStyleSheet("background-color: lightgreen;")

        # Page 3: Calculate YTD
        self.page_4_frame = YearToDatePage()

        # Page 4: Engine Tests
        self.engine_tests_page = EngineTestsPage()

        # Page 5: Tutorial (placeholder until the tutorial page is implemented)
        self.tutorial_page = TutorialPage()
    

        self.stack.addWidget(self.page_1_frame)       # index 0
        self.stack.addWidget(self.page_2_frame)       # index 1
        self.stack.addWidget(self.page_3_frame)       # index 2
        self.stack.addWidget(self.page_4_frame)       # index 3
        self.stack.addWidget(self.engine_tests_page)  # index 4
        self.stack.addWidget(self.tutorial_page)      # index 5

        self.stack.setCurrentWidget(self.page_1_frame)

    def change_page(self, index):
        if 0 <= index < self.stack.count():
            self.stack.setCurrentIndex(index)
