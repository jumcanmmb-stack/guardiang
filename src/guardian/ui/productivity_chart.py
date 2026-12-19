"""A small chart of recorded activity categories."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from guardian.monitoring.models import ActivityCategory

CATEGORY_COLORS = {
    ActivityCategory.PRODUCTIVE: "#16d69a",
    ActivityCategory.NEEDS_CHECKING: "#f2ce51",
    ActivityCategory.LIKELY_DISTRACTION: "#ff646b",
}


class ProductivityChart(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._seconds = {category: 0 for category in ActivityCategory}
        self.setFixedSize(150, 150)
        self.setAccessibleName("Productivity time chart")

    def set_seconds(self, seconds: dict[ActivityCategory, int]) -> None:
        self._seconds = seconds.copy()
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        ring = QRectF(12, 12, 126, 126)
        pen = QPen(QColor("#263654"), 13)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(pen)
        painter.drawArc(ring, 0, 360 * 16)
        total = sum(self._seconds.values())
        angle = 90 * 16
        if total:
            for category, color in CATEGORY_COLORS.items():
                span = round(360 * 16 * self._seconds.get(category, 0) / total)
                pen.setColor(QColor(color))
                painter.setPen(pen)
                painter.drawArc(ring, angle, -span)
                angle -= span
        percent = round(100 * self._seconds[ActivityCategory.PRODUCTIVE] / total) if total else None
        painter.setPen(QColor("#edf3ff"))
        font = QFont(self.font())
        font.setPointSize(21)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(QRectF(0, 44, 150, 36), Qt.AlignmentFlag.AlignCenter,
                         f"{percent}%" if percent is not None else "—")
        font.setPointSize(9)
        font.setBold(False)
        painter.setFont(font)
        painter.drawText(QRectF(0, 80, 150, 22), Qt.AlignmentFlag.AlignCenter, "Productive")
        painter.end()
