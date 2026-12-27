# utils/file_utils.py

from PyQt6.QtWidgets import QFileDialog


def select_file(parent=None, file_filter="All Files (*)") -> str | None:
    file_path, _ = QFileDialog.getOpenFileName(
        parent,
        "Select File",
        "",
        file_filter
    )

    return file_path or None