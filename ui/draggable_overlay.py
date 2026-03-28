"""
Palia-Link AI — Draggable Overlay Base Class
Encapsulates OS-level window management: Always-on-top, Frameless, Translucent, and Draggable.
"""

from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtWidgets import QWidget

class DraggableOverlay(QWidget):
    """
    Base class for any translucent, borderless, draggable overlay window.
    Handles the boilerplate window flags and mouse drag events.
    """

    def __init__(self, parent=None, opacity: float = 0.85):
        super().__init__(parent)
        self._dragging = False
        self._drag_start: QPoint | None = None
        self._opacity = opacity
        self._drag_height_limit = 32

        self._apply_window_flags()

    def _apply_window_flags(self):
        """Configure OS hints to make the window float above everything, transparent."""
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.X11BypassWindowManagerHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowOpacity(self._opacity)

    def set_overlay_opacity(self, opacity: float):
        """Public API to dynamically change overlay opacity."""
        self._opacity = opacity
        self.setWindowOpacity(self._opacity)

    # ------------------------------------------------------------------
    # Dragging (Mouse Events)
    # ------------------------------------------------------------------

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            # Only drag from the top margin (title bar)
            if event.pos().y() <= self._drag_height_limit:
                self._dragging = True
                self._drag_start = event.globalPosition().toPoint() - self.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging and self._drag_start:
            self.move(event.globalPosition().toPoint() - self._drag_start)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._dragging = False
        super().mouseReleaseEvent(event)

    # ------------------------------------------------------------------
    # Window State Persistence
    # ------------------------------------------------------------------

    def focusOutEvent(self, event):
        """
        Force the window to maintain logic flags (opacity/top level) 
        even when another app steals focus (Linux X11 persistence).
        """
        super().focusOutEvent(event)
        self.setWindowOpacity(self._opacity)
        
        flags = self.windowFlags()
        if not (flags & Qt.WindowType.WindowStaysOnTopHint):
            self.setWindowFlags(flags | Qt.WindowType.WindowStaysOnTopHint)
            
        self.show()
        self.raise_()
