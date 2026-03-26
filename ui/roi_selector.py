"""
Palia-Link AI — ROI Selector Overlay
Full-screen transparent overlay for selecting the chat region.
"""

import sys
from typing import Optional, Tuple

from PyQt6.QtCore import QPoint, QRect, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QApplication, QWidget


class RoiSelector(QWidget):
    """
    Full-screen transparent overlay.
    User drags to draw a rectangle → emits roi_selected(left, top, w, h).
    Press Escape to cancel.
    """

    roi_selected = pyqtSignal(int, int, int, int)  # left, top, width, height
    cancelled = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)

        # Cover entire screen
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.geometry()
            self.setGeometry(geo)

        self._start: Optional[QPoint] = None
        self._end: Optional[QPoint] = None
        self._drawing = False

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------

    def paintEvent(self, event):
        painter = QPainter(self)
        # Semi-transparent dark overlay
        painter.fillRect(self.rect(), QColor(0, 0, 0, 100))

        if self._start and self._end:
            rect = QRect(self._start, self._end).normalized()
            # Clear the selected region (show through)
            painter.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_Clear
            )
            painter.fillRect(rect, QColor(0, 0, 0, 0))

            # Draw border
            painter.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_SourceOver
            )
            pen = QPen(QColor(100, 180, 255, 200), 2)
            pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawRect(rect)

            # Size label
            painter.setPen(QColor(200, 220, 255, 230))
            label = f"{rect.width()} × {rect.height()}"
            painter.drawText(rect.bottomRight() + QPoint(5, 15), label)

        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._start = event.pos()
            self._end = event.pos()
            self._drawing = True

    def mouseMoveEvent(self, event):
        if self._drawing:
            self._end = event.pos()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._drawing:
            self._drawing = False
            self._end = event.pos()

            if self._start and self._end:
                rect = QRect(self._start, self._end).normalized()
                if rect.width() > 20 and rect.height() > 10:
                    # Convert to global coordinates
                    global_pos = self.mapToGlobal(rect.topLeft())
                    self.roi_selected.emit(
                        global_pos.x(),
                        global_pos.y(),
                        rect.width(),
                        rect.height(),
                    )
            self.close()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
            self.close()
