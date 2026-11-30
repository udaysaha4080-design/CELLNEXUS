"""Core image-analysis engine for CELLNEXUS Image Lab.

Pure scientific computation — no GUI code lives here.

Only hard dependencies: numpy, pandas, scipy, matplotlib, Pillow.
Optional (guarded) dependencies: tifffile, scikit-image, OpenCV, Cellpose.
Every function works without the optional libraries; when an optional
library is the only way to do something (Cellpose), the function raises a
clear RuntimeError instead of crashing at import time.

Pixel calibration: micrometre columns are produced ONLY when the caller
supplies ``pixel_size_um``.  Without calibration, measurements are in
pixels and no um values are invented.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd

try:
    import tifffile as _tifffile
except Exception:  # pragma: no cover - optional dependency
    _tifffile = None

try:
    from scipy import ndimage as _ndi
except Exception as exc:  # scipy is a hard dependency; fail loudly
    raise ImportError("scipy is required by cellnexus.core.image_analysis") from exc

__all__ = [
    "load_image",
    "to_grayscale",
    "gaussian_smooth",
    "median_filter",
    "enhance_contrast",
    "background_correct",
    "reduce_noise",
    "preprocess",
    "otsu_threshold",
    "global_threshold",
    "adaptive_threshold",
    "watershed_segmentation",
    "segment",
    "measure_objects",
    "validate_segmentation",
    "export_measurements",
    "save_mask",
    "save_overlay",
    "cellpose_segment",
]

_SUPPORTED_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_image(path) -> np.ndarray:
    """Load a microscopy image as a uint8 array.

    Returns a 2-D (grayscale) or 3-D HxWx3 (RGB) uint8 array.
    Supports PNG, JPG/JPEG and TIFF (via tifffile when available,
    otherwise Pillow).

    Raises:
        FileNotFoundError: if ``path`` does not exist.
        ValueError: for unsupported extensions, unreadable files, or
            images that cannot be converted to uint8.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Image file not found: {path}")
    if not p.is_file():
        raise ValueError(f"Not a file: {path}")
    ext = p.suffix.lower()
    if ext not in _SUPPORTED_EXTS:
        raise ValueError(
            f"Unsupported image format '{ext}'. Supported: PNG, JPG/JPEG, TIFF."
        )

    # TIFF: prefer tifffile (handles 16-bit / multi-page TIFFs).
    if ext in {".tif", ".tiff"} and _tifffile is not None:
        try:
            arr = _tifffile.imread(str(p))
        except Exception as exc:
            raise ValueError(f"Could not read TIFF file {path}: {exc}") from exc
        return _to_uint8(arr)

    # Pillow path (PNG/JPG and TIFF fallback).
    try:
        from PIL import Image
    except Exception as exc:  # pragma: no cover
        raise ImportError("Pillow (PIL) is required to load images") from exc
    try:
        with Image.open(p) as im:
            # Multi-page TIFF: use the first frame.
            try:
                im.seek(0)
            except Exception:
                pass
            if im.mode in ("I", "I;16", "I;16B", "I;16L", "F"):
                arr = np.asarray(im).astype(np.float64)
                return _scale_float_to_uint8(arr)
            if im.mode == "RGBA":
                im = im.convert("RGB")
            elif im.mode == "LA":
                im = im.convert("L")
            elif im.mode == "P":
                im = im.convert("RGB") if im.info.get("transparency") is not None else im.convert("L")
            elif im.mode not in ("L", "RGB"):
                im = im.convert("RGB")
            arr = np.asarray(im)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Could not read image {path}: {exc}") from exc
    return _to_uint8(arr)


def _scale_float_to_uint8(arr: np.ndarray) -> np.ndarray:
    """Scale a float / 16-bit array to uint8 using its min/max."""
    arr = np.asarray(arr, dtype=np.float64)
    if arr.size == 0:
        raise ValueError("Image is empty")
    lo, hi = float(np.min(arr)), float(np.max(arr))
    if not np.isfinite(lo) or not np.isfinite(hi):
        raise ValueError("Image contains non-finite values")
    if hi <= lo:
        return np.zeros(arr.shape, dtype=np.uint8)
    scaled = (arr - lo) / (hi - lo) * 255.0
    return np.clip(np.rint(scaled), 0, 255).astype(np.uint8)


