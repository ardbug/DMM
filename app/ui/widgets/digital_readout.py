"""大字号读数：自绘固定字符格，避免 QLabel 每次 setText 的布局/重绘开销。"""

from __future__ import annotations

import time

from PySide6.QtCore import QRect, QSize, Qt, QTimer
from PySide6.QtGui import QFont, QFontMetrics, QPainter, QPalette
from PySide6.QtWidgets import QWidget

from app.ui.widgets.common import FIELD_WIDTH

_UNIT_BLOCK = 120


class DigitalReadout(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = " " * FIELD_WIDTH
        self._unit = ""
        self._value_font = QFont("Consolas", 64, QFont.Weight.DemiBold)
        self._unit_font = QFont("Consolas", 44, QFont.Weight.Medium)
        self._read_active = False
        self._star_visible = False
        self._star_hidden_at = 0.0
        self._star_timer = QTimer(self)
        self._star_timer.setSingleShot(True)
        self._star_timer.timeout.connect(self._show_star)
        self.last_paint_ms = 0.0
        self.setMinimumHeight(110)
        self.setSizePolicy(
            self.sizePolicy().horizontalPolicy(),
            self.sizePolicy().verticalPolicy(),
        )

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt 命名
        return QSize(560, 180)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt 命名
        return QSize(220, 100)

    @property
    def display_unit(self) -> str:
        return self._unit

    @property
    def decimals(self) -> int:
        text = self._text.strip()
        if "E" in text:
            text = text.split("E", 1)[0]
        if "." not in text:
            return 0
        return len(text.split(".", 1)[1].rstrip())

    def set_read_active(self, active: bool) -> None:
        active = bool(active)
        self._read_active = active
        if not active:
            self._star_hidden_at = time.monotonic()
            self._star_timer.stop()
            if self._star_visible:
                self._star_visible = False
                self.update()
            return
        if self._star_visible:
            return
        elapsed = time.monotonic() - self._star_hidden_at
        if self._star_hidden_at == 0.0 or elapsed >= 0.1:
            self._show_star()
        else:
            self._star_timer.start(int((0.1 - elapsed) * 1000) + 1)

    def _show_star(self) -> None:
        if self._read_active and not self._star_visible:
            self._star_visible = True
            self.update()

    def set_value(self, text: str, unit: str) -> None:
        if text == self._text and unit == self._unit:
            return
        self._text = text
        self._unit = unit
        self.update()

    def fit_font(self) -> None:
        available_width = max(120, self.width() - _UNIT_BLOCK - 8)
        available_height = max(60, int(self.height() * 0.72))
        chosen = 32
        for size in range(120, 30, -2):
            font = QFont("Consolas", size, QFont.Weight.DemiBold)
            metrics = QFontMetrics(font)
            if (
                metrics.horizontalAdvance("0" * FIELD_WIDTH) <= available_width
                and metrics.height() <= available_height
            ):
                chosen = size
                break
        self._value_font = QFont("Consolas", chosen, QFont.Weight.DemiBold)
        self._unit_font = QFont(
            "Consolas",
            max(24, min(56, chosen * 2 // 3)),
            QFont.Weight.Medium,
        )

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        started = time.perf_counter_ns()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        group = (
            QPalette.ColorGroup.Active
            if self.isEnabled()
            else QPalette.ColorGroup.Disabled
        )
        painter.setPen(self.palette().color(group, QPalette.ColorRole.WindowText))
        painter.setFont(self._value_font)
        value_rect = QRect(0, 0, max(10, self.width() - _UNIT_BLOCK - 8), self.height())
        painter.drawText(
            value_rect,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            self._text,
        )
        if self._star_visible:
            star_font = QFont(
                "Consolas", max(14, int(self.height() * 0.16)),
                QFont.Weight.Bold
            )
            painter.setFont(star_font)
            star_metrics = QFontMetrics(star_font)
            value_metrics = QFontMetrics(self._value_font)
            text_width = value_metrics.horizontalAdvance(self._text)
            text_left = max(
                value_rect.left(),
                value_rect.right() - text_width + 1,
            )
            sign_width = value_metrics.horizontalAdvance(self._text[:1])
            star_width = max(20, star_metrics.horizontalAdvance("*") + 8)
            star_x = text_left + sign_width // 2 - star_width // 2
            star_x = max(0, min(self.width() - star_width, star_x))
            star_height = max(20, star_metrics.height())
            star_y = max(0, self.height() - star_height - 2)
            painter.setPen(
                self.palette().color(group, QPalette.ColorRole.WindowText)
            )
            painter.drawText(
                QRect(star_x, star_y, star_width, star_height),
                Qt.AlignmentFlag.AlignCenter,
                "*",
            )
        if self._unit:
            painter.setFont(self._unit_font)
            painter.setPen(self.palette().color(group, QPalette.ColorRole.Text))
            unit_rect = QRect(
                self.width() - _UNIT_BLOCK + 4,
                int(self.height() * 0.58),
                _UNIT_BLOCK - 4,
                int(self.height() * 0.30),
            )
            painter.drawText(
                unit_rect,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                self._unit,
            )
        painter.end()
        self.last_paint_ms = (time.perf_counter_ns() - started) / 1_000_000

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        super().resizeEvent(event)
        self.fit_font()
        self.update()
