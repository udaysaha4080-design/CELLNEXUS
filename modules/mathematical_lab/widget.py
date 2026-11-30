"""Mathematical Lab GUI widget for CELLNEXUS.

PySide6 is guarded: importing this module without PySide6 installed
does not crash — instantiating ``MathematicalLabWidget`` then raises
an informative ImportError. The scientific code lives in
``core.models`` (numpy / pandas / scipy / matplotlib only).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

try:
    from core.models import (
        compare_models,
        fit_exponential,
        fit_logistic,
        generate_synthetic,
        load_timeseries_csv,
        plot_fit,
        plot_residuals,
        validate_fit_on_synthetic,
    )
except ImportError:  # package-relative import (``python -m`` / installed package)
    from ...core.models import (  # type: ignore[no-redef]
        compare_models,
        fit_exponential,
        fit_logistic,
        generate_synthetic,
        load_timeseries_csv,
        plot_fit,
        plot_residuals,
        validate_fit_on_synthetic,
    )

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QComboBox,
        QDoubleSpinBox,
        QFileDialog,
        QFormLayout,
        QGroupBox,
        QHBoxLayout,
        QLabel,
        QMessageBox,
        QPushButton,
        QSpinBox,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas

    _PYSIDE6_AVAILABLE = True
    _PYSIDE6_ERROR = None
except ImportError as _import_error:  # pragma: no cover - environment dependent
    _PYSIDE6_AVAILABLE = False
    _PYSIDE6_ERROR = _import_error

__all__ = ["MathematicalLabWidget"]


if _PYSIDE6_AVAILABLE:

    class MathematicalLabWidget(QWidget):
        """Interactive growth-model fitting widget (no-arg constructor).

        Controls: Load CSV, Generate Synthetic Data (model combo, N0 / r /
        K spins, noise), model combo (Exponential / Logistic / Both —
        compare), Fit, parameter table, R² / RMSE / AIC / BIC labels,
        fit and residual Matplotlib canvases, Export Plot (PNG) and
        Export Parameters (CSV).
        """

        def __init__(self, parent=None):
            super().__init__(parent)
            self.setWindowTitle("Mathematical Lab — Cellular Growth Modelling")
            self._df = None
            self._fit_result = None
            self._compare_df = None
            self._true_params = None
            self._is_synthetic = False
            self._current_fit_fig = None
            self._build_ui()

        # -- UI ---------------------------------------------------------
        def _build_ui(self):
            layout = QVBoxLayout(self)

            title = QLabel("Mathematical Lab — Cellular Growth Modelling")
            title.setObjectName("title_label")
            layout.addWidget(title)

            note = QLabel(
                "Note: Curve fitting does not prove a biological mechanism. "
                "A good fit shows the data are consistent with a model, not "
                "that the model caused the growth. The logistic carrying "
                "capacity (K) is only identifiable when the data approach a "
                "plateau, and standard errors assume independent, "
                "homoscedastic residuals — always inspect the residual plot."
            )
            note.setObjectName("mechanism_note")
            note.setWordWrap(True)
            layout.addWidget(note)

            # -- data controls -----------------------------------------
            data_row = QHBoxLayout()
            self.load_csv_button = QPushButton("Load CSV…")
            self.load_csv_button.setObjectName("load_csv_button")
            self.load_csv_button.setToolTip("Load a time/count CSV (time/count, t/N or day/cells).")
            self.load_csv_button.clicked.connect(self._on_load_csv)
            data_row.addWidget(self.load_csv_button)

            self.generate_synthetic_button = QPushButton("Generate Synthetic Data")
            self.generate_synthetic_button.setObjectName("generate_synthetic_button")
            self.generate_synthetic_button.setToolTip(
                "Generate clearly labelled synthetic data (seed 42) for demonstration.")
            self.generate_synthetic_button.clicked.connect(self._on_generate_synthetic)
            data_row.addWidget(self.generate_synthetic_button)
            data_row.addStretch(1)
            layout.addLayout(data_row)

            # -- synthetic-data parameters ------------------------------
            synth_box = QGroupBox("Synthetic data parameters (clearly labelled synthetic)")
            synth_form = QFormLayout(synth_box)
            self.synthetic_model_combo = QComboBox()
            self.synthetic_model_combo.setObjectName("synthetic_model_combo")
            self.synthetic_model_combo.addItems(["exponential", "logistic"])
            self.synthetic_model_combo.setCurrentText("logistic")
            synth_form.addRow("Synthetic model:", self.synthetic_model_combo)

            self.n0_spin = QDoubleSpinBox()
            self.n0_spin.setObjectName("n0_spin")
            self.n0_spin.setRange(1.0, 1_000_000.0)
            self.n0_spin.setValue(100.0)
            synth_form.addRow("N₀ (initial count):", self.n0_spin)

            self.r_spin = QDoubleSpinBox()
            self.r_spin.setObjectName("r_spin")
            self.r_spin.setRange(0.01, 2.0)
            self.r_spin.setSingleStep(0.01)
            self.r_spin.setValue(0.30)
            synth_form.addRow("r (growth rate):", self.r_spin)

            self.k_spin = QDoubleSpinBox()
            self.k_spin.setObjectName("k_spin")
            self.k_spin.setRange(2.0, 10_000_000.0)
            self.k_spin.setValue(10000.0)
            synth_form.addRow("K (carrying capacity, logistic only):", self.k_spin)

            self.noise_spin = QDoubleSpinBox()
            self.noise_spin.setObjectName("noise_spin")
            self.noise_spin.setRange(0.0, 0.5)
            self.noise_spin.setSingleStep(0.01)
            self.noise_spin.setValue(0.05)
            synth_form.addRow("Noise (relative):", self.noise_spin)
            layout.addWidget(synth_box)

            # -- fit controls -------------------------------------------
            fit_row = QHBoxLayout()
            fit_row.addWidget(QLabel("Model:"))
            self.model_combo = QComboBox()
            self.model_combo.setObjectName("model_combo")
            self.model_combo.addItems(["Exponential", "Logistic", "Both (compare)"])
            self.model_combo.setCurrentText("Logistic")
            fit_row.addWidget(self.model_combo)

            self.fit_button = QPushButton("Fit Model")
            self.fit_button.setObjectName("fit_button")
            self.fit_button.clicked.connect(self._on_fit)
            fit_row.addWidget(self.fit_button)
            fit_row.addStretch(1)
            layout.addLayout(fit_row)

            self.status_label = QLabel("No data loaded. Load a CSV or generate synthetic data.")
            self.status_label.setObjectName("status_label")
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # -- parameters + statistics --------------------------------
            self.param_table = QTableWidget(0, 3)
            self.param_table.setObjectName("param_table")
            self.param_table.setHorizontalHeaderLabels(["Parameter", "Estimate", "Std. Error"])
            layout.addWidget(self.param_table)

            stats_row = QHBoxLayout()
            self.r2_label = QLabel("R²: —")
            self.r2_label.setObjectName("r2_label")
            self.rmse_label = QLabel("RMSE: —")
            self.rmse_label.setObjectName("rmse_label")
            self.aic_label = QLabel("AIC: —")
            self.aic_label.setObjectName("aic_label")
            self.bic_label = QLabel("BIC: —")
            self.bic_label.setObjectName("bic_label")
            for label in (self.r2_label, self.rmse_label, self.aic_label, self.bic_label):
                stats_row.addWidget(label)
            stats_row.addStretch(1)
            layout.addLayout(stats_row)

            # -- plots ---------------------------------------------------
            plots_row = QHBoxLayout()
            self._fit_canvas = FigureCanvas(self._blank_figure("Fit plot — no data yet"))
            self._fit_canvas.setObjectName("fit_canvas")
            self._resid_canvas = FigureCanvas(self._blank_figure("Residual plot — no data yet"))
            self._resid_canvas.setObjectName("resid_canvas")
            plots_row.addWidget(self._fit_canvas)
            plots_row.addWidget(self._resid_canvas)
            layout.addLayout(plots_row)

            # -- export --------------------------------------------------
            export_row = QHBoxLayout()
            self.export_plot_button = QPushButton("Export Plot (PNG)…")
            self.export_plot_button.setObjectName("export_plot_button")
            self.export_plot_button.clicked.connect(self._on_export_plot)
            export_row.addWidget(self.export_plot_button)

            self.export_params_button = QPushButton("Export Parameters (CSV)…")
            self.export_params_button.setObjectName("export_params_button")
            self.export_params_button.clicked.connect(self._on_export_params)
            export_row.addWidget(self.export_params_button)
            export_row.addStretch(1)
            layout.addLayout(export_row)

        @staticmethod
        def _blank_figure(message):
            fig = Figure(figsize=(6.5, 4.2))
            ax = fig.add_subplot(111)
            ax.text(0.5, 0.5, message, ha="center", va="center", transform=ax.transAxes)
            ax.set_axis_off()
            fig.tight_layout()
            return fig

        # -- data -------------------------------------------------------
        def _set_data(self, df, source_label, true_params=None):
            self._df = df
            self._true_params = true_params
            self._is_synthetic = bool(getattr(df, "attrs", {}).get("synthetic", False))
            self._fit_result = None
            self._compare_df = None
            self._current_fit_fig = None
            self.status_label.setText(
                f"Loaded {source_label}: {len(df)} points, "
                f"time {df['time'].min():g}–{df['time'].max():g}, "
                f"count {df['count'].min():g}–{df['count'].max():g}. Choose a model and press Fit Model."
            )
            fig = Figure(figsize=(6.5, 4.2))
            ax = fig.add_subplot(111)
            ax.scatter(df["time"], df["count"], s=36)
            ax.set_xlabel("Time")
            ax.set_ylabel("Cell count")
            ax.set_title("Observed data")
            ax.grid(True, alpha=0.3)
            fig.tight_layout()
            self._fit_canvas.figure = fig
            self._fit_canvas.draw()
            self._resid_canvas.figure = self._blank_figure("Residual plot — fit a model first")
            self._resid_canvas.draw()
            self.param_table.setRowCount(0)
            for label, text in ((self.r2_label, "R²: —"), (self.rmse_label, "RMSE: —"),
                                (self.aic_label, "AIC: —"), (self.bic_label, "BIC: —")):
                label.setText(text)

        def _on_load_csv(self):
            path, _ = QFileDialog.getOpenFileName(
                self, "Load time-series CSV", "", "CSV files (*.csv);;All files (*)")
            if not path:
                return
            try:
                df = load_timeseries_csv(path)
            except (ValueError, FileNotFoundError) as exc:
                QMessageBox.warning(self, "Could not load CSV", str(exc))
                self.status_label.setText(f"Load failed: {exc}")
                return
            self._set_data(df, f"CSV file {path}")

        def _on_generate_synthetic(self):
            model = self.synthetic_model_combo.currentText()
            try:
                df, true_params = generate_synthetic(
                    model=model,
                    N0=float(self.n0_spin.value()),
                    r=float(self.r_spin.value()),
                    K=float(self.k_spin.value()),
                    noise=float(self.noise_spin.value()),
                    seed=42,
                )
            except ValueError as exc:
                QMessageBox.warning(self, "Invalid synthetic parameters", str(exc))
                return
            self._set_data(df, f"synthetic {model} data (seed 42, NOT experimental data)",
                           true_params=true_params)

        # -- fitting ----------------------------------------------------
        def _on_fit(self):
            if self._df is None:
                QMessageBox.warning(self, "No data", "Load a CSV or generate synthetic data first.")
                return
            choice = self.model_combo.currentText()
            try:
                if choice == "Exponential":
                    result = fit_exponential(self._df)
                    self._compare_df = None
                elif choice == "Logistic":
                    result = fit_logistic(self._df)
                    self._compare_df = None
                else:  # Both (compare)
                    comparison = compare_models(self._df)
                    self._compare_df = comparison
                    best = comparison.attrs.get("best_model")
                    result = fit_logistic(self._df) if best == "logistic" else fit_exponential(self._df)
                    self.status_label.setText(
                        f"Best model by AIC: {best} "
                        f"(exponential AIC {comparison.loc['exponential', 'aic']:.1f}, "
                        f"logistic AIC {comparison.loc['logistic', 'aic']:.1f}). "
                        f"Showing the {best} fit below."
                    )
            except (ValueError, RuntimeError) as exc:
                QMessageBox.critical(self, "Fit failed", str(exc))
                self.status_label.setText(f"Fit failed: {exc}")
                return
            self._update_fit_display(result)

        def _update_fit_display(self, result):
            self._fit_result = result
            cov = result.get("covariance")
            self.param_table.setRowCount(len(result["param_names"]))
            for row, name in enumerate(result["param_names"]):
                estimate = result["params"][name]
                try:
                    std_err = float(np.sqrt(cov[row, row])) if cov is not None else float("nan")
                except Exception:
                    std_err = float("nan")
                self.param_table.setItem(row, 0, QTableWidgetItem(name))
                self.param_table.setItem(row, 1, QTableWidgetItem(f"{estimate:.6g}"))
                self.param_table.setItem(
                    row, 2,
                    QTableWidgetItem(f"{std_err:.6g}" if np.isfinite(std_err) else "—"))
            self.r2_label.setText(f"R²: {result['r2']:.4f}")
            self.rmse_label.setText(f"RMSE: {result['rmse']:.4g}")
            self.aic_label.setText(f"AIC: {result['aic']:.2f}")
            self.bic_label.setText(f"BIC: {result['bic']:.2f}")

            fit_fig = plot_fit(self._df, result, title=f"{result['model'].capitalize()} fit")
            self._current_fit_fig = fit_fig
            self._fit_canvas.figure = fit_fig
            self._fit_canvas.draw()
            resid_fig = plot_residuals(self._df, result)
            self._resid_canvas.figure = resid_fig
            self._resid_canvas.draw()

            extra = ""
            if self._true_params is not None:
                check = validate_fit_on_synthetic(self._true_params, result, tol=0.15)
                errs = ", ".join(f"{k} {v * 100:.1f}%" for k, v in check["relative_errors"].items())
                extra = (
                    f" Synthetic-data check (true params known): "
                    f"relative errors {errs}; "
                    f"recovered within 15%: {'yes' if check['recovered_within_tol'] else 'no'}."
                )
            if self._compare_df is None:
                self.status_label.setText(
                    f"Fitted {result['model']} model: "
                    + ", ".join(f"{k}={v:.4g}" for k, v in result["params"].items())
                    + f". R²={result['r2']:.4f}, RMSE={result['rmse']:.4g}."
                    + (" (Synthetic data — not experimental.)" if self._is_synthetic else "")
                    + extra
                )

        # -- export -----------------------------------------------------
        def _on_export_plot(self):
            fig = self._current_fit_fig if self._current_fit_fig is not None else self._fit_canvas.figure
            if fig is None:
                QMessageBox.warning(self, "Nothing to export", "Load data first.")
                return
            path, _ = QFileDialog.getSaveFileName(
                self, "Export plot", "cellnexus_fit.png", "PNG images (*.png)")
            if not path:
                return
            try:
                fig.savefig(path, dpi=200)
            except Exception as exc:
                QMessageBox.critical(self, "Export failed", str(exc))
                return
            self.status_label.setText(f"Plot exported to {path}.")

        def _on_export_params(self):
            if self._fit_result is None:
                QMessageBox.warning(self, "Nothing to export", "Fit a model first.")
                return
            path, _ = QFileDialog.getSaveFileName(
                self, "Export parameters", "cellnexus_parameters.csv", "CSV files (*.csv)")
            if not path:
                return
            rows = []
            cov = self._fit_result.get("covariance")
            for row, name in enumerate(self._fit_result["param_names"]):
                try:
                    std_err = float(np.sqrt(cov[row, row])) if cov is not None else float("nan")
                except Exception:
                    std_err = float("nan")
                rows.append({"parameter": name, "estimate": self._fit_result["params"][name],
                             "std_error": std_err})
            for key in ("r2", "rmse", "aic", "bic"):
                rows.append({"parameter": key, "estimate": self._fit_result[key], "std_error": ""})
            rows.append({"parameter": "model", "estimate": self._fit_result["model"], "std_error": ""})
            rows.append({"parameter": "synthetic_data",
                         "estimate": str(self._is_synthetic), "std_error": ""})
            try:
                pd.DataFrame(rows).to_csv(path, index=False)
            except Exception as exc:
                QMessageBox.critical(self, "Export failed", str(exc))
                return
            self.status_label.setText(f"Parameters exported to {path}.")

else:  # PySide6 not installed — importing the module still works.

    class MathematicalLabWidget:  # type: ignore[no-redef]
        """Placeholder raised only when PySide6 is unavailable."""

        def __init__(self, *args, **kwargs):
            raise ImportError(
                "PySide6 is required for the Mathematical Lab GUI. "
                "Install it with: pip install PySide6\n"
                f"Original import error: {_PYSIDE6_ERROR}"
            )