def _to_uint8(arr) -> np.ndarray:
    arr = np.asarray(arr)
    if arr.size == 0:
        raise ValueError("Image is empty")
    if arr.ndim not in (2, 3):
        raise ValueError(f"Unsupported image shape {arr.shape}: expected 2-D or 3-D array")
    if arr.ndim == 3:
        if arr.shape[2] == 4:  # RGBA -> RGB
            arr = arr[:, :, :3]
        elif arr.shape[2] == 1:
            arr = arr[:, :, 0]
        elif arr.shape[2] != 3:
            raise ValueError(f"Unsupported channel count {arr.shape[2]}")
    if arr.dtype == np.uint8:
        return np.ascontiguousarray(arr)
    if np.issubdtype(arr.dtype, np.integer):
        # e.g. uint16: scale by the dtype range (or by observed max).
        info = np.iinfo(arr.dtype)
        if info.max > 255:
            return _scale_float_to_uint8(arr.astype(np.float64))
        return arr.astype(np.uint8)
    if np.issubdtype(arr.dtype, np.floating):
        if float(np.max(arr)) <= 1.0 and float(np.min(arr)) >= 0.0:
            return np.clip(np.rint(arr * 255.0), 0, 255).astype(np.uint8)
        return _scale_float_to_uint8(arr)
    raise ValueError(f"Unsupported image dtype {arr.dtype}")


# ---------------------------------------------------------------------------
# Preprocessing
# ---------------------------------------------------------------------------

def to_grayscale(img: np.ndarray) -> np.ndarray:
    """Convert an RGB image to uint8 grayscale (ITU-R BT.601 luma).

    Grayscale input is returned unchanged (as a copy).
    """
    arr = np.asarray(img)
    if arr.ndim == 2:
        return _to_uint8(arr)
    if arr.ndim == 3 and arr.shape[2] == 3:
        rgb = arr.astype(np.float64)
        gray = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
        return np.clip(np.rint(gray), 0, 255).astype(np.uint8)
    raise ValueError(f"Cannot convert image of shape {arr.shape} to grayscale")


def gaussian_smooth(img: np.ndarray, sigma: float = 1.0) -> np.ndarray:
    """Gaussian smoothing (scipy). ``sigma <= 0`` returns a copy unchanged."""
    arr = np.asarray(img)
    if sigma is None or float(sigma) <= 0:
        return arr.copy()
    if arr.ndim == 3:
        out = np.stack(
            [_ndi.gaussian_filter(arr[:, :, c].astype(np.float64), float(sigma))
             for c in range(arr.shape[2])],
            axis=2,
        )
    else:
        out = _ndi.gaussian_filter(arr.astype(np.float64), float(sigma))
    if arr.dtype == np.uint8:
        return np.clip(np.rint(out), 0, 255).astype(np.uint8)
    return out


def median_filter(img: np.ndarray, size: int = 3) -> np.ndarray:
    """Median filtering (scipy). ``size <= 1`` returns a copy unchanged."""
    arr = np.asarray(img)
    if size is None or int(size) <= 1:
        return arr.copy()
    size = int(size)
    if arr.ndim == 3:
        out = np.stack(
            [_ndi.median_filter(arr[:, :, c], size=size) for c in range(arr.shape[2])],
            axis=2,
        )
    else:
        out = _ndi.median_filter(arr, size=size)
    return np.ascontiguousarray(out)


def enhance_contrast(img: np.ndarray) -> np.ndarray:
    """Contrast enhancement by histogram equalisation (numpy only).

    Per-channel for RGB, single-channel for grayscale. This is a
    global equalisation, not true CLAHE (which needs skimage); it is
    labelled as such in the GUI.
    """
    arr = np.asarray(img)
    if arr.ndim == 3:
        return np.stack(
            [enhance_contrast(arr[:, :, c]) for c in range(arr.shape[2])], axis=2
        )
    gray = _to_uint8(arr)
    hist, _ = np.histogram(gray.ravel(), bins=256, range=(0, 256))
    cdf = hist.cumsum()
    # Ignore empty bins at the low end so a mostly-black image is not
    # stretched to white.
    nonzero = cdf > 0
    if not np.any(nonzero):
        return gray.copy()
    cdf_min = cdf[nonzero][0]
    total = gray.size
    if total <= cdf_min:
        return gray.copy()
    lut = np.clip(np.rint((cdf - cdf_min) / (total - cdf_min) * 255.0), 0, 255).astype(np.uint8)
    return lut[gray]


