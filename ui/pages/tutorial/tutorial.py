
"""JSON-driven FAQ page for the annual leave calculator."""

import json
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
FAQ_PATH = Path(__file__).resolve().parent / "tutorial_faq.json"


class TutorialPage(QFrame):
    """Display FAQ sections and answers loaded from JSON."""

    def __init__(self):
        super().__init__()
        self.setObjectName("TutorialPage")
        self._build_ui()
        self.load_faq()

    def _build_ui(self):
        self.setStyleSheet("""
            QFrame#TutorialPage {
                background: #f7f5fb;
            }
            QLabel#PageTitle {
                color: #3f176f;
                font-size: 25px;
                font-weight: 700;
                border: none;
            }
            QLabel#PageSubtitle {
                color: #71677e;
                font-size: 13px;
                border: none;
            }
            QLabel#CategoryTitle {
                color: #4d1d95;
                font-size: 18px;
                font-weight: 700;
                padding: 8px 2px 3px 2px;
                border: none;
            }
            QFrame#FaqCard {
                background: white;
                border: 1px solid #e5def0;
                border-radius: 10px;
            }
            QLabel#Question {
                color: #3f176f;
                font-size: 14px;
                font-weight: 700;
                border: none;
            }
            QLabel#Answer {
                color: #51495d;
                font-size: 13px;
                border: none;
            }
            QScrollArea {
                background: transparent;
                border: none;
            }
            QWidget#ScrollContent {
                background: transparent;
            }
            QLabel#LoadError {
                color: #a52b3b;
                background: #fff0f1;
                border: 1px solid #f0c6cc;
                border-radius: 8px;
                padding: 12px;
            }
        """)

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(24, 22, 24, 22)
        outer_layout.setSpacing(12)

        title = QLabel("Tutorial & FAQ")
        title.setObjectName("PageTitle")

        subtitle = QLabel(
            "Guidance and answers about using the annual leave calculator. "
            "Scroll through the topics below."
        )
        subtitle.setObjectName("PageSubtitle")
        subtitle.setWordWrap(True)

        outer_layout.addWidget(title)
        outer_layout.addWidget(subtitle)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.content_widget = QWidget()
        self.content_widget.setObjectName("ScrollContent")

        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(4, 8, 12, 12)
        self.content_layout.setSpacing(12)
        self.content_layout.addStretch(1)

        self.scroll_area.setWidget(self.content_widget)
        outer_layout.addWidget(self.scroll_area, 1)

    def load_faq(self):
        """Load FAQ JSON and rebuild the scrollable content."""
        self._clear_content()

        if not FAQ_PATH.exists():
            self._show_error(
                f"FAQ file not found: {FAQ_PATH}\n\n"
                "Create data/tutorial_faq.json using the example structure."
            )
            return

        try:
            with FAQ_PATH.open("r", encoding="utf-8") as faq_file:
                faq_data = json.load(faq_file)
        except (OSError, json.JSONDecodeError) as error:
            self._show_error(f"Could not load the FAQ file: {error}")
            return

        if not isinstance(faq_data, dict):
            self._show_error(
                "The FAQ JSON must contain an object at its root."
            )
            return

        sections = faq_data.get("sections", [])

        if not isinstance(sections, list):
            self._show_error(
                "The FAQ 'sections' value must be a list."
            )
            return

        for section in sections:
            if not isinstance(section, dict):
                continue

            category = str(section.get("category", "General"))
            questions = section.get("questions", [])

            if not isinstance(questions, list) or not questions:
                continue

            category_label = QLabel(category)
            category_label.setObjectName("CategoryTitle")

            self.content_layout.insertWidget(
                self.content_layout.count() - 1,
                category_label,
            )

            for entry in questions:
                if not isinstance(entry, dict):
                    continue

                question = str(
                    entry.get("question", "")
                ).strip()

                answer = entry.get("answer", "")

                if not question or not answer:
                    continue

                self._add_faq_card(question, answer)

        if self.content_layout.count() == 1:
            self._show_error(
                "No FAQ entries were found in the JSON file."
            )

    def _add_faq_card(self, question, answer):
        card = QFrame()
        card.setObjectName("FaqCard")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 13, 16, 14)
        card_layout.setSpacing(8)

        question_label = QLabel(question)
        question_label.setObjectName("Question")
        question_label.setWordWrap(True)

        answer_label = QLabel(self._format_answer(answer))
        answer_label.setObjectName("Answer")
        answer_label.setWordWrap(True)
        answer_label.setTextFormat(Qt.TextFormat.PlainText)
        answer_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )

        card_layout.addWidget(question_label)
        card_layout.addWidget(answer_label)

        self.content_layout.insertWidget(
            self.content_layout.count() - 1,
            card,
        )

    @staticmethod
    def _format_answer(answer):
        """Allow a string or a list of answer paragraphs."""
        if isinstance(answer, list):
            return "\n\n".join(
                str(paragraph) for paragraph in answer
            )

        return str(answer)

    def _show_error(self, message):
        error_label = QLabel(message)
        error_label.setObjectName("LoadError")
        error_label.setWordWrap(True)

        self.content_layout.insertWidget(
            self.content_layout.count() - 1,
            error_label,
        )

    def _clear_content(self):
        """Remove existing widgets while preserving the trailing stretch."""
        while self.content_layout.count() > 1:
            item = self.content_layout.takeAt(0)
            widget = item.widget()

            if widget is not None:
                widget.deleteLater()
