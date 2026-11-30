"""Genomic Lab module for CELLNEXUS (single-cell RNA-seq analysis)."""

try:
    from .widget import GenomicLabWidget, PY_SIDE6_AVAILABLE
except Exception:  # PySide6 missing -- widget raises a clear error on use
    GenomicLabWidget = None  # type: ignore
    PY_SIDE6_AVAILABLE = False

__all__ = ["GenomicLabWidget", "PY_SIDE6_AVAILABLE"]
