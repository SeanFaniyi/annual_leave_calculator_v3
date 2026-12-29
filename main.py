import sys
import requests
import socket  
import sqlite3

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication
from ui.main_window import MainWindow
from database.schema import Schema
from pathlib import Path


if __name__ == "__main__":
    
    # Init Database
    BASE_DIR = Path(__file__).parent
    DB_PATH = BASE_DIR / "database" / "payroll.db"
    connection = sqlite3.connect(DB_PATH)
    schema = Schema(connection)
    schema.create_tables()

    # Launch MainWindow
    app = QApplication(sys.argv)
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)

    window = MainWindow()
    window.show()

    app.exec()

