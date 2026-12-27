
from PyQt6.QtCore import QObject, pyqtSignal


class SignalBus(QObject):

    log_requested = pyqtSignal(str, str)
    preview_requested = pyqtSignal(object)

    #
    # Logging helpers
    #

    def info(self, msg: str):
        self.log_requested.emit(
            "black",
            msg
        )

    def success(self, msg: str):
        self.log_requested.emit(
            "green",
            msg
        )

    def warning(self, msg: str):
        self.log_requested.emit(
            "orange",
            msg
        )

    def critical(self, msg: str):
        self.log_requested.emit(
            "red",
            msg
        )

    #
    # Preview helpers
    #

    def preview(self, data):
        self.preview_requested.emit(data)


log_msg_bus = SignalBus()
