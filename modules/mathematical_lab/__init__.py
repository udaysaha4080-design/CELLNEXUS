"""Mathematical Lab — interactive growth-model fitting for CELLNEXUS.

The widget is imported lazily so that importing this package does not
fail on systems without PySide6 installed; accessing
``MathematicalLabWidget`` then raises an informative ImportError.
"""

__all__ = ["MathematicalLabWidget"]


def __getattr__(name):
    if name == "MathematicalLabWidget":
        from .widget import MathematicalLabWidget

        return MathematicalLabWidget
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