def background_correct(img: np.ndarray, sigma: float = 25.0) -> np.ndarray:
    """Subtract a large-scale Gaussian background estimate.

    ``corrected = clip(img - background + mean(background))`` so the
    overall brightness is preserved while uneven illumination is removed.
    """
    arr = np.asarray(img)
    if sigma is None or float(sigma) <= 0:
        return arr.copy()
    if arr.ndim == 3:
        return np.stack(
            [background_correct(arr[:, :, c], sigma=sigma) for c in range(arr.shape[2])],
            axis=2,
        )
    gray = arr.astype(np.float64)
    background = _ndi.gaussian_filter(gray, float(sigma))
    corrected = gray - background + float(np.mean(background))
    return np.clip(np.rint(corrected), 0, 255).astype(np.uint8)


def reduce_noise(img: np.ndarray, gaussian_sigma: float = 1.0, median_size: int = 3) -> np.ndarray:
    """Noise reduction: Gaussian smoothing followed by a median filter."""
    return median_filter(gaussian_smooth(img, sigma=gaussian_sigma), size=median_size)


def preprocess(
    img: np.ndarray,
    grayscale: bool = True,
    gaussian_sigma: float = 1.0,
    median_size: int = 0,
    contrast: bool = False,
    background: bool = False,
    background_sigma: float = 25.0,
) -> np.ndarray:
    """Run the preprocessing pipeline in a fixed, reproducible order.

    Order: grayscale -> background correction -> Gaussian smoothing ->
    median filtering -> contrast enhancement.
    """
    if img is None:
        raise ValueError("No image supplied to preprocess()")
    arr = np.asarray(img)
    if arr.size == 0:
        raise ValueError("Cannot preprocess an empty image")
    if grayscale:
        arr = to_grayscale(arr)
    if background:
        arr = background_correct(arr, sigma=background_sigma)
    if gaussian_sigma and float(gaussian_sigma) > 0:
        arr = gaussian_smooth(arr, sigma=float(gaussian_sigma))
    if median_size and int(median_size) > 1:
        arr = median_filter(arr, size=int(median_size))
    if contrast:
        arr = enhance_contrast(arr)
    return np.ascontiguousarray(arr)


# ---------------------------------------------------------------------------
# Thresholding / segmentation
# ---------------------------------------------------------------------------

def otsu_threshold(gray: np.ndarray):
    """Otsu thresholding, implemented from the histogram (no skimage).

    Returns ``(threshold, binary)`` where ``binary`` is a bool array
    (foreground = pixels brighter than the threshold).
    """
    g = to_grayscale(gray)
    hist, _ = np.histogram(g.ravel(), bins=256, range=(0, 256))
    hist = hist.astype(np.float64)
    total = g.size
    if total == 0:
        raise ValueError("Cannot compute Otsu threshold of an empty image")
    bin_centres = np.arange(256, dtype=np.float64)
    weight_bg = np.cumsum(hist)
    weight_fg = total - weight_bg
    sum_total = float(np.dot(hist, bin_centres))
    sum_bg = np.cumsum(hist * bin_centres)
    # Avoid division by zero at the extremes.
    valid = (weight_bg > 0) & (weight_fg > 0)
    if not np.any(valid):
        raise ValueError("Otsu threshold is undefined for a constant image")
    mean_bg = np.where(valid, sum_bg / np.maximum(weight_bg, 1), 0.0)
    mean_fg = np.where(
        valid, (sum_total - sum_bg) / np.maximum(weight_fg, 1), 0.0
    )
    between = weight_bg * weight_fg * (mean_bg - mean_fg) ** 2
    between[~valid] = -1.0
    threshold = float(np.argmax(between))
    binary = g > threshold
    return threshold, binary


def global_threshold(gray: np.ndarray, t: float = 127.0) -> np.ndarray:
    """Global threshold: foreground = pixels brighter than ``t``."""
    g = to_grayscale(gray)
    return g > float(t)


def adaptive_threshold(gray: np.ndarray, block: int = 51, offset: float = 10.0) -> np.ndarray:
    """Adaptive threshold against the local mean (scipy uniform_filter).

    Foreground = pixel brighter than (local mean - offset).
    ``block`` is forced to an odd integer >= 3.
    """
    g = to_grayscale(gray).astype(np.float64)
    block = int(block)
    if block < 3:
        block = 3
    if block % 2 == 0:
        block += 1
    local_mean = _ndi.uniform_filter(g, size=block, mode="reflect")
    return g > (local_mean - float(offset))


