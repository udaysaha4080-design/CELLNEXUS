"""CELLNEXUS Image Lab module.

Exports :class:`ImageLabWidget`, the desktop GUI for microscopy image
analysis. The widget guards its PySide6 import, so importing this
package never fails on a machine without PySide6 installed — creating
the widget then raises a clear RuntimeError instead.
"""

from .widget import ImageLabWidget

__all__ = ["ImageLabWidget"]
