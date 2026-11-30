"""Home dashboard widget for CELLNEXUS.

Shows the CELLNEXUS introduction, module navigation and recent
projects. No fake statistics are displayed: with no history the
empty state is shown. PySide6 is guarded (see research_studio widget).
"""
from __future__ import annotations

try:
    from PySide6.QtCore import Qt, Signal
    from PySide6.QtWidgets import (
        QLabel, QListWidget, QListWidgetItem, QPushButton,
        QVBoxLayout, QHBoxLayout, QWidget,
    )
    _QT_AVAILABLE = True
except ImportError:
    _QT_AVAILABLE = False
    QWidget = object  # type: ignore[assignment]
    Signal = None  # type: ignore[assignment]

__all__ = ["HomeWidget"]

EMPTY_STATE = "No projects yet — create one in Research Studio."
TAGLINE = "Connecting Cellular Data Through Computation."


class HomeWidget(QWidget):
    """No-arg dashboard.

    Attributes the main shell can connect:
      - quick_image, quick_genomic, quick_math: QPushButtons
      - nav_techniques, nav_studio: QPushButtons
      - navigate_requested: Signal(str) emitting a module key, or None
        when PySide6 is unavailable
      - navigate_callback: plain callable attribute, set via
        set_navigate_callback(); called with the module key on clicks.
    Method: refresh_recent(projects_list)
    """

    # Emitted with a module key: image / genomic / math / techniques / studio
    if _QT_AVAILABLE:
        navigate_requested = Signal(str)

    def __init__(self, parent=None):
        if not _QT_AVAILABLE:
            raise RuntimeError(
                "PySide6 is required for the CELLNEXUS GUI. "
                "Install it with: pip install PySide6")
        super().__init__(parent)
        self.navigate_callback = None
        self._build_ui()

    def set_navigate_callback(self, callback):
        """Set a plain callable called with the module key on navigation."""
        self.navigate_callback = callback

    def _navigate(self, key: str):
        if self.navigate_callback is not None:
            try:
                self.navigate_callback(key)
            except Exception:
                pass
        try:
            self.navigate_requested.emit(key)
        except Exception:
            pass

    def _build_ui(self):
        layout = QVBoxLayout(self)

        title = QLabel("CELLNEXUS")
        title.setStyleSheet("font-size: 28px; font-weight: bold;")
        layout.addWidget(title)
        layout.addWidget(QLabel(TAGLINE))
        intro = QLabel(
            "CELLNEXUS connects conventional cell biology techniques with "
            "computational, mathematical, statistical and genomic analysis. "
            "Open an image, a single-cell dataset, or a growth-curve dataset "
            "and analyse it locally — no cloud service is required.")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        layout.addWidget(QLabel("Modules"))
        nav_row = QHBoxLayout()
        self.quick_image = QPushButton("Image Lab")
        self.quick_image.clicked.connect(lambda: self._navigate("image"))
        self.quick_genomic = QPushButton("Genomic Lab")
        self.quick_genomic.clicked.connect(lambda: self._navigate("genomic"))
        self.quick_math = QPushButton("Mathematical Lab")
        self.quick_math.clicked.connect(lambda: self._navigate("math"))
        self.nav_techniques = QPushButton("Technique Library")
        self.nav_techniques.clicked.connect(lambda: self._navigate("techniques"))
        self.nav_studio = QPushButton("Research Studio")
        self.nav_studio.clicked.connect(lambda: self._navigate("studio"))
        for btn in (self.quick_image, self.quick_genomic, self.quick_math,
                    self.nav_techniques, self.nav_studio):
            nav_row.addWidget(btn)
        layout.addLayout(nav_row)

        # quick_image / quick_genomic / quick_math above are the quick-access
        # buttons: they open Image Lab, Genomic Lab and Mathematical Lab.
        layout.addWidget(QLabel("Recent Projects"))
        self.recent_list = QListWidget()
        layout.addWidget(self.recent_list)
        self.empty_label = QLabel(EMPTY_STATE)
        layout.addWidget(self.empty_label)
        self.refresh_recent([])

    def refresh_recent(self, projects_list):
        """Refresh the recent-projects list.

        Accepts (name, path, updated_at) tuples (as from
        core.projects.list_projects), Project objects, or dicts.
        """
        self.recent_list.clear()
        items = list(projects_list or [])
        self.empty_label.setVisible(not items)
        self.recent_list.setVisible(bool(items))
        for entry in items:
            if isinstance(entry, tuple) and len(entry) >= 3:
                name, _path, updated = entry[0], entry[1], entry[2]
                text = f"{name}  ({updated})"
            elif isinstance(entry, dict):
                text = f"{entry.get('name', '')}  ({entry.get('updated_at', '')})"
            else:  # Project-like object
                text = f"{getattr(entry, 'name', '')}  ({getattr(entry, 'updated_at', '')})"
            self.recent_list.addItem(QListWidgetItem(text))
