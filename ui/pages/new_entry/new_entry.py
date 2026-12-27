from PyQt6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout

from .import_panel import ImportPanel
from .preview_panel import PreviewPanel
from ..log_panel import LogPanel
from .status_bar import StatusBar

class EntryPage(QFrame):

    def __init__(self):
        super().__init__()

        self.setup_ui()

        
    def setup_ui(self):
        self.layout = QVBoxLayout(self)
        #
        # Top card
        #
        self.import_panel = ImportPanel()

        #
        # Bottom cards
        #
        self.preview_panel = PreviewPanel()
        self.log_panel = LogPanel()

        self.bottom_layout = QHBoxLayout()

        self.bottom_layout.addWidget(self.preview_panel)
        self.bottom_layout.addWidget(self.log_panel)

        #
        # Status bar
        #
        self.status_bar = StatusBar()

        # Assemble page
        #
        self.layout.addWidget(self.import_panel)
        self.layout.addLayout(self.bottom_layout)
        self.layout.addWidget(self.status_bar)

    