
"""GUI for running the project's automated engine test suites.

All suites run in child Python processes from the project root. This keeps
unittest state and DEBUG_MODE changes isolated from the running application.
"""

from pathlib import Path
import sys

from PyQt6.QtCore import QProcess, Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class EngineTestsPage(QFrame):
    """Run and inspect the automated tests without using the live database."""

    SUITES = {
        "Metric Appender": [
            "-m", "unittest", "discover", "-s", "tests",
            "-p", "test_metric_appender.py", "-v",
        ],
        "YTD Golden Tests": [
            "-m", "unittest", "discover", "-s", "tests/golden",
            "-p", "test_golden.py", "-v",
        ],
        "Staff Information Loader": [
            "-m", "unittest", "discover", "-s", "tests",
            "-p", "test_staff_info_loader.py", "-v",
        ],
        "Reset Test Database": ["tests/json_importer.py"],
        "Full Engine Integration": ["tests/test_runner.py"],
    }

    def __init__(self):
        super().__init__()
        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(PROJECT_ROOT))
        self.process.readyReadStandardOutput.connect(self._read_stdout)
        self.process.readyReadStandardError.connect(self._read_stderr)
        self.process.finished.connect(self._process_finished)
        self.process.errorOccurred.connect(self._process_error)

        self._queue = []
        self._current_suite = None
        self._suite_results = []
        self._running_all = False

        self._build_ui()

    def _build_ui(self):
        self.setObjectName("EngineTestsPage")
        self.setStyleSheet("""
            QFrame#EngineTestsPage { background: #f7f5fb; }
            QFrame#TestCard {
                background: white;
                border: 1px solid #e5def0;
                border-radius: 12px;
            }
            QLabel#PageTitle { color: #3f176f; font-size: 25px; font-weight: 700; }
            QLabel#Subtitle { color: #71677e; font-size: 13px; }
            QLabel#SectionTitle { color: #4d1d95; font-size: 16px; font-weight: 700; }
            QLabel#StatusValue { color: #3f176f; font-size: 22px; font-weight: 700; }
            QPushButton {
                background: #6328c7; color: white; border: none;
                border-radius: 8px; padding: 10px 16px; font-weight: 600;
            }
            QPushButton:hover { background: #7338d7; }
            QPushButton:disabled { background: #b9accd; color: #f5f1fa; }
            QPushButton#SecondaryButton {
                background: #eee8f7; color: #4d1d95;
            }
            QPushButton#SecondaryButton:hover { background: #e2d7f1; }
            QComboBox {
                background: white; border: 1px solid #d9cde8;
                border-radius: 7px; padding: 8px; min-width: 210px;
            }
            QTextEdit#TestOutput {
                background: #211b2b; color: #d8d2e2;
                border: none; border-radius: 8px;
                padding: 10px; font-family: Consolas, monospace; font-size: 12px;
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(14)

        heading = QVBoxLayout()
        title = QLabel("Engine Tests")
        title.setObjectName("PageTitle")
        subtitle = QLabel(
            "Run the automated checks that protect the annual-leave calculation engine. "
            "Tests run separately from the live application."
        )
        subtitle.setObjectName("Subtitle")
        subtitle.setWordWrap(True)
        heading.addWidget(title)
        heading.addWidget(subtitle)
        root.addLayout(heading)

        summary_card = QFrame()
        summary_card.setObjectName("TestCard")
        summary_layout = QGridLayout(summary_card)
        summary_layout.setContentsMargins(18, 14, 18, 14)
        summary_layout.setHorizontalSpacing(24)
        self.status_value = self._summary_value("Idle")
        self.passed_value = self._summary_value("—")
        self.failed_value = self._summary_value("—")
        self.last_run_value = self._summary_value("Not run")
        for column, (caption, value) in enumerate((
            ("STATUS", self.status_value),
            ("PASSED", self.passed_value),
            ("FAILED", self.failed_value),
            ("LAST RUN", self.last_run_value),
        )):
            label = QLabel(caption)
            label.setStyleSheet("color:#82788e; font-size:10px; font-weight:700;")
            summary_layout.addWidget(label, 0, column)
            summary_layout.addWidget(value, 1, column)
        root.addWidget(summary_card)

        controls_card = QFrame()
        controls_card.setObjectName("TestCard")
        controls = QVBoxLayout(controls_card)
        controls.setContentsMargins(18, 14, 18, 14)
        controls.setSpacing(10)
        section = QLabel("Test suites")
        section.setObjectName("SectionTitle")
        controls.addWidget(section)

        suite_row = QHBoxLayout()
        self.suite_selector = QComboBox()
        self.suite_selector.addItems(self.SUITES.keys())
        suite_row.addWidget(self.suite_selector)
        suite_row.addStretch(1)
        self.run_selected_button = QPushButton("Run selected")
        self.run_all_button = QPushButton("Run all tests")
        self.clear_button = QPushButton("Clear output")
        self.clear_button.setObjectName("SecondaryButton")
        suite_row.addWidget(self.run_selected_button)
        suite_row.addWidget(self.run_all_button)
        suite_row.addWidget(self.clear_button)
        controls.addLayout(suite_row)

        self.suite_description = QLabel()
        self.suite_description.setObjectName("Subtitle")
        self.suite_description.setWordWrap(True)
        controls.addWidget(self.suite_description)
        root.addWidget(controls_card)

        output_header = QHBoxLayout()
        output_title = QLabel("Test output")
        output_title.setObjectName("SectionTitle")
        self.output_hint = QLabel("Ready when you are")
        self.output_hint.setObjectName("Subtitle")
        output_header.addWidget(output_title)
        output_header.addStretch(1)
        output_header.addWidget(self.output_hint)
        root.addLayout(output_header)

        self.output = QTextEdit()
        self.output.setObjectName("TestOutput")
        self.output.setReadOnly(True)
        self.output.setAcceptRichText(True)
        self.output.setPlaceholderText("Test output will appear here...")
        root.addWidget(self.output, 1)

        safety_note = QLabel(
            "Safety: Reset Test Database and Full Engine Integration rebuild "
            "tests/test.db from the JSON fixture. They do not target "
            "database/payroll.db."
        )
        safety_note.setObjectName("Subtitle")
        safety_note.setWordWrap(True)
        root.addWidget(safety_note)

        self.run_selected_button.clicked.connect(self.run_selected)
        self.run_all_button.clicked.connect(self.run_all)
        self.clear_button.clicked.connect(self.output.clear)
        self.suite_selector.currentTextChanged.connect(self._update_description)
        self._update_description(self.suite_selector.currentText())

    def _write_output(self, message, category="normal"):
        """Append one consistently styled line to the test console."""
        from html import escape

        palette = {
            "title": "#c4a5ff",
            "operation": "#79bfff",
            "success": "#70d6a2",
            "error": "#ff8585",
            "muted": "#756d82",
            "normal": "#d8d2e2",
        }
        color = palette.get(category, palette["normal"])
        weight = "700" if category in {
            "title", "operation", "success", "error"
        } else "400"

        self.output.append(
            f'<span style="color:{color}; font-weight:{weight};">'
            f'{escape(message)}</span>'
        )

    def _write_test_result(self, line, success):
        """Keep the test/operation name distinct from its outcome colour."""
        from html import escape

        marker = " ... "
        if marker not in line:
            self._write_output(
                line, "success" if success else "error"
            )
            return

        name, outcome = line.rsplit(marker, 1)
        outcome_color = "#70d6a2" if success else "#ff8585"

        self.output.append(
            f'<span style="color:#79bfff;">{escape(name)}</span>'
            f'<span style="color:#d8d2e2;">{marker}</span>'
            f'<span style="color:{outcome_color}; font-weight:700;">'
            f'{escape(outcome)}</span>'
        )

    def _write_process_text(self, data, is_error=False):
        """Colour test-runner lines by meaning without changing their text."""
        for line in data.replace("\r", "").splitlines():
            stripped = line.strip()

            if not stripped:
                self._write_output("")
            elif is_error or stripped.startswith(
                ("ERROR:", "FAIL:", "FAILED")
            ):
                self._write_output(line, "error")
            elif " ... ok" in stripped:
                self._write_test_result(line, success=True)
            elif " ... FAIL" in stripped or " ... ERROR" in stripped:
                self._write_test_result(line, success=False)
            elif stripped.startswith(("OK", "Ran ")):
                self._write_output(line, "success")
            elif stripped.startswith(("test_", "test")):
                self._write_output(line, "operation")
            else:
                self._write_output(line, "normal")

    @staticmethod
    def _summary_value(text):
        label = QLabel(text)
        label.setObjectName("StatusValue")
        return label

    def _update_description(self, suite_name):
        descriptions = {
            "Metric Appender": (
                "Checks payroll-period handling and expected-rate calculations, "
                "including inclusive leave dates and employees outside a period."
            ),
            "YTD Golden Tests": (
                "Checks known YTD scenarios against expected results, including "
                "leaver proration and future leave dates."
            ),
            "Staff Information Loader": (
                "Checks that staff_information.xlsx values, including "
                "populated and blank Leave Date cells, load correctly."
            ),
            "Reset Test Database": (
                "Runs the JSON test-data importer to rebuild tests/test.db "
                "from tests/test_employee_info.json. This replaces the "
                "existing test database; it never targets the live database."
            ),
            "Full Engine Integration": (
                "Builds the disposable test database and runs the real YTD "
                "engine against the fixed 33-employee test dataset."
            ),
        }
        self.suite_description.setText(descriptions.get(suite_name, ""))

    def run_selected(self):
        if self._is_busy():
            return

        suite_name = self.suite_selector.currentText()
        self._start_queue([suite_name], running_all=False)

    def run_all(self):
        if self._is_busy():
            return

        self._start_queue(
            list(self.SUITES.keys()),
            running_all=True
        )

    def _is_busy(self):
        return (
            self.process.state()
            != QProcess.ProcessState.NotRunning
        )

    def _start_queue(self, suite_names, running_all):
        self._queue = list(suite_names)
        self._suite_results = []
        self._running_all = running_all

        self.passed_value.setText("—")
        self.failed_value.setText("—")
        self.status_value.setText("Running")
        self.last_run_value.setText("In progress")

        self.run_selected_button.setEnabled(False)
        self.run_all_button.setEnabled(False)
        self.suite_selector.setEnabled(False)

        self._write_output("=" * 72, "muted")
        self._write_output(
            "Starting all test suites"
            if running_all
            else f"Starting: {suite_names[0]}",
            "operation",
        )

        self._start_next()

    def _start_next(self):
        if not self._queue:
            self._finish_queue()
            return

        self._current_suite = self._queue.pop(0)

        self._write_output("")
        self._write_output("-" * 72, "muted")
        self._write_output(
            self._current_suite.upper(),
            "title"
        )
        self._write_output(
            "Operation: executing test suite",
            "operation"
        )
        self._write_output("-" * 72, "muted")

        self.output_hint.setText(
            f"Running {self._current_suite}..."
        )

        self.process.start(
            sys.executable,
            self.SUITES[self._current_suite]
        )

    def _read_stdout(self):
        data = bytes(
            self.process.readAllStandardOutput()
        ).decode(errors="replace")

        if data:
            self._write_process_text(data)

    def _read_stderr(self):
        data = bytes(
            self.process.readAllStandardError()
        ).decode(errors="replace")

        if data:
            self._write_process_text(
                data,
                is_error=True
            )

    def _process_finished(self, exit_code, exit_status):
        self._read_stdout()
        self._read_stderr()

        success = (
            exit_status == QProcess.ExitStatus.NormalExit
            and exit_code == 0
        )

        self._suite_results.append(
            (self._current_suite, success)
        )

        self._write_output(
            f"{'PASS' if success else 'FAIL'}  /  "
            f"{self._current_suite}  (exit code {exit_code})",
            "success" if success else "error",
        )

        self._start_next()

    def _process_error(self, process_error):
        if process_error == QProcess.ProcessError.FailedToStart:
            self._suite_results.append(
                (self._current_suite, False)
            )

            self._write_output(
                f"ERROR  /  Could not start test process for "
                f"{self._current_suite}.",
                "error",
            )

            self._start_next()

    def _finish_queue(self):
        passed = sum(
            1 for _, success in self._suite_results
            if success
        )
        failed = len(self._suite_results) - passed

        self.passed_value.setText(str(passed))
        self.failed_value.setText(str(failed))
        self.status_value.setText(
            "Passed" if failed == 0 else "Failed"
        )
        self.last_run_value.setText(
            f"{len(self._suite_results)} suite(s)"
        )

        self.output_hint.setText(
            "All suites passed"
            if failed == 0
            else "One or more suites failed"
        )

        self.run_selected_button.setEnabled(True)
        self.run_all_button.setEnabled(True)
        self.suite_selector.setEnabled(True)

        self._write_output("")
        self._write_output("=" * 72, "muted")
        self._write_output(
            f"SUMMARY  /  {passed} passed, {failed} failed, "
            f"{len(self._suite_results)} suite(s) run.",
            "success" if failed == 0 else "error",
        )
