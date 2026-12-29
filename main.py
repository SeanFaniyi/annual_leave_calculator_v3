import sys

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from database.month_handler import get_connection
from ui.main_window import MainWindow


if __name__ == "__main__":

    # Creates the database if there isn't one yet.
    get_connection().close()

    app = QApplication(sys.argv)
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)

    window = MainWindow()
    window.show()

    app.exec()
