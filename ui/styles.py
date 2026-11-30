"""Light / dark stylesheets for the CELLNEXUS shell.

Kept deliberately restrained: a professional research workstation,
no excessive gradients or animation.
"""

LIGHT = """
QMainWindow, QWidget { background-color: #f4f6f8; color: #1a2330; font-family: "Segoe UI", "Inter", sans-serif; font-size: 13px; }
QPushButton { background-color: #ffffff; border: 1px solid #c8d0d8; border-radius: 6px; padding: 7px 12px; }
QPushButton:hover { border-color: #2f7fc1; }
QPushButton:pressed { background-color: #e8eef4; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit { background-color: #ffffff; border: 1px solid #c8d0d8; border-radius: 6px; padding: 6px; }
QListWidget, QTableWidget, QTextBrowser { background-color: #ffffff; border: 1px solid #c8d0d8; border-radius: 6px; }
QHeaderView::section { background-color: #e8eef4; padding: 6px; border: none; }
QLabel { color: #1a2330; }
"""

DARK = """
QMainWindow, QWidget { background-color: #1c2330; color: #e6ebf0; font-family: "Segoe UI", "Inter", sans-serif; font-size: 13px; }
QPushButton { background-color: #2a3345; border: 1px solid #4a5568; border-radius: 6px; padding: 7px 12px; color: #e6ebf0; }
QPushButton:hover { border-color: #5b9bd5; }
QPushButton:pressed { background-color: #35415a; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit { background-color: #2a3345; border: 1px solid #4a5568; border-radius: 6px; padding: 6px; color: #e6ebf0; }
QListWidget, QTableWidget, QTextBrowser { background-color: #242c3d; border: 1px solid #4a5568; border-radius: 6px; color: #e6ebf0; }
QHeaderView::section { background-color: #2a3345; padding: 6px; border: none; color: #e6ebf0; }
QLabel { color: #e6ebf0; }
"""

SIDEBAR_LIGHT = "QListWidget { background-color: #1f3a52; color: #ffffff; border: none; font-size: 14px; } QListWidget::item { padding: 12px 10px; } QListWidget::item:selected { background-color: #2f7fc1; color: #ffffff; }"
SIDEBAR_DARK = "QListWidget { background-color: #141a26; color: #e6ebf0; border: none; font-size: 14px; } QListWidget::item { padding: 12px 10px; } QListWidget::item:selected { background-color: #2f7fc1; color: #ffffff; }"


def stylesheet(theme: str) -> str:
    return DARK if theme == "Dark" else LIGHT


def sidebar_stylesheet(theme: str) -> str:
    return SIDEBAR_DARK if theme == "Dark" else SIDEBAR_LIGHT