def _local_maxima(distance: np.ndarray, min_distance: int) -> np.ndarray:
    """Boolean array of local maxima of ``distance`` at least ``min_distance`` apart."""
    size = max(3, 2 * int(min_distance) + 1)
    footprint = np.ones((size, size), dtype=bool)
    local_max = _ndi.maximum_filter(distance, footprint=footprint, mode="constant", cval=0.0)
    peaks = (distance == local_max) & (distance > 0)
    return peaks


def watershed_segmentation(binary: np.ndarray, min_distance: int = 10) -> np.ndarray:
    """Marker-based watershed segmentation of a binary mask.

    Markers are local maxima of the Euclidean distance transform.
    Uses scikit-image's watershed when available; otherwise assigns each
    foreground pixel to its nearest marker (Voronoi/watershed equivalent
    on the distance transform), which needs only scipy.

    Returns a labelled int32 array (0 = background).
    """
    binary = np.asarray(binary, dtype=bool)
    if binary.ndim != 2:
        raise ValueError("watershed_segmentation expects a 2-D binary mask")
    if not np.any(binary):
        return np.zeros(binary.shape, dtype=np.int32)

    distance = _ndi.distance_transform_edt(binary)
    peaks = _local_maxima(distance, min_distance)
    markers, n_markers = _ndi.label(peaks)
    if n_markers == 0:
        # No peaks found (e.g. a single-pixel object): fall back to
        # plain connected-component labelling.
        labelled, _ = _ndi.label(binary, structure=np.ones((3, 3), dtype=int))
        return labelled.astype(np.int32)
    if n_markers == 1:
        labelled, _ = _ndi.label(binary, structure=np.ones((3, 3), dtype=int))
        return labelled.astype(np.int32)

    try:
        from skimage.segmentation import watershed as _sk_watershed

        labels = _sk_watershed(-distance, markers, mask=binary)
        return np.asarray(labels, dtype=np.int32)
    except Exception:
        # scipy-only fallback: nearest-marker assignment.
        marker_mask = markers > 0
        _, indices = _ndi.distance_transform_edt(
            ~marker_mask, return_indices=True
        )
        nearest = markers[tuple(indices)]
        labels = np.where(binary, nearest, 0)
        return np.asarray(labels, dtype=np.int32)


def segment(
    gray: np.ndarray,
    method: str = "otsu",
    threshold=None,
    **kw,
) -> np.ndarray:
    """Segment a grayscale image into a labelled array.

    ``method``: ``'otsu'`` | ``'global'`` | ``'adaptive'`` | ``'watershed'``.
    ``threshold`` is used only by ``'global'`` (default 127).
    Extra keywords are forwarded (``block``/``offset`` for adaptive,
    ``min_distance`` for watershed).

    Returns an int32 labelled array (0 = background).
    """
    g = to_grayscale(gray)
    method = str(method).lower()
    structure = np.ones((3, 3), dtype=int)  # 8-connectivity

    if method == "otsu":
        _, binary = otsu_threshold(g)
    elif method == "global":
        t = 127.0 if threshold is None else float(threshold)
        binary = global_threshold(g, t)
    elif method == "adaptive":
        binary = adaptive_threshold(
            g, block=int(kw.get("block", 51)), offset=float(kw.get("offset", 10.0))
        )
    elif method == "watershed":
        if threshold is not None:
            binary = global_threshold(g, float(threshold))
        else:
            _, binary = otsu_threshold(g)
        return watershed_segmentation(binary, min_distance=int(kw.get("min_distance", 10)))
    else:
        raise ValueError(
            f"Unknown segmentation method '{method}'. "
            "Choose 'otsu', 'global', 'adaptive' or 'watershed'."
        )

    labelled, _ = _ndi.label(binary, structure=structure)
    return labelled.astype(np.int32)


# ---------------------------------------------------------------------------
# Measurement
# ---------------------------------------------------------------------------

