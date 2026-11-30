"""PySide6 widget for the CELLNEXUS Technique Library.

The PySide6 import is guarded so that this module still imports on a
system where PySide6 is not installed; the widget class then raises a
clear error only when it is instantiated.
"""

from __future__ import annotations

try:
    from .data import CATEGORIES, TECHNIQUES, search_techniques
except ImportError:  # pragma: no cover - direct-file import fallback
    from data import CATEGORIES, TECHNIQUES, search_techniques  # type: ignore

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QComboBox,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QTextBrowser,
        QVBoxLayout,
        QWidget,
    )

    _PYSIDE6_AVAILABLE = True
except ImportError:
    _PYSIDE6_AVAILABLE = False


if _PYSIDE6_AVAILABLE:

    class TechniqueLibraryWidget(QWidget):
        """Browse, search and filter the ten cell-biology techniques."""

        def __init__(self, parent=None):
            super().__init__(parent)
            self._filtered = list(TECHNIQUES)

            root = QHBoxLayout(self)

            # --- Left: search and category filter ---
            left = QVBoxLayout()
            search_label = QLabel("Search")
            self.search_edit = QLineEdit(self)
            self.search_edit.setPlaceholderText(
                "Search by name, principle or application..."
            )
            self.search_edit.textChanged.connect(self._refresh_list)

            category_label = QLabel("Category")
            self.category_combo = QComboBox(self)
            self.category_combo.addItem("All")
            self.category_combo.addItems(CATEGORIES)
            self.category_combo.currentTextChanged.connect(self._refresh_list)

            left.addWidget(search_label)
            left.addWidget(self.search_edit)
            left.addWidget(category_label)
            left.addWidget(self.category_combo)
            left.addStretch(1)

            left_widget = QWidget(self)
            left_widget.setLayout(left)
            left_widget.setFixedWidth(240)

            # --- Middle: matching techniques ---
            self.technique_list = QListWidget(self)
            self.technique_list.setFixedWidth(280)
            self.technique_list.currentItemChanged.connect(
                self._on_selection_changed
            )

            # --- Right: full details ---
            self.detail_browser = QTextBrowser(self)
            self.detail_browser.setReadOnly(True)
            self.detail_browser.setOpenExternalLinks(False)

            root.addWidget(left_widget)
            root.addWidget(self.technique_list)
            root.addWidget(self.detail_browser, 1)

            self._refresh_list()

        # -- filtering / selection -------------------------------------
        def _refresh_list(self):
            query = self.search_edit.text()
            category = self.category_combo.currentText()
            self._filtered = search_techniques(query, category)
            self.technique_list.clear()
            for technique in self._filtered:
                item = QListWidgetItem(technique["name"])
                item.setData(Qt.UserRole, technique["id"])
                self.technique_list.addItem(item)
            if self._filtered:
                self.technique_list.setCurrentRow(0)
            else:
                self.detail_browser.setHtml(
                    "<p><i>No techniques match the current search "
                    "and category filter.</i></p>"
                )

        def _on_selection_changed(self, current, _previous=None):
            if current is None:
                return
            technique_id = current.data(Qt.UserRole)
            for technique in self._filtered:
                if technique["id"] == technique_id:
                    self.detail_browser.setHtml(self._format_technique(technique))
                    return

        # -- rendering --------------------------------------------------
        @staticmethod
        def _format_technique(technique):
            def section(title, body):
                return f"<h3>{title}</h3><p>{body}</p>"

            def list_section(title, items):
                rows = "".join(f"<li>{item}</li>" for item in items)
                return f"<h3>{title}</h3><ul>{rows}</ul>"

            workflow = "".join(
                f"<li>{step}</li>" for step in technique["workflow"]
            )
            parts = [
                f"<h2>{technique['name']}</h2>",
                f"<p><b>Category:</b> {technique['category']}<br>"
                f"<b>Relevant CELLNEXUS module:</b> "
                f"{technique['cellnexus_module']}</p>",
                section("Scientific principle", technique["principle"]),
                section("Working mechanism", technique["mechanism"]),
                f"<h3>Experimental workflow</h3><ol>{workflow}</ol>",
                section("Biological information obtained", technique["information"]),
                list_section("Applications", technique["applications"]),
                list_section("Advantages", technique["advantages"]),
                list_section("Limitations", technique["limitations"]),
                list_section(
                    "Computational opportunities",
                    technique["computational_opportunities"],
                ),
            ]
            return "".join(parts)

else:  # PySide6 is not installed.

    class TechniqueLibraryWidget:  # type: ignore[no-redef]
        """Stub used when PySide6 is unavailable.

        Raises a clear error only on instantiation, so importing this
        module (and the data it carries) still works.
        """

        def __init__(self, *args, **kwargs):
            raise ImportError(
                "PySide6 is required to display the Technique Library. "
                "Install it with: pip install PySide6"
            )
