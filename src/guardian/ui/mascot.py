"""A small code-drawn Guardian mascot for the dashboard hero."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QRadialGradient
from PySide6.QtWidgets import QWidget


class GuardianMascot(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(92, 102)
        self.setAccessibleName("Guardian robot mascot")

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt event name
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        glow = QRadialGradient(46, 47, 45)
        glow.setColorAt(0, QColor(144, 85, 255, 75))
        glow.setColorAt(1, QColor(144, 85, 255, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(2, 2, 88, 88)

        painter.setBrush(QColor("#6034b1"))
        painter.setPen(QColor("#49d8f4"))
        painter.drawRoundedRect(17, 21, 58, 51, 22, 22)
        painter.setBrush(QColor("#d7f6ff"))
        painter.setPen(QColor("#35caff"))
        painter.drawRoundedRect(24, 29, 44, 36, 16, 16)
        painter.setBrush(QColor("#08152d"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(27, 34, 38, 27, 12, 12)

        painter.setBrush(QColor("#20d9ff"))
        painter.drawEllipse(35, 43, 6, 8)
        painter.drawEllipse(51, 43, 6, 8)
        painter.setBrush(QColor("#9a6cf0"))
        painter.drawRoundedRect(9, 39, 10, 20, 5, 5)
        painter.drawRoundedRect(73, 39, 10, 20, 5, 5)

        body = QPainterPath()
        body.moveTo(31, 71)
        body.quadTo(46, 64, 61, 71)
        body.lineTo(69, 90)
        body.quadTo(46, 99, 23, 90)
        body.closeSubpath()
        painter.setBrush(QColor("#b9eaff"))
        painter.setPen(QColor("#49d8f4"))
        painter.drawPath(body)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#22cbfa"))
        painter.drawRoundedRect(38, 76, 16, 6, 3, 3)
        painter.end()