def measure_objects(
    labelled: np.ndarray,
    intensity_img: np.ndarray,
    pixel_size_um=None,
) -> pd.DataFrame:
    """Measure every labelled object.

    Columns (always): label, area_px, perimeter_px, circularity
    (4*pi*A/P^2, clipped to [0, 1]), major_axis_px, minor_axis_px,
    aspect_ratio, mean_intensity, min_intensity, max_intensity,
    centroid_y, centroid_x.

    Micrometre columns (area_um2, major_axis_um, minor_axis_um) are
    added ONLY when ``pixel_size_um`` is a positive number.

    Measurements are object-level measurements; they are measurements
    of individual *cells* only if the segmentation has been verified
    to represent individual cells.
    """
    labelled = np.asarray(labelled)
    if labelled.ndim != 2:
        raise ValueError("measure_objects expects a 2-D labelled array")
    if intensity_img is None:
        raise ValueError("measure_objects needs an intensity image")
    intensity = to_grayscale(intensity_img).astype(np.float64)
    if intensity.shape != labelled.shape:
        raise ValueError(
            f"Intensity image shape {intensity.shape} does not match "
            f"labelled array shape {labelled.shape}"
        )

    labels = np.unique(labelled)
    labels = labels[labels != 0]
    if labels.size == 0:
        cols = [
            "label", "area_px", "perimeter_px", "circularity",
            "major_axis_px", "minor_axis_px", "aspect_ratio",
            "mean_intensity", "min_intensity", "max_intensity",
            "centroid_y", "centroid_x",
        ]
        if pixel_size_um:
            cols += ["area_um2", "major_axis_um", "minor_axis_um"]
        return pd.DataFrame(columns=cols)

    # Perimeter: Crofton estimator from edge transitions.
    # Counting boundary pixels overestimates the perimeter of curved
    # objects (a perfect digital circle scores circularity ~0.68 that
    # way). Instead, count foreground/background transitions along
    # rows and columns and multiply by pi/4, which corrects for the
    # Manhattan overcount of diagonal edges. A digital circle then
    # scores circularity ~0.92-0.95. Computed per object so touching
    # objects are not merged into one perimeter.
    rows = []
    for lab in labels:
        mask = labelled == lab
        area = int(np.count_nonzero(mask))
        if area == 0:
            continue
        padded = np.pad(mask.astype(np.int8), 1)
        transitions = int(
            np.abs(np.diff(padded, axis=0)).sum()
            + np.abs(np.diff(padded, axis=1)).sum()
        )
        perimeter = max(1, int(round(transitions * np.pi / 4.0)))
        circularity = 4.0 * np.pi * area / (perimeter * perimeter)
        circularity = float(min(max(circularity, 0.0), 1.0))

        ys, xs = np.nonzero(mask)
        centroid_y = float(np.mean(ys))
        centroid_x = float(np.mean(xs))

        # Second moments / covariance eigenvalues -> axis lengths.
        # For a uniformly filled ellipse, axis length = 4 * sqrt(eigenvalue).
        if area > 1:
            y_c = ys.astype(np.float64) - centroid_y
            x_c = xs.astype(np.float64) - centroid_x
            cov = np.cov(np.stack([y_c, x_c]))  # 2x2, rows = y, x
            eig = np.linalg.eigvalsh(cov)
            eig = np.clip(eig, 0.0, None)
            # eigvalsh returns ascending order.
            major = 4.0 * float(np.sqrt(eig[1]))
            minor = 4.0 * float(np.sqrt(eig[0]))
        else:
            major = minor = 1.0
        aspect = float(major / minor) if minor > 0 else float("inf")

        vals = intensity[mask]
        row = {
            "label": int(lab),
            "area_px": area,
            "perimeter_px": perimeter,
            "circularity": circularity,
            "major_axis_px": float(major),
            "minor_axis_px": float(minor),
            "aspect_ratio": aspect,
            "mean_intensity": float(np.mean(vals)),
            "min_intensity": float(np.min(vals)),
            "max_intensity": float(np.max(vals)),
            "centroid_y": centroid_y,
            "centroid_x": centroid_x,
        }
        if pixel_size_um is not None:
            try:
                ps = float(pixel_size_um)
            except (TypeError, ValueError) as exc:
                raise ValueError("pixel_size_um must be a positive number") from exc
            if ps > 0:
                row["area_um2"] = float(area) * ps * ps
                row["major_axis_um"] = float(major) * ps
                row["minor_axis_um"] = float(minor) * ps
        rows.append(row)

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("label").reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_segmentation(pred_mask, truth_mask) -> dict:
    """Compare a predicted mask with a ground-truth mask.

    Both masks may be boolean or labelled (any value > 0 is foreground).
    Returns a dict with iou, dice, precision, recall, counting_error,
    n_pred and n_truth (object counts from connected components).

    Raises:
        ValueError: if the shapes differ, or if the ground-truth mask
            contains no foreground (validation is undefined then).
            Metrics are never fabricated when no truth mask exists.
    """
    pred = np.asarray(pred_mask)
    truth = np.asarray(truth_mask)
    if pred.shape != truth.shape:
        raise ValueError(
            f"Shape mismatch: predicted mask {pred.shape} vs "
            f"ground-truth mask {truth.shape}"
        )
    pred_b = pred > 0
    truth_b = truth > 0
    if not np.any(truth_b):
        raise ValueError(
            "Ground-truth mask contains no foreground objects; "
            "validation metrics are undefined."
        )
    tp = int(np.count_nonzero(pred_b & truth_b))
    fp = int(np.count_nonzero(pred_b & ~truth_b))
    fn = int(np.count_nonzero(~pred_b & truth_b))
    union = int(np.count_nonzero(pred_b | truth_b))
    iou = tp / union if union else 0.0
    dice = (2.0 * tp) / (2.0 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0

    structure = np.ones((3, 3), dtype=int)
    _, n_pred = _ndi.label(pred_b, structure=structure)
    _, n_truth = _ndi.label(truth_b, structure=structure)
    counting_error = abs(n_pred - n_truth) / n_truth if n_truth else 0.0
    return {
        "iou": float(iou),
        "dice": float(dice),
        "precision": float(precision),
        "recall": float(recall),
        "counting_error": float(counting_error),
        "n_pred": int(n_pred),
        "n_truth": int(n_truth),
    }


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def export_measurements(df: pd.DataFrame, csv_path) -> str:
    """Write a measurements DataFrame to CSV. Returns the path as str."""
    if df is None:
        raise ValueError("No measurements to export")
    p = Path(csv_path)
    if p.parent and str(p.parent) not in ("", "."):
        p.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(p, index=False)
    return str(p)


def save_mask(mask, path) -> str:
    """Save a binary or labelled mask as PNG/TIFF.

    Boolean masks are saved as 0/255 uint8. Labelled masks are saved
    as uint8 (max < 256) or uint16.
    """
    from PIL import Image

    arr = np.asarray(mask)
    if arr.dtype == bool:
        out = (arr.astype(np.uint8)) * 255
    elif np.issubdtype(arr.dtype, np.integer):
        out = arr.astype(np.uint16) if int(arr.max(initial=0)) >= 256 else arr.astype(np.uint8)
    else:
        out = _to_uint8(arr)
    p = Path(path)
    if p.parent and str(p.parent) not in ("", "."):
        p.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out).save(p)
    return str(p)


