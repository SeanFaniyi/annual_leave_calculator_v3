from PyQt6.QtWidgets import QFrame, QLabel, QTextEdit, QVBoxLayout
from ui.signals import log_msg_bus

class LogPanel(QFrame):

    def __init__(self):
        super().__init__()

        self.setStyleSheet("""
        QFrame{
            background:white;
            border:1px solid lightgray;
            border-radius:15px;
        }
        """)

        layout = QVBoxLayout(self)

        title = QLabel("Log")

        title.setStyleSheet("""
        font-size:20px;
        color:#5d2ba8;
        font-weight:bold;
        border:none;
        """)

        self.log_box = QTextEdit()

        self.log_box.setReadOnly(True)

        layout.addWidget(title)
        layout.addWidget(self.log_box)

        log_msg_bus.log_requested.connect(self.append_log)

    def append_log(self, color, msg):

        self.log_box.append(
            f'<span style="color:{color}">{msg}</span>'
        )