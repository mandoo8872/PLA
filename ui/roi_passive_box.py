"""
Palia-Link AI - Passive ROI Box
A transparent, click-through overlay that draws a colored border around the active ROI.
"""

from PyQt6.QtCore import Qt, QRect
from PyQt6.QtGui import QPainter, QPen, QColor
from PyQt6.QtWidgets import QWidget


class RoiPassiveBox(QWidget):
    """
    Shows a persistent, click-through border indicating the active region of interest (ROI).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_window()
        self._border_color = QColor(255, 165, 0, 180)  # Semi-transparent Orange
        self._border_width = 3

    def _setup_window(self):
        # Frameless, Stays on top, Tool (no taskbar icon), Translucent, and Click-through
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput  # Critical for click-through
            | Qt.WindowType.X11BypassWindowManagerHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def update_roi(self, left: int, top: int, width: int, height: int):
        """Move and resize the overlay to fit the ROI."""
        if width > 0 and height > 0:
            self.setGeometry(left, top, width, height)
            self.show()

    def hide_roi(self):
        """Hide the overlay."""
        self.hide()

    def paintEvent(self, event):
        """Draw the border."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(self._border_color)
        pen.setWidth(self._border_width)
        # We can also make it a dashed line to be less intrusive
        pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)

        # Draw a rectangle slightly inside the widget to prevent clipping of the border
        pad = self._border_width // 2
        rect = QRect(pad, pad, self.width() - self._border_width, self.height() - self._border_width)
        painter.drawRect(rect)
