"""Settings & About widget for CELLNEXUS.

Theme preference persisted in QSettings under CELLNEXUS, About section
with version / purpose / limitations, library versions table, and a
button to open the projects folder. PySide6 is guarded.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

try:
    from PySide6.QtCore import QSettings, QUrl, Signal
    try:
        # Qt6: QDesktopServices lives in QtGui
        from PySide6.QtGui import QDesktopServices
    except ImportError:  # Qt5-style location, kept as fallback
        from PySide6.QtDesktopServices import QDesktopServices
    from PySide6.QtWidgets import (
        QComboBox, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
        QVBoxLayout, QWidget,
    )
    _QT_AVAILABLE = True
except ImportError:
    _QT_AVAILABLE = False
    QWidget = object  # type: ignore[assignment]
    Signal = None  # type: ignore[assignment]

try:
    from core.versions import CELLNEXUS_VERSION, get_versions
except ImportError:
    _ROOT = Path(__file__).resolve().parents[2]
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from core.versions import CELLNEXUS_VERSION, get_versions  # noqa: E402

__all__ = ["SettingsWidget", "default_projects_dir"]

THEMES = ["Light", "Dark", "System"]


def default_projects_dir() -> Path:
    env = os.environ.get("CELLNEXUS_PROJECTS_DIR")
    if env:
        return Path(env).expanduser()
    return Path(__file__).resolve().parents[2] / "data" / "projects"


class SettingsWidget(QWidget):
    """No-arg settings widget.

    Theme is persisted via QSettings("CELLNEXUS", "CELLNEXUS") under the
    key ``theme``. The shell can connect ``theme_changed`` (Signal(str))
    or set ``theme_changed_callback`` / ``set_theme_callback(cb)``.
    """

    if _QT_AVAILABLE:
        theme_changed = Signal(str)

    def __init__(self, projects_dir=None, parent=None):
        if not _QT_AVAILABLE:
            raise RuntimeError(
                "PySide6 is required for the CELLNEXUS GUI. "
                "Install it with: pip install PySide6")
        super().__init__(parent)
        self.projects_dir = Path(projects_dir) if projects_dir else default_projects_dir()
        self.theme_changed_callback = None
        self._settings = QSettings("CELLNEXUS", "CELLNEXUS")
        self._build_ui()
        self._load_theme()

    def set_theme_callback(self, callback):
        self.theme_changed_callback = callback

    # -- UI ------------------------------------------------------------
    def _build_ui(self):
        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("Settings"))

        layout.addWidget(QLabel("Theme"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(THEMES)
        self.theme_combo.currentTextChanged.connect(self._on_theme_changed)
        layout.addWidget(self.theme_combo)

        layout.addWidget(QLabel("About CELLNEXUS"))
        about = QLabel(
            f"CELLNEXUS {CELLNEXUS_VERSION}\n"
            "Connecting Cellular Data Through Computation.\n\n"
            "Purpose: a modular scientific platform connecting conventional "
            "cell biology techniques with computational, mathematical, "
            "statistical and genomic analysis, running locally on your "
            "desktop with no mandatory cloud service.\n\n"
            "Limitations: CELLNEXUS is a computational analysis framework, "
            "not a new experimental technique. It does not replace laboratory "
            "experiments and cannot overcome limitations caused by poor sample "
            "preparation, experimental design, or reagent specificity. "
            "Object-level measurements are object-level measurements unless "
            "segmentation has been verified to represent individual cells, "
            "and synthetic data must never be presented as experimental data.")
        about.setWordWrap(True)
        layout.addWidget(about)

        layout.addWidget(QLabel("Library Versions"))
        self.versions_table = QTableWidget()
        self.versions_table.setColumnCount(2)
        self.versions_table.setHorizontalHeaderLabels(["Library", "Version"])
        self._refresh_versions()
        layout.addWidget(self.versions_table)

        self.open_projects_btn = QPushButton("Open Projects Folder")
        self.open_projects_btn.clicked.connect(self.open_projects_folder)
        layout.addWidget(self.open_projects_btn)
        layout.addStretch(1)

    def _refresh_versions(self):
        versions = get_versions()
        self.versions_table.setRowCount(len(versions))
        for row, key in enumerate(sorted(versions)):
            self.versions_table.setItem(row, 0, QTableWidgetItem(str(key)))
            self.versions_table.setItem(row, 1, QTableWidgetItem(str(versions[key])))

    # -- theme -----------------------------------------------------------
    def _load_theme(self):
        saved = self._settings.value("theme", "System")
        if saved in THEMES:
            self.theme_combo.blockSignals(True)
            self.theme_combo.setCurrentText(saved)
            self.theme_combo.blockSignals(False)

    def current_theme(self) -> str:
        return self.theme_combo.currentText()

    def _on_theme_changed(self, theme: str):
        self._settings.setValue("theme", theme)
        self._settings.sync()
        if self.theme_changed_callback is not None:
            try:
                self.theme_changed_callback(theme)
            except Exception:
                pass
        try:
            self.theme_changed.emit(theme)
        except Exception:
            pass

    # -- projects folder -------------------------------------------------
    def open_projects_folder(self):
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        url = QUrl.fromLocalFile(str(self.projects_dir))
        if not QDesktopServices.openUrl(url):
            # Fallback for platforms where the desktop service fails.
            try:
                if sys.platform.startswith("linux"):
                    subprocess.Popen(["xdg-open", str(self.projects_dir)])
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", str(self.projects_dir)])
                else:
                    os.startfile(str(self.projects_dir))  # noqa: S606
            except Exception:
                pass