def save_overlay(img, labelled, path) -> str:
    """Save an overlay image: original image with labelled objects coloured.

    Uses matplotlib (Agg) so it works headless.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    p = Path(path)
    if p.parent and str(p.parent) not in ("", "."):
        p.parent.mkdir(parents=True, exist_ok=True)

    base = np.asarray(img)
    lab = np.asarray(labelled)
    fig, ax = plt.subplots(figsize=(6, 6))
    if base.ndim == 2:
        ax.imshow(base, cmap="gray")
    else:
        ax.imshow(base)
    if lab is not None and np.any(lab > 0):
        masked = np.ma.masked_where(lab == 0, lab)
        ax.imshow(masked, cmap="jet", alpha=0.45, interpolation="nearest")
    ax.set_axis_off()
    fig.tight_layout(pad=0)
    fig.savefig(p, dpi=150, bbox_inches="tight", pad_inches=0)
    plt.close(fig)
    return str(p)


# ---------------------------------------------------------------------------
# Optional deep-learning segmentation (Cellpose)
# ---------------------------------------------------------------------------

def cellpose_segment(img, model_type: str = "cyto", diameter=None, **kwargs):
    """Segment with Cellpose, when it is installed.

    This is an optional engine only. The classical engine in
    :func:`segment` is always available and must be used when Cellpose
    is absent.

    Raises:
        RuntimeError: if Cellpose (or its model weights / API) is not
            available, with a clear installation message. Never crashes
            at import time.
    """
    try:
        from cellpose import models as _cp_models
    except Exception as exc:
        raise RuntimeError(
            "Cellpose is not installed. Install it with "
            "'pip install cellpose' (and its model weights) to enable "
            "deep-learning segmentation. Classical segmentation "
            "(Otsu / adaptive / watershed) remains fully available."
        ) from exc
    try:
        gray = to_grayscale(img)
        model = _cp_models.CellposeModel(gpu=False, model_type=model_type)
        masks, _, _, _ = model.eval(
            gray, diameter=diameter, channels=[0, 0], **kwargs
        )
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError(
            f"Cellpose segmentation failed ({exc}). Check the Cellpose "
            "installation and model weights, or use classical segmentation."
        ) from exc
    return np.asarray(masks, dtype=np.int32)
