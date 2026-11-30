"""Automated tests for CELLNEXUS — run with:  python -m pytest tests/ -v
or:  python -m unittest tests.test_cellnexus -v

Covers: image loading, segmentation, feature extraction, CSV export,
mathematical fitting, data validation, project save/load, technique
library, genomic QC. GUI widgets are NOT instantiated here (PySide6
may be absent); their guarded imports are checked instead.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import genomics, image_analysis, models, projects  # noqa: E402
from modules.technique_library.data import TECHNIQUES, get_technique, search_techniques  # noqa: E402


def synthetic_discs(n_side=4, size=200, radius=14, seed=0):
    rng = np.random.default_rng(seed)
    img = np.zeros((size, size), dtype=np.uint8)
    truth = np.zeros((size, size), dtype=bool)
    yy, xx = np.mgrid[:size, :size]
    centres = [(40 + i * 45, 40 + j * 45) for i in range(n_side) for j in range(n_side)]
    for cy, cx in centres:
        m = (yy - cy) ** 2 + (xx - cx) ** 2 < radius**2
        truth |= m
        img[m] = 200
    img = np.clip(img.astype(int) + rng.integers(0, 8, img.shape), 0, 255).astype(np.uint8)
    return img, truth, len(centres)


class TestImageLab(unittest.TestCase):
    def test_load_and_segment_counts_discs(self):
        img, truth, expected = synthetic_discs()
        labelled = image_analysis.segment(img, method="otsu")
        meas = image_analysis.measure_objects(labelled, img)
        self.assertEqual(len(meas), expected)

    def test_feature_extraction_columns_and_circularity(self):
        img, _, _ = synthetic_discs()
        labelled = image_analysis.segment(img, method="otsu")
        meas = image_analysis.measure_objects(labelled, img)
        for col in ("area_px", "perimeter_px", "circularity", "major_axis_px",
                    "minor_axis_px", "aspect_ratio", "mean_intensity",
                    "min_intensity", "max_intensity"):
            self.assertIn(col, meas.columns)
        # discs should be near-circular
        self.assertTrue((meas["circularity"] > 0.7).all())
        self.assertNotIn("area_um2", meas.columns)  # no calibration -> no um

    def test_pixel_calibration_adds_um_columns(self):
        img, _, _ = synthetic_discs()
        labelled = image_analysis.segment(img, method="otsu")
        meas = image_analysis.measure_objects(labelled, img, pixel_size_um=0.5)
        self.assertIn("area_um2", meas.columns)

    def test_validation_iou_dice(self):
        img, truth, _ = synthetic_discs()
        labelled = image_analysis.segment(img, method="otsu")
        pred = labelled > 0
        v = image_analysis.validate_segmentation(pred, truth)
        self.assertGreater(v["iou"], 0.95)
        self.assertGreater(v["dice"], 0.95)
        self.assertAlmostEqual(v["counting_error"], 0.0)
        v_self = image_analysis.validate_segmentation(truth, truth)
        self.assertEqual(v_self["iou"], 1.0)

    def test_validation_rejects_bad_truth(self):
        img, _, _ = synthetic_discs()
        with self.assertRaises(ValueError):
            image_analysis.validate_segmentation(img > 0, np.zeros((10, 10), dtype=bool))

    def test_csv_export_roundtrip(self):
        import tempfile

        img, _, _ = synthetic_discs()
        labelled = image_analysis.segment(img, method="otsu")
        meas = image_analysis.measure_objects(labelled, img)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "meas.csv"
            image_analysis.export_measurements(meas, p)
            back = pd.read_csv(p)
            self.assertEqual(len(back), len(meas))

    def test_load_missing_file(self):
        with self.assertRaises((FileNotFoundError, ValueError)):
            image_analysis.load_image("/nonexistent/image.png")


class TestMathematicalLab(unittest.TestCase):
    def test_logistic_fit_recovers_known_params(self):
        df, true_params = models.generate_synthetic(
            "logistic", N0=100, r=0.35, K=8000, noise=0.02, seed=42)
        fit = models.fit_logistic(df)
        result = models.validate_fit_on_synthetic(true_params, fit, tol=0.15)
        self.assertTrue(result["recovered_within_tol"])
        self.assertGreater(fit["r2"], 0.99)

    def test_exponential_fit_recovers_known_params(self):
        df, true_params = models.generate_synthetic(
            "exponential", N0=100, r=0.30, noise=0.02, seed=42)
        fit = models.fit_exponential(df)
        result = models.validate_fit_on_synthetic(true_params, fit, tol=0.15)
        self.assertTrue(result["recovered_within_tol"])

    def test_compare_models(self):
        df, _ = models.generate_synthetic("logistic", noise=0.02, seed=1)
        cmp_df = models.compare_models(df)
        self.assertEqual(set(cmp_df.index), {"exponential", "logistic"})
        self.assertIn("r2", cmp_df.columns)

    def test_load_timeseries_rejects_bad_data(self):
        import tempfile

        bad = pd.DataFrame({"time": [2, 1], "count": [10, -5]})
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.csv"
            bad.to_csv(p, index=False)
            with self.assertRaises(ValueError):
                models.load_timeseries_csv(p)


class TestGenomicLab(unittest.TestCase):
    def _synthetic_df(self):
        rng = np.random.default_rng(42)
        genes = [f"GENE{i:02d}" for i in range(30)] + ["MT-GENE0", "MT-GENE1"]
        rows = []
        for g in range(3):
            for _ in range(20):
                row = rng.poisson(3, size=len(genes)).astype(float)
                row[g * 10:g * 10 + 3] += rng.poisson(20, size=3)
                rows.append(row)
        df = pd.DataFrame(rows, columns=genes)
        df.insert(0, "cell_id", [f"cell{i}" for i in range(len(df))])
        return df

    def test_qc_and_pipeline(self):
        df = self._synthetic_df()
        qc = genomics.compute_qc(df)
        self.assertIn("total_counts", qc.columns)
        self.assertIn("n_genes", qc.columns)
        self.assertIn("pct_mito", qc.columns)
        mask, filt = genomics.filter_cells(qc, min_genes=5)
        self.assertEqual(len(filt), 60)
        norm = genomics.normalize_total(df.set_index("cell_id"))
        self.assertTrue(np.allclose(norm.sum(axis=1), 10000))
        log = genomics.log1p_transform(norm)
        hvg = genomics.select_highly_variable_genes(log, n_top=10)
        self.assertEqual(len(hvg), 10)
        scores, evr, _ = genomics.run_pca(genomics.scale_data(log), n_components=5)
        self.assertEqual(scores.shape, (60, 5))
        labels = genomics.cluster_cells(scores, n_clusters=3)
        self.assertEqual(len(set(labels)), 3)

    def test_csv_validation_rejects_non_numeric(self):
        import tempfile

        bad = pd.DataFrame({"cell_id": ["a", "b"], "GENE00": ["x", "y"]})
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.csv"
            bad.to_csv(p, index=False)
            with self.assertRaises(ValueError):
                genomics.load_expression_csv(p)


class TestTechniqueLibrary(unittest.TestCase):
    def test_ten_techniques_complete(self):
        self.assertEqual(len(TECHNIQUES), 10)
        for t in TECHNIQUES:
            for key in ("principle", "mechanism", "workflow", "information",
                        "applications", "advantages", "limitations",
                        "computational_opportunities", "cellnexus_module"):
                self.assertTrue(t[key], f"{t['name']} missing {key}")

    def test_search_and_get(self):
        self.assertIsNotNone(get_technique("fish"))
        self.assertIsNone(get_technique("nope"))
        self.assertEqual(len(search_techniques("", "Microscopy")), 3)
        self.assertGreaterEqual(len(search_techniques("fluorescence")), 2)


class TestProjects(unittest.TestCase):
    def test_save_load_roundtrip_and_report(self):
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            proj = projects.Project(name="Demo", description="synthetic demo")
            proj.add_input("synthetic_cells.png", kind="image",
                           description="synthetic discs", data_origin="synthetic")
            proj.add_analysis("Image Lab", "Otsu",
                              parameters={"method": "otsu"},
                              results_summary={"cell_count": 20},
                              data_origin="synthetic")
            p = Path(d) / "demo.json"
            projects.save_project(proj, p)
            back = projects.load_project(p)
            self.assertEqual(back.name, "Demo")
            self.assertEqual(back.inputs[0]["data_origin"], "synthetic")
            report = Path(d) / "report.md"
            projects.generate_report(back, report)
            text = report.read_text()
            for section in ("Project information", "Input data", "Analysis method",
                            "Parameters", "Results", "Figures", "Limitations",
                            "Software information"):
                self.assertIn(section, text)
            self.assertIn("synthetic", text)


if __name__ == "__main__":
    unittest.main()
