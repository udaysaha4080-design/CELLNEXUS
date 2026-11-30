"""Image Lab GUI widget for CELLNEXUS.

Desktop microscopy image analysis: open an image, preprocess it,
segment it (Otsu / global / adaptive / watershed, plus Cellpose when
installed), measure objects, view histograms, validate against a
ground-truth mask, and export results.

The PySide6 import is guarded: importing this module never fails
without PySide6 — instantiating :class:`ImageLabWidget` then raises a
clear RuntimeError explaining how to install it.

Image views are QLabel widgets rendered through matplotlib (Agg), so
no Qt-specific matplotlib backend is required.

Analysis runs synchronously. To avoid freezing the UI on huge files,
images larger than 16 megapixels (or with a side over 4000 px) are
downscaled on load, with a warning shown to the user.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

# --- core engine import (works regardless of how the package is run) ---
try:
    from core.image_analysis import (  # type: ignore
        background_correct,
        cellpose_segment,
        enhance_contrast,
        export_measurements,
        gaussian_smooth,
        load_image,
        measure_objects,
        median_filter,
        otsu_threshold,
        preprocess,
        save_mask,
        save_overlay,
        segment,
        to_grayscale,
        validate_segmentation,
    )
except ImportError:  # e.g. running from inside modules/ without CELLNEXUS on path
    _ROOT = Path(__file__).resolve().parents[2]
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from core.image_analysis import (  # type: ignore
        background_correct,
        cellpose_segment,
        enhance_contrast,
        export_measurements,
        gaussian_smooth,
        load_image,
        measure_objects,
        median_filter,
        otsu_threshold,
        preprocess,
        save_mask,
        save_overlay,
        segment,
        to_grayscale,
        validate_segmentation,
    )

__all__ = ["ImageLabWidget"]

_MAX_PIXELS = 16_000_000
_MAX_SIDE = 4000
_DOWNSCALE_SIDE = 2000

try:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPixmap
    from PySide6.QtWidgets import (
        QCheckBox,
        QComboBox,
        QDoubleSpinBox,
        QFileDialog,
        QGroupBox,
        QHBoxLayout,
        QLabel,
        QMessageBox,
        QPushButton,
        QScrollArea,
        QSlider,
        QSpinBox,
        QSplitter,
        QTabWidget,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )

    _PYSIDE6_ERROR = None
except Exception as _exc:  # PySide6 not installed in this environment
    _PYSIDE6_ERROR = _exc


if _PYSIDE6_ERROR is not None:

    class ImageLabWidget:  # type: ignore[no-redef]
        """Stub used when PySide6 is unavailable.

        Importing the module succeeds; creating the widget raises a
        clear error instead of an ImportError at import time.
        """

        def __init__(self, *args, **kwargs):
            raise RuntimeError(
                "PySide6 is required for the Image Lab GUI. Install it with "
                "'pip install PySide6' and restart CELLNEXUS. The core "
                "analysis engine (core.image_analysis) works without it."
            )

else:

    def _render_array_pixmap(arr, title="", cmap="gray", overlay_labelled=None):
        """Render a numpy array to a QPixmap via matplotlib (Agg)."""
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np

        fig, ax = plt.subplots(figsize=(5, 5))
        a = np.asarray(arr)
        if a.ndim == 2:
            ax.imshow(a, cmap=cmap)
        else:
            ax.imshow(a)
        if overlay_labelled is not None:
            lab = np.asarray(overlay_labelled)
            if np.any(lab > 0):
                masked = np.ma.masked_where(lab == 0, lab)
                ax.imshow(masked, cmap="jet", alpha=0.45, interpolation="nearest")
        ax.set_title(title)
        ax.set_axis_off()
        fig.tight_layout(pad=0.5)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=110)
        plt.close(fig)
        pix = QPixmap()
        pix.loadFromData(buf.getvalue(), "PNG")
        return pix

    def _render_hist_pixmap(values, title, xlabel):
        """Render a histogram to a QPixmap via matplotlib (Agg)."""
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np

        vals = np.asarray(values, dtype=float)
        vals = vals[np.isfinite(vals)]
        fig, ax = plt.subplots(figsize=(5, 3.5))
        if vals.size:
            ax.hist(vals, bins=min(30, max(5, int(np.sqrt(vals.size)) + 1)))
        ax.set_title(title)
        ax.set_xlabel(xlabel)
        ax.set_ylabel("Count")
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=110)
        plt.close(fig)
        pix = QPixmap()
        pix.loadFromData(buf.getvalue(), "PNG")
        return pix

    class ImageLabWidget(QWidget):
        """Microscopy image analysis widget (no-arg constructor)."""

        def __init__(self):
            super().__init__()
            self._img = None            # original image (uint8, gray or RGB)
            self._gray = None           # grayscale version
            self._preprocessed = None   # preprocessed grayscale
            self._labelled = None       # int labelled array
            self._df = None             # measurements DataFrame
            self._truth_mask = None     # bool ground-truth mask
            self._current_path = None
            self._build_ui()

        # -- UI construction ------------------------------------------------
        def _build_ui(self):
            main = QVBoxLayout(self)

            # Toolbar
            toolbar = QHBoxLayout()
            self.open_btn = QPushButton("Open Image…")
            self.open_btn.clicked.connect(self._open_image)
            self.run_btn = QPushButton("Run Analysis")
            self.run_btn.clicked.connect(self._run_analysis)
            self.export_csv_btn = QPushButton("Export CSV")
            self.export_csv_btn.clicked.connect(self._export_csv)
            self.export_mask_btn = QPushButton("Export Mask")
            self.export_mask_btn.clicked.connect(self._export_mask)
            self.export_overlay_btn = QPushButton("Export Overlay")
            self.export_overlay_btn.clicked.connect(self._export_overlay)
            for b in (self.open_btn, self.run_btn, self.export_csv_btn,
                      self.export_mask_btn, self.export_overlay_btn):
                toolbar.addWidget(b)
            toolbar.addStretch(1)
            main.addLayout(toolbar)

            splitter = QSplitter(Qt.Horizontal)
            main.addWidget(splitter, 1)

            # ---- Left: controls ----
            controls = QWidget()
            clayout = QVBoxLayout(controls)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(controls)
            scroll.setMinimumWidth(300)
            splitter.addWidget(scroll)

            # Preprocessing
            pre = QGroupBox("Preprocessing")
            pl = QVBoxLayout(pre)
            self.grayscale_cb = QCheckBox("Convert to grayscale")
            self.grayscale_cb.setChecked(True)
            pl.addWidget(self.grayscale_cb)
            pl.addWidget(QLabel("Gaussian sigma:"))
            self.gaussian_spin = QDoubleSpinBox()
            self.gaussian_spin.setRange(0.0, 10.0)
            self.gaussian_spin.setSingleStep(0.5)
            self.gaussian_spin.setValue(1.0)
            pl.addWidget(self.gaussian_spin)
            pl.addWidget(QLabel("Median filter size (0 = off):"))
            self.median_spin = QSpinBox()
            self.median_spin.setRange(0, 9)
            self.median_spin.setSingleStep(2)
            self.median_spin.setValue(0)
            pl.addWidget(self.median_spin)
            self.contrast_cb = QCheckBox("Contrast enhancement (histogram equalisation)")
            pl.addWidget(self.contrast_cb)
            self.background_cb = QCheckBox("Background correction")
            pl.addWidget(self.background_cb)
            clayout.addWidget(pre)

            # Segmentation
            seg = QGroupBox("Segmentation")
            sl = QVBoxLayout(seg)
            sl.addWidget(QLabel("Method:"))
            self.method_combo = QComboBox()
            self.method_combo.addItems(["Otsu", "Global", "Adaptive", "Watershed"])
            sl.addWidget(self.method_combo)
            sl.addWidget(QLabel("Threshold (Global method; Otsu computes its own):"))
            thresh_row = QHBoxLayout()
            self.threshold_slider = QSlider(Qt.Horizontal)
            self.threshold_slider.setRange(0, 255)
            self.threshold_slider.setValue(127)
            self.threshold_spin = QSpinBox()
            self.threshold_spin.setRange(0, 255)
            self.threshold_spin.setValue(127)
            self.threshold_slider.valueChanged.connect(self.threshold_spin.setValue)
            self.threshold_spin.valueChanged.connect(self.threshold_slider.setValue)
            thresh_row.addWidget(self.threshold_slider, 1)
            thresh_row.addWidget(self.threshold_spin)
            sl.addLayout(thresh_row)
            clayout.addWidget(seg)

            # Calibration
            cal = QGroupBox("Pixel calibration")
            cal_l = QVBoxLayout(cal)
            cal_l.addWidget(QLabel("Pixel size (µm/px):"))
            self.pixel_spin = QDoubleSpinBox()
            self.pixel_spin.setRange(0.0, 1000.0)
            self.pixel_spin.setDecimals(3)
            self.pixel_spin.setSingleStep(0.1)
            self.pixel_spin.setValue(0.0)
            self.pixel_spin.setSuffix(" µm/px")
            cal_l.addWidget(self.pixel_spin)
            cal_l.addWidget(QLabel(
                "0 = uncalibrated. µm columns appear in the measurements "
                "table only when a pixel size is set."
            ))
            clayout.addWidget(cal)

            # Validation
            val = QGroupBox("Validation (ground truth)")
            vl = QVBoxLayout(val)
            self.load_truth_btn = QPushButton("Load Ground-Truth Mask…")
            self.load_truth_btn.clicked.connect(self._load_truth)
            vl.addWidget(self.load_truth_btn)
            self.validate_btn = QPushButton("Compute IoU / Dice / Precision / Recall")
            self.validate_btn.clicked.connect(self._compute_validation)
            vl.addWidget(self.validate_btn)
            self.validation_label = QLabel("No ground-truth mask loaded.")
            self.validation_label.setWordWrap(True)
            vl.addWidget(self.validation_label)
            clayout.addWidget(val)

            self.status_label = QLabel("No image loaded. Open a PNG, JPG or TIFF image to begin.")
            self.status_label.setWordWrap(True)
            clayout.addWidget(self.status_label)
            clayout.addStretch(1)

            # ---- Right: results ----
            self.tabs = QTabWidget()
            splitter.addWidget(self.tabs)
            splitter.setStretchFactor(0, 0)
            splitter.setStretchFactor(1, 1)

            # Images tab: 2x2 views
            images_tab = QWidget()
            grid = QVBoxLayout(images_tab)
            row1 = QHBoxLayout()
            row2 = QHBoxLayout()
            self.orig_label = QLabel("Original")
            self.preproc_label = QLabel("Preprocessed")
            self.mask_label = QLabel("Mask")
            self.overlay_label = QLabel("Overlay")
            for lab in (self.orig_label, self.preproc_label,
                        self.mask_label, self.overlay_label):
                lab.setAlignment(Qt.AlignCenter)
                lab.setMinimumSize(200, 200)
                lab.setStyleSheet("border: 1px solid #888; background: #222; color: #ddd;")
                lab.setScaledContents(False)
            row1.addWidget(self.orig_label)
            row1.addWidget(self.preproc_label)
            row2.addWidget(self.mask_label)
            row2.addWidget(self.overlay_label)
            grid.addLayout(row1)
            grid.addLayout(row2)
            self.tabs.addTab(images_tab, "Images")

            # Measurements tab
            self.table = QTableWidget(0, 0)
            self.tabs.addTab(self.table, "Measurements")

            # Histograms tab
            hist_tab = QWidget()
            hl = QHBoxLayout(hist_tab)
            self.area_hist_label = QLabel("Area histogram — run an analysis first.")
            self.circ_hist_label = QLabel("Circularity histogram — run an analysis first.")
            for lab in (self.area_hist_label, self.circ_hist_label):
                lab.setAlignment(Qt.AlignCenter)
                lab.setMinimumSize(200, 200)
                lab.setStyleSheet("border: 1px solid #888;")
            hl.addWidget(self.area_hist_label)
            hl.addWidget(self.circ_hist_label)
            self.tabs.addTab(hist_tab, "Histograms")

        # -- helpers ---------------------------------------------------------
        def _set_status(self, msg):
            self.status_label.setText(msg)

        def _maybe_downscale(self, img):
            """Downscale oversized images so analysis does not freeze the UI."""
            import numpy as np
            from PIL import Image

            h, w = img.shape[:2]
            if h * w <= _MAX_PIXELS and max(h, w) <= _MAX_SIDE:
                return img, False
            scale = min(_DOWNSCALE_SIDE / max(h, w), 1.0)
            new_w, new_h = max(1, int(w * scale)), max(1, int(h * scale))
            pil = Image.fromarray(img)
            pil = pil.resize((new_w, new_h), Image.LANCZOS)
            return np.asarray(pil), True

        # -- actions ---------------------------------------------------------
        def _open_image(self):
            path, _ = QFileDialog.getOpenFileName(
                self, "Open microscopy image", "",
                "Images (*.png *.jpg *.jpeg *.tif *.tiff)",
            )
            if not path:
                return
            try:
                img = load_image(path)
            except (FileNotFoundError, ValueError) as exc:
                QMessageBox.warning(self, "Could not open image", str(exc))
                self._set_status(f"Could not open image: {exc}")
                return
            img, downscaled = self._maybe_downscale(img)
            self._img = img
            self._current_path = path
            self._gray = to_grayscale(img)
            self._preprocessed = None
            self._labelled = None
            self._df = None
            self._truth_mask = None
            self.validation_label.setText("No ground-truth mask loaded.")
            self.orig_label.setPixmap(_render_array_pixmap(img, "Original"))
            self.preproc_label.setText("Preprocessed — run an analysis.")
            self.mask_label.setText("Mask — run an analysis.")
            self.overlay_label.setText("Overlay — run an analysis.")
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            msg = f"Loaded {Path(path).name} ({img.shape[1]}×{img.shape[0]} px)."
            if downscaled:
                msg += (f" Image was downscaled to {img.shape[1]}×{img.shape[0]} px "
                        "because the original was very large.")
                QMessageBox.information(
                    self, "Image downscaled",
                    "The image was very large, so it was downscaled to "
                    f"{img.shape[1]}×{img.shape[0]} px to keep analysis responsive.")
            self._set_status(msg + " Press Run Analysis.")

        def _run_analysis(self):
            if self._img is None:
                QMessageBox.information(self, "No image", "Open an image first.")
                self._set_status("No image loaded. Open an image first.")
                return
            try:
                pre = preprocess(
                    self._img,
                    grayscale=self.grayscale_cb.isChecked(),
                    gaussian_sigma=self.gaussian_spin.value(),
                    median_size=self.median_spin.value(),
                    contrast=self.contrast_cb.isChecked(),
                    background=self.background_cb.isChecked(),
                )
                self._preprocessed = pre
                method = self.method_combo.currentText().lower()
                kw = {}
                if method == "adaptive":
                    kw = {"block": 51, "offset": 10.0}
                labelled = segment(
                    pre, method=method,
                    threshold=self.threshold_spin.value(), **kw,
                )
                self._labelled = labelled
                pixel_size = self.pixel_spin.value()
                pixel_size = pixel_size if pixel_size > 0 else None
                df = measure_objects(labelled, pre, pixel_size_um=pixel_size)
                self._df = df
            except ValueError as exc:
                QMessageBox.warning(self, "Analysis failed", str(exc))
                self._set_status(f"Analysis failed: {exc}")
                return
            except Exception as exc:  # never crash the whole app on bad input
                QMessageBox.warning(self, "Analysis failed", f"Unexpected error: {exc}")
                self._set_status(f"Analysis failed: {exc}")
                return

            # Views
            self.preproc_label.setPixmap(_render_array_pixmap(pre, "Preprocessed"))
            mask = self._labelled > 0
            self.mask_label.setPixmap(_render_array_pixmap(
                (mask.astype("uint8")) * 255, "Segmentation mask"))
            self.overlay_label.setPixmap(_render_array_pixmap(
                pre, "Overlay", overlay_labelled=self._labelled))

            # Table
            self._populate_table(df)

            # Histograms
            if df is not None and not df.empty:
                self.area_hist_label.setPixmap(_render_hist_pixmap(
                    df["area_px"].to_numpy(), "Area distribution", "Area (px)"))
                self.circ_hist_label.setPixmap(_render_hist_pixmap(
                    df["circularity"].to_numpy(), "Circularity distribution", "Circularity"))
            else:
                self.area_hist_label.setText("No objects detected.")
                self.circ_hist_label.setText("No objects detected.")

            extra = ""
            if method == "otsu":
                try:
                    t, _ = otsu_threshold(pre)
                    extra = f" Otsu threshold = {t:.0f}."
                except ValueError:
                    pass
            n = 0 if df is None else len(df)
            self._set_status(
                f"Analysis complete: {n} object(s) detected "
                f"({method}).{extra} Measurements are object-level; they are "
                "cell measurements only if segmentation was verified to "
                "represent individual cells."
            )

        def _populate_table(self, df):
            import numpy as np

            self.table.clear()
            if df is None or df.empty:
                self.table.setRowCount(0)
                self.table.setColumnCount(0)
                return
            self.table.setRowCount(len(df))
            self.table.setColumnCount(len(df.columns))
            self.table.setHorizontalHeaderLabels([str(c) for c in df.columns])
            for r, (_, row) in enumerate(df.iterrows()):
                for c, val in enumerate(row):
                    if isinstance(val, (int, np.integer)):
                        text = str(int(val))
                    elif isinstance(val, (float, np.floating)):
                        text = f"{float(val):.3f}"
                    else:
                        text = str(val)
                    self.table.setItem(r, c, QTableWidgetItem(text))
            self.table.resizeColumnsToContents()

        # -- exports ---------------------------------------------------------
        def _export_csv(self):
            if self._df is None or self._df.empty:
                QMessageBox.information(self, "Nothing to export",
                                        "Run an analysis first — there are no measurements yet.")
                return
            path, _ = QFileDialog.getSaveFileName(
                self, "Export measurements", "measurements.csv", "CSV (*.csv)")
            if not path:
                return
            try:
                export_measurements(self._df, path)
            except Exception as exc:
                QMessageBox.warning(self, "Export failed", str(exc))
                return
            self._set_status(f"Measurements exported to {path}")

        def _export_mask(self):
            if self._labelled is None:
                QMessageBox.information(self, "Nothing to export",
                                        "Run an analysis first — there is no mask yet.")
                return
            path, _ = QFileDialog.getSaveFileName(
                self, "Export mask", "mask.png", "PNG (*.png);;TIFF (*.tif *.tiff)")
            if not path:
                return
            try:
                save_mask(self._labelled > 0, path)
            except Exception as exc:
                QMessageBox.warning(self, "Export failed", str(exc))
                return
            self._set_status(f"Mask exported to {path}")

        def _export_overlay(self):
            if self._labelled is None or self._preprocessed is None:
                QMessageBox.information(self, "Nothing to export",
                                        "Run an analysis first — there is no overlay yet.")
                return
            path, _ = QFileDialog.getSaveFileName(
                self, "Export overlay", "overlay.png", "PNG (*.png);;TIFF (*.tif *.tiff)")
            if not path:
                return
            try:
                save_overlay(self._preprocessed, self._labelled, path)
            except Exception as exc:
                QMessageBox.warning(self, "Export failed", str(exc))
                return
            self._set_status(f"Overlay exported to {path}")

        # -- validation ------------------------------------------------------
        def _load_truth(self):
            path, _ = QFileDialog.getOpenFileName(
                self, "Load ground-truth mask", "",
                "Images (*.png *.jpg *.jpeg *.tif *.tiff)",
            )
            if not path:
                return
            try:
                truth = load_image(path)
                truth_gray = to_grayscale(truth)
            except (FileNotFoundError, ValueError) as exc:
                QMessageBox.warning(self, "Could not load mask", str(exc))
                return
            if self._img is not None and truth_gray.shape != self._gray.shape:
                QMessageBox.warning(
                    self, "Shape mismatch",
                    f"Ground-truth mask shape {truth_gray.shape} does not match "
                    f"image shape {self._gray.shape}. Validation needs matching shapes.")
                return
            self._truth_mask = truth_gray > 0
            self.validation_label.setText(
                f"Ground-truth mask loaded from {Path(path).name}. "
                "Press 'Compute IoU / Dice / Precision / Recall'.")
            self._set_status("Ground-truth mask loaded.")

        def _compute_validation(self):
            if self._truth_mask is None:
                self.validation_label.setText(
                    "No ground-truth mask loaded — load one first "
                    "(Validation → Load Ground-Truth Mask).")
                QMessageBox.information(
                    self, "No ground-truth mask",
                    "Load a ground-truth mask first. Validation metrics are "
                    "only computed against a real annotated mask — they are "
                    "never fabricated.")
                return
            if self._labelled is None:
                QMessageBox.information(self, "No segmentation",
                                        "Run an analysis first so there is a "
                                        "predicted mask to validate.")
                return
            try:
                res = validate_segmentation(self._labelled > 0, self._truth_mask)
            except ValueError as exc:
                self.validation_label.setText(f"Validation failed: {exc}")
                QMessageBox.warning(self, "Validation failed", str(exc))
                return
            self.validation_label.setText(
                f"IoU: {res['iou']:.3f}   Dice: {res['dice']:.3f}\n"
                f"Precision: {res['precision']:.3f}   Recall: {res['recall']:.3f}\n"
                f"Counting error: {res['counting_error']:.3f} "
                f"(predicted {res['n_pred']} vs truth {res['n_truth']} objects)"
            )
            self._set_status(
                f"Validation: IoU {res['iou']:.3f}, Dice {res['dice']:.3f}, "
                f"precision {res['precision']:.3f}, recall {res['recall']:.3f}.")

        # -- optional Cellpose (exposed for the main app / future use) -------
        def run_cellpose(self):
            """Run Cellpose segmentation on the loaded image, if installed."""
            if self._img is None:
                QMessageBox.information(self, "No image", "Open an image first.")
                return
            try:
                masks = cellpose_segment(self._img)
            except RuntimeError as exc:
                QMessageBox.information(self, "Cellpose unavailable", str(exc))
                self._set_status(str(exc))
                return
            self._labelled = masks
            self._set_status(f"Cellpose segmentation complete: "
                             f"{int(masks.max())} object(s).")
