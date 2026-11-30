#!/usr/bin/env python3
"""CELLNEXUS — Connecting Cellular Data Through Computation.

Local desktop application (PySide6). Launches the sidebar shell and
connects all seven modules: Home, Technique Library, Image Lab,
Genomic Lab, Mathematical Lab, Research Studio, Settings & About.

Usage:
    python main.py            # launch the GUI
    python main.py --check    # headless check: import core + modules, no GUI
    python main.py --help     # this help

If PySide6 is missing, the GUI cannot start; --check still verifies
the analysis engines, and the error message tells you how to install it.
"""
from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.versions import CELLNEXUS_VERSION, get_versions  # noqa: E402


def headless_check() -> int:
    """Import and smoke-test the core engines without a GUI."""
    print(f"CELLNEXUS {CELLNEXUS_VERSION} — headless check")
    for name, ver in get_versions().items():
        print(f"  {name}: {ver}")
    try:
        from core import genomics, image_analysis, models, projects  # noqa: F401
        from modules.technique_library.data import TECHNIQUES

        assert len(TECHNIQUES) == 10, "Technique Library must have 10 techniques"
        # Synthetic growth fit (known parameters, low noise)
        df, true_params = models.generate_synthetic(
            "logistic", N0=100, r=0.35, K=8000, noise=0.02, seed=42
        )
        fit = models.fit_logistic(df)
        ok = models.validate_fit_on_synthetic(true_params, fit, tol=0.15)
        print(f"  logistic fit recovered within 15%: {ok['recovered_within_tol']} "
              f"(r={fit['params']['r']:.3f} vs true 0.350)")
        # Synthetic image segmentation
        import numpy as np

        rng = np.random.default_rng(0)
        img = np.zeros((200, 200), dtype=np.uint8)
        yy, xx = np.mgrid[:200, :200]
        for cy, cx in [(50, 50), (50, 150), (150, 50), (150, 150), (100, 100)]:
            img[((yy - cy) ** 2 + (xx - cx) ** 2) < 15**2] = 200
        img = np.clip(img.astype(int) + rng.integers(0, 10, img.shape), 0, 255).astype(np.uint8)
        labelled = image_analysis.segment(img, method="otsu")
        meas = image_analysis.measure_objects(labelled, img)
        print(f"  image segmentation found {len(meas)} objects (expected 5)")
        assert len(meas) == 5
        print("Headless check PASSED.")
        return 0
    except Exception:
        traceback.print_exc()
        print("Headless check FAILED.")
        return 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="CELLNEXUS — computational cell biology")
    parser.add_argument("--check", action="store_true", help="headless core check, no GUI")
    args = parser.parse_args(argv)

    if args.check:
        return headless_check()

    try:
        from PySide6.QtCore import QSettings, Qt
        from PySide6.QtWidgets import (
            QApplication, QLabel, QListWidget, QListWidgetItem, QMainWindow,
            QSplitter, QStackedWidget, QVBoxLayout, QWidget,
        )
    except ImportError:
        print("CELLNEXUS needs PySide6 for its desktop interface.", file=sys.stderr)
        print("Install it with:", file=sys.stderr)
        print("  pip install -r requirements.txt", file=sys.stderr)
        print("Or run the headless check (analysis engines only):", file=sys.stderr)
        print("  python main.py --check", file=sys.stderr)
        return 2

    from core.projects import list_projects
    from modules.genomic_lab import GenomicLabWidget
    from modules.home import HomeWidget
    from modules.image_lab import ImageLabWidget
    from modules.mathematical_lab import MathematicalLabWidget
    from modules.research_studio import ResearchStudioWidget, default_projects_dir
    from modules.settings import SettingsWidget
    from modules.technique_library import TechniqueLibraryWidget
    from ui.styles import sidebar_stylesheet, stylesheet

    app = QApplication(sys.argv)
    app.setApplicationName("CELLNEXUS")
    app.setOrganizationName("CELLNEXUS")

    settings = QSettings("CELLNEXUS", "CELLNEXUS")
    theme = str(settings.value("theme", "Light"))

    # Pages: (key, sidebar label, widget factory)
    pages = [
        ("home", "Home Dashboard", HomeWidget),
        ("techniques", "Technique Library", TechniqueLibraryWidget),
        ("image", "Image Lab", ImageLabWidget),
        ("genomic", "Genomic Lab", GenomicLabWidget),
        ("math", "Mathematical Lab", MathematicalLabWidget),
        ("studio", "Research Studio", ResearchStudioWidget),
        ("settings", "Settings and About", SettingsWidget),
    ]

    window = QMainWindow()
    window.setWindowTitle(f"CELLNEXUS {CELLNEXUS_VERSION} — Connecting Cellular Data Through Computation")
    window.resize(1280, 820)

    sidebar = QListWidget()
    sidebar.setStyleSheet(sidebar_stylesheet(theme))
    stack = QStackedWidget()
    widgets = {}

    for key, label, factory in pages:
        sidebar.addItem(QListWidgetItem(label))
        try:
            widget = factory()
        except Exception as exc:  # never let one module kill the shell
            widget = QLabel(
                f"{label} could not be started.\n\n{exc}\n\n"
                "The other modules remain usable. See the README for "
                "the missing dependency."
            )
            widget.setWordWrap(True)
        widgets[key] = widget
        stack.addWidget(widget)

    def show_page(index: int):
        stack.setCurrentIndex(index)
        if index == 0:  # Home: refresh recent projects
            home = widgets.get("home")
            try:
                home.refresh_recent(list_projects(default_projects_dir()))
            except Exception:
                pass

    def navigate(key: str):
        order = [k for k, _, _ in pages]
        if key in order:
            idx = order.index(key)
            sidebar.setCurrentRow(idx)
            show_page(idx)

    home = widgets.get("home")
    if hasattr(home, "set_navigate_callback"):
        home.set_navigate_callback(navigate)
    if hasattr(home, "navigate_requested"):
        try:
            home.navigate_requested.connect(navigate)
        except Exception:
            pass

    sidebar.currentRowChanged.connect(show_page)
    sidebar.setCurrentRow(0)

    splitter = QSplitter(Qt.Orientation.Horizontal)
    sidebar.setFixedWidth(220)
    splitter.addWidget(sidebar)
    splitter.addWidget(stack)
    splitter.setStretchFactor(0, 0)
    splitter.setStretchFactor(1, 1)
    window.setCentralWidget(splitter)

    def apply_theme(new_theme: str):
        nonlocal theme
        theme = new_theme
        settings.setValue("theme", new_theme)
        app.setStyleSheet(stylesheet(new_theme))
        sidebar.setStyleSheet(sidebar_stylesheet(new_theme))

    app.setStyleSheet(stylesheet(theme))
    settings_widget = widgets.get("settings")
    if hasattr(settings_widget, "set_theme_callback"):
        try:
            settings_widget.set_theme_callback(apply_theme)
        except Exception:
            pass
    if hasattr(settings_widget, "theme_changed"):
        try:
            settings_widget.theme_changed.connect(apply_theme)
        except Exception:
            pass

    show_page(0)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
