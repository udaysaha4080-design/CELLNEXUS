"""Software / library version reporting for CELLNEXUS.

Pure-stdlib probing: never raises if an optional library is missing;
missing libraries are reported as ``"not installed"``.
"""
from __future__ import annotations

import importlib.util
import sys

__all__ = ["CELLNEXUS_VERSION", "get_versions"]

CELLNEXUS_VERSION = "1.0.0"

# (display key, import name, distribution / attribute to probe)
_LIBRARIES = [
    ("numpy", "numpy"),
    ("pandas", "pandas"),
    ("scipy", "scipy"),
    ("matplotlib", "matplotlib"),
    ("PIL", "PIL"),
    ("PySide6", "PySide6"),
    ("cv2", "cv2"),
    ("skimage", "skimage"),
    ("scanpy", "scanpy"),
    ("anndata", "anndata"),
    ("cellpose", "cellpose"),
    ("tifffile", "tifffile"),
    ("sklearn", "sklearn"),
]


def _version_of(module_name: str) -> str:
    """Return ``__version__`` for *module_name* or ``"not installed"``."""
    try:
        spec = importlib.util.find_spec(module_name)
    except (ImportError, ValueError):
        return "not installed"
    if spec is None:
        return "not installed"
    try:
        module = __import__(module_name)
    except Exception:
        return "not installed"
    version = getattr(module, "__version__", None)
    if version:
        return str(version)
    # Some packages (e.g. PIL) expose the version differently; fall back
    # to importlib.metadata.
    try:
        from importlib.metadata import version as _dist_version

        return str(_dist_version(module_name))
    except Exception:
        return "installed"


def get_versions() -> dict:
    """Return a dict of Python, CELLNEXUS and library versions.

    Every value is a version string, or ``"not installed"`` when the
    library cannot be imported.
    """
    versions = {
        "python": sys.version.split()[0],
        "cellnexus": CELLNEXUS_VERSION,
    }
    for key, module_name in _LIBRARIES:
        versions[key] = _version_of(module_name)
    return versions
