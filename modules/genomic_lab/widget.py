"""Genomic Lab GUI widget for CELLNEXUS.

PySide6 is imported behind a guard: importing this module without
PySide6 installed must not crash the rest of the application, and
instantiating the widget then raises a clear installation message.
The CSV pipeline in ``core.genomics`` works without scanpy / anndata /
scikit-learn / umap-learn; only .h5ad loading needs anndata, and the
widget says so explicitly instead of failing silently.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make ``core.genomics`` importable whether this package is imported
# as part of CELLNEXUS or run standalone.
try:
    from ...core import genomics as _genomics
except Exception:  # pragma: no cover - standalone / flat layout
    try:
        from core import genomics as _genomics  # type: ignore
    except Exception:
        _root = Path(__file__).resolve().parents[2]
        if str(_root) not in sys.path:
            sys.path.insert(0, str(_root))
        from core import genomics as _genomics  # type: ignore

import numpy as np
import pandas as pd

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QApplication, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout,
        QLabel, QMessageBox, QPushButton, QSpinBox, QTabWidget, QTableWidget,
        QTableWidgetItem, QVBoxLayout, QWidget,
    )
    PY_SIDE6_AVAILABLE = True
except Exception:  # pragma: no cover - PySide6 not installed
    PY_SIDE6_AVAILABLE = False
    Qt = None  # type: ignore
    QApplication = QFileDialog = QFormLayout = QHBoxLayout = QLabel = None  # type: ignore
    QMessageBox = QPushButton = QSpinBox = QTabWidget = None  # type: ignore
    QTableWidget = QTableWidgetItem = QVBoxLayout = QWidget = None  # type: ignore
    QDoubleSpinBox = None  # type: ignore

try:
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
    _CANVAS_AVAILABLE = PY_SIDE6_AVAILABLE
except Exception:  # pragma: no cover
    FigureCanvas = None  # type: ignore
    _CANVAS_AVAILABLE = False

__all__ = ["GenomicLabWidget", "PY_SIDE6_AVAILABLE"]


if not PY_SIDE6_AVAILABLE:
    class GenomicLabWidget:  # type: ignore
        """Placeholder shown when PySide6 is not installed."""

        def __init__(self, *args, **kwargs):
            raise RuntimeError(
                "Genomic Lab needs PySide6 for its interface. Install it with:\n"
                "    pip install PySide6\n"
                "The analysis code in core/genomics.py still works without it."
            )

else:
    class GenomicLabWidget(QWidget):
        """Single-cell RNA-seq analysis widget. No-arg constructor."""

        def __init__(self, parent=None):
            super().__init__(parent)
            self.setWindowTitle("Genomic Lab — scRNA-seq")
            # --- analysis state (original input is never mutated) ---
            self.df_raw = None
            self.qc = None
            self.df_filtered = None
            self.df_norm = None
            self.df_log = None
            self.hvg = []
            self.df_scaled = None
            self.pca_scores = None
            self.explained_variance = None
            self.labels = None
            self.embedding = None
            self.used_umap = False
            self.markers = {}
            self._current_file = ""

            self._build_ui()

        # ------------------------------------------------------------------
        # UI construction
        # ------------------------------------------------------------------
        def _build_ui(self):
            root = QHBoxLayout(self)

            # ----- left control panel -----
            controls = QVBoxLayout()
            title = QLabel("<b>Genomic Lab — single-cell RNA-seq</b>")
            title.setWordWrap(True)
            controls.addWidget(title)

            info = QLabel(
                "Load a CSV expression matrix (rows = cells, columns = genes), "
                "or a .h5ad file. The CSV pipeline works without scanpy. "
                "Original input is kept separate from processed data."
            )
            info.setWordWrap(True)
            controls.addWidget(info)

            self.file_label = QLabel("No file loaded.")
            self.file_label.setWordWrap(True)
            controls.addWidget(self.file_label)

            load_row = QHBoxLayout()
            self.btn_load_csv = QPushButton("Load CSV…")
            self.btn_load_csv.clicked.connect(self._on_load_csv)
            load_row.addWidget(self.btn_load_csv)
            self.btn_load_h5ad = QPushButton("Load .h5ad…")
            self.btn_load_h5ad.clicked.connect(self._on_load_h5ad)
            load_row.addWidget(self.btn_load_h5ad)
            self.btn_load_10x = QPushButton("Load 10x…")
            self.btn_load_10x.clicked.connect(self._on_load_10x)
            load_row.addWidget(self.btn_load_10x)
            controls.addLayout(load_row)

            form = QFormLayout()
            self.spin_min_genes = QSpinBox()
            self.spin_min_genes.setRange(0, 100000)
            self.spin_min_genes.setValue(0)
            form.addRow("Min genes / cell:", self.spin_min_genes)
            self.spin_min_counts = QSpinBox()
            self.spin_min_counts.setRange(0, 10000000)
            self.spin_min_counts.setValue(0)
            form.addRow("Min counts / cell:", self.spin_min_counts)
            self.spin_max_mito = QDoubleSpinBox()
            self.spin_max_mito.setRange(0, 100)
            self.spin_max_mito.setValue(100.0)
            self.spin_max_mito.setSuffix(" %")
            form.addRow("Max mito %:", self.spin_max_mito)
            self.spin_n_hvg = QSpinBox()
            self.spin_n_hvg.setRange(10, 10000)
            self.spin_n_hvg.setValue(2000)
            form.addRow("Highly variable genes:", self.spin_n_hvg)
            self.spin_n_pcs = QSpinBox()
            self.spin_n_pcs.setRange(2, 50)
            self.spin_n_pcs.setValue(10)
            form.addRow("PCA components:", self.spin_n_pcs)
            self.spin_n_clusters = QSpinBox()
            self.spin_n_clusters.setRange(2, 20)
            self.spin_n_clusters.setValue(5)
            form.addRow("Clusters (k):", self.spin_n_clusters)
            controls.addLayout(form)

            for label, slot in (
                ("Run QC", self._on_run_qc),
                ("Normalize + Log", self._on_normalize_log),
                ("Select HVG", self._on_hvg),
                ("PCA", self._on_pca),
                ("Cluster", self._on_cluster),
                ("UMAP", self._on_umap),
            ):
                btn = QPushButton(label)
                btn.clicked.connect(slot)
                controls.addWidget(btn)

            self.btn_pipeline = QPushButton("Run Pipeline (QC → UMAP)")
            self.btn_pipeline.clicked.connect(self._on_run_pipeline)
            controls.addWidget(self.btn_pipeline)

            export_row = QHBoxLayout()
            self.btn_export_qc = QPushButton("Export QC CSV…")
            self.btn_export_qc.clicked.connect(self._on_export_qc)
            export_row.addWidget(self.btn_export_qc)
            self.btn_export_markers = QPushButton("Export markers CSV…")
            self.btn_export_markers.clicked.connect(self._on_export_markers)
            export_row.addWidget(self.btn_export_markers)
            controls.addLayout(export_row)

            self.status_label = QLabel("Ready. Load a CSV expression matrix to begin.")
            self.status_label.setWordWrap(True)
            controls.addWidget(self.status_label)

            # Scientific safeguards -- always visible, not buried in help.
            warn = QLabel(
                "<b>Read this before interpreting results:</b><br>"
                "• <b>Clusters are NOT validated cell types.</b> They are "
                "exploratory groups of cells with similar expression and "
                "must be validated with independent markers.<br>"
                "• <b>Normalisation</b> (total-count scaling to 10,000 + "
                "log1p) makes cells comparable across sequencing depths. "
                "It does <b>not</b> remove <b>batch effects</b> -- cells "
                "from different batches, donors or runs can still cluster "
                "by batch. Check batch before drawing conclusions.<br>"
                "• Marker genes are computed from your data only; no gene "
                "or cell-type label is invented. Differential-expression "
                "p-values here are exploratory (no multiple-testing "
                "correction)."
            )
            warn.setWordWrap(True)
            controls.addWidget(warn)
            controls.addStretch(1)
            root.addLayout(controls, 1)

            # ----- right: plots + tables -----
            right = QVBoxLayout()
            self.tabs = QTabWidget()
            self._canvases = {}
            for name in ("QC", "PCA", "UMAP"):
                page = QWidget()
                layout = QVBoxLayout(page)
                canvas = self._make_canvas()
                if canvas is not None:
                    layout.addWidget(canvas)
                    self._canvases[name] = canvas
                else:
                    layout.addWidget(QLabel(
                        "Matplotlib Qt canvas unavailable in this environment; "
                        "plots are still produced by core.genomics plot helpers."
                    ))
                self.tabs.addTab(page, name)
            right.addWidget(self.tabs, 2)

            right.addWidget(QLabel("<b>QC summary (first 50 cells)</b>"))
            self.qc_table = QTableWidget(0, 4)
            self.qc_table.setHorizontalHeaderLabels(
                ["cell_id", "total_counts", "n_genes", "pct_mito"])
            right.addWidget(self.qc_table, 1)

            right.addWidget(QLabel(
                "<b>Marker genes per cluster</b> (top 5 by log2 fold-change; "
                "computed from the data, not a reference list)"))
            self.marker_table = QTableWidget(0, 5)
            self.marker_table.setHorizontalHeaderLabels(
                ["cluster", "gene", "mean_in_cluster", "mean_other", "log2fc"])
            right.addWidget(self.marker_table, 1)
            root.addLayout(right, 2)

        # ------------------------------------------------------------------
        # Helpers
        # ------------------------------------------------------------------
        def _make_canvas(self):
            if not _CANVAS_AVAILABLE or FigureCanvas is None:
                return None
            from matplotlib.figure import Figure
            canvas = FigureCanvas(Figure(figsize=(6, 4)))
            return canvas

        def _show_figure(self, tab_name, figure):
            canvas = self._canvases.get(tab_name)
            if canvas is None:
                return
            canvas.figure.clf()
            # Copy the supplied figure's axes into the canvas figure.
            # Simplest robust approach: replace the canvas figure.
            new_canvas = FigureCanvas(figure)
            page = self.tabs.widget(["QC", "PCA", "UMAP"].index(tab_name))
            layout = page.layout()
            while layout.count():
                item = layout.takeAt(0)
                if item.widget() is not None:
                    item.widget().deleteLater()
            layout.addWidget(new_canvas)
            self._canvases[tab_name] = new_canvas

        def _set_status(self, text):
            self.status_label.setText(text)
            QApplication.processEvents()

        def _error(self, title, message):
            self._set_status(f"{title}: {message}")
            QMessageBox.critical(self, title, message)

        def _require_data(self):
            if self.df_raw is None:
                self._error("No data loaded",
                            "Load a CSV expression matrix (or .h5ad / 10x) first.")
                return False
            return True

        def _fill_table(self, table, rows):
            table.setRowCount(len(rows))
            for r, row in enumerate(rows):
                for c, value in enumerate(row):
                    item = QTableWidgetItem(
                        f"{value:.3f}" if isinstance(value, float) else str(value))
                    table.setItem(r, c, item)

        # ------------------------------------------------------------------
        # Loading
        # ------------------------------------------------------------------
        def _on_load_csv(self):
            path, _ = QFileDialog.getOpenFileName(
                self, "Load expression CSV", "", "CSV files (*.csv);;All files (*)")
            if not path:
                return
            try:
                self.df_raw = _genomics.load_expression_csv(path)
            except Exception as exc:
                self._error("Could not load CSV", str(exc))
                return
            self._after_load(path)

        def _on_load_h5ad(self):
            path, _ = QFileDialog.getOpenFileName(
                self, "Load .h5ad file", "", "AnnData files (*.h5ad);;All files (*)")
            if not path:
                return
            try:
                self.df_raw = _genomics.load_h5ad(path)
            except RuntimeError as exc:
                # Missing anndata/scanpy: clear install message, CSV still works.
                self._error("Scanpy / AnnData not installed", str(exc))
                return
            except Exception as exc:
                self._error("Could not load .h5ad", str(exc))
                return
            self._after_load(path)

        def _on_load_10x(self):
            directory = QFileDialog.getExistingDirectory(
                self, "Select 10x matrix directory")
            if not directory:
                return
            try:
                self.df_raw = _genomics.load_10x(directory)
            except Exception as exc:
                self._error("Could not load 10x data", str(exc))
                return
            self._after_load(directory)

        def _after_load(self, path):
            self._current_file = str(path)
            self.qc = self.df_filtered = self.df_norm = self.df_log = None
            self.hvg = []
            self.df_scaled = self.pca_scores = self.labels = None
            self.embedding = None
            self.markers = {}
            self.file_label.setText(
                f"Loaded: {self._current_file}\n"
                f"{self.df_raw.shape[0]} cells x {self.df_raw.shape[1]} genes")
            self._set_status(
                f"Loaded {self.df_raw.shape[0]} cells x "
                f"{self.df_raw.shape[1]} genes. Run QC next.")

        # ------------------------------------------------------------------
        # Pipeline steps (each usable on its own)
        # ------------------------------------------------------------------
        def _on_run_qc(self):
            if not self._require_data():
                return
            try:
                self.qc = _genomics.compute_qc(self.df_raw)
                mask, self.df_filtered = _genomics.filter_cells(
                    self.qc,
                    min_counts=int(self.spin_min_counts.value()),
                    min_genes=int(self.spin_min_genes.value()),
                    max_mito=float(self.spin_max_mito.value()),
                    expression_df=self.df_raw,
                )
                kept = int(mask.sum())
                self._show_figure("QC", _genomics.plot_qc(self.qc))
                rows = [
                    (idx, float(r["total_counts"]), int(r["n_genes"]),
                     float(r["pct_mito"]))
                    for idx, r in list(self.qc.iterrows())[:50]
                ]
                self._fill_table(self.qc_table, rows)
                self._set_status(
                    f"QC done. {kept}/{len(self.qc)} cells pass "
                    f"(min genes {self.spin_min_genes.value()}, min counts "
                    f"{self.spin_min_counts.value()}, max mito "
                    f"{self.spin_max_mito.value():.0f}%).")
            except Exception as exc:
                self._error("QC failed", str(exc))

        def _on_normalize_log(self):
            if self.df_filtered is None:
                self._error("Run QC first",
                            "QC and filtering must run before normalisation.")
                return
            try:
                self.df_norm = _genomics.normalize_total(self.df_filtered)
                self.df_log = _genomics.log1p_transform(self.df_norm)
                self._set_status(
                    "Normalised each cell to 10,000 total counts and applied "
                    "log1p. This adjusts for sequencing depth; it does not "
                    "remove batch effects.")
            except Exception as exc:
                self._error("Normalisation failed", str(exc))

        def _on_hvg(self):
            if self.df_log is None:
                self._error("Normalise first",
                            "Run 'Normalize + Log' before selecting variable genes.")
                return
            try:
                self.hvg = _genomics.select_highly_variable_genes(
                    self.df_log, n_top=int(self.spin_n_hvg.value()))
                self._set_status(
                    f"Selected {len(self.hvg)} highly variable genes "
                    "(by variance/mean dispersion on log data).")
            except Exception as exc:
                self._error("HVG selection failed", str(exc))

        def _on_pca(self):
            source = self.df_log
            if self.hvg:
                source = self.df_log[self.hvg]
            if source is None:
                self._error("Normalise first",
                            "Run 'Normalize + Log' before PCA.")
                return
            try:
                self.df_scaled = _genomics.scale_data(source)
                self.pca_scores, self.explained_variance, _ = _genomics.run_pca(
                    self.df_scaled, n_components=int(self.spin_n_pcs.value()))
                var = ", ".join(
                    f"PC{i + 1} {v * 100:.1f}%"
                    for i, v in enumerate(self.explained_variance[:3]))
                self._show_figure(
                    "PCA", _genomics.plot_pca(self.pca_scores, self.labels))
                self._set_status(f"PCA done. Variance explained: {var}.")
            except Exception as exc:
                self._error("PCA failed", str(exc))

        def _on_cluster(self):
            if self.pca_scores is None:
                self._error("Run PCA first", "Clustering needs PCA scores.")
                return
            try:
                self.labels = _genomics.cluster_cells(
                    self.pca_scores, n_clusters=int(self.spin_n_clusters.value()))
                self.markers = _genomics.marker_genes(
                    self.df_log, self.labels, n_top=5)
                rows = []
                for cluster, genes in sorted(self.markers.items()):
                    for gene, mean_in, mean_other, log2fc in genes:
                        rows.append((cluster, gene, mean_in, mean_other, log2fc))
                self._fill_table(self.marker_table, rows)
                self._show_figure(
                    "PCA", _genomics.plot_pca(self.pca_scores, self.labels))
                counts = pd.Series(self.labels).value_counts().sort_index()
                self._set_status(
                    "Clustering done (exploratory groups, NOT cell types). "
                    + ", ".join(f"cluster {k}: {int(v)} cells"
                                for k, v in counts.items()) + ".")
            except Exception as exc:
                self._error("Clustering failed", str(exc))

        def _on_umap(self):
            if self.pca_scores is None:
                self._error("Run PCA first", "UMAP needs PCA scores.")
                return
            try:
                self.embedding, self.used_umap = _genomics.run_umap(self.pca_scores)
                self._show_figure(
                    "UMAP", _genomics.plot_umap(
                        self.embedding, self.labels, used_umap=self.used_umap))
                if self.used_umap:
                    self._set_status("UMAP done.")
                else:
                    self._set_status(
                        "umap-learn is not installed, so PC1 vs PC2 is shown "
                        "instead of a UMAP (labelled as such on the plot). "
                        "Install with: pip install umap-learn")
            except Exception as exc:
                self._error("UMAP failed", str(exc))

        def _on_run_pipeline(self):
            if not self._require_data():
                return
            self._set_status("Running pipeline: QC…")
            self._on_run_qc()
            if self.df_filtered is None or len(self.df_filtered) == 0:
                self._error("Pipeline stopped",
                            "No cells passed QC filtering. Loosen the QC thresholds.")
                return
            self._set_status("Pipeline: normalising…")
            self._on_normalize_log()
            if self.df_log is None:
                return
            self._set_status("Pipeline: selecting variable genes…")
            self._on_hvg()
            self._set_status("Pipeline: PCA…")
            self._on_pca()
            if self.pca_scores is None:
                return
            self._set_status("Pipeline: clustering…")
            self._on_cluster()
            self._set_status("Pipeline: UMAP…")
            self._on_umap()
            self.tabs.setCurrentIndex(2)
            self._set_status(
                "Pipeline complete. Clusters are exploratory groups, "
                "not validated cell types -- validate markers independently.")

        # ------------------------------------------------------------------
        # Export
        # ------------------------------------------------------------------
        def _on_export_qc(self):
            if self.qc is None:
                self._error("Nothing to export", "Run QC first.")
                return
            path, _ = QFileDialog.getSaveFileName(
                self, "Export QC table", "qc_summary.csv", "CSV files (*.csv)")
            if path:
                self.qc.to_csv(path)
                self._set_status(f"QC table exported to {path}.")

        def _on_export_markers(self):
            if not self.markers:
                self._error("Nothing to export", "Run clustering first.")
                return
            path, _ = QFileDialog.getSaveFileName(
                self, "Export marker genes", "marker_genes.csv", "CSV files (*.csv)")
            if not path:
                return
            rows = []
            for cluster, genes in sorted(self.markers.items()):
                for gene, mean_in, mean_other, log2fc in genes:
                    rows.append({
                        "cluster": cluster, "gene": gene,
                        "mean_in_cluster": mean_in, "mean_other": mean_other,
                        "log2fc": log2fc,
                    })
            pd.DataFrame(rows).to_csv(path, index=False)
            self._set_status(f"Marker genes exported to {path}.")
