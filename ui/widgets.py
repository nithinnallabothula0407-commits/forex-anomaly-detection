import pyqtgraph as pg
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QHeaderView, QLabel, QFrame, QGraphicsDropShadowEffect
)
from PyQt6.QtCore import Qt, QRectF, QPointF, QTimer
from PyQt6.QtGui import (
    QPicture, QPainter, QBrush, QColor, QFont, QPen,
    QLinearGradient, QPainterPath
)
import numpy as np
from collections import deque
from typing import Dict, Any
import time

# ──────────────────────────────────────────────────────────────
# Design Tokens — Single source of truth for the entire UI
# ──────────────────────────────────────────────────────────────
COLORS = {
    "bg_primary":     "#070b14",
    "bg_surface":     "#0d1117",
    "bg_elevated":    "#161b22",
    "border_subtle":  "#21262d",
    "border_accent":  "#1f6feb33",
    "text_primary":   "#e6edf3",
    "text_secondary": "#8b949e",
    "text_muted":     "#484f58",
    "accent_blue":    "#58a6ff",
    "bull_green":     "#3fb950",
    "bear_red":       "#f85149",
    "warning_amber":  "#d29922",
    "purple_accent":  "#bc8cff",
}

FONT_FAMILY = "'Segoe UI', 'SF Pro Display', 'Inter', sans-serif"

# ──────────────────────────────────────────────────────────────
# PyQtGraph Global Config
# ──────────────────────────────────────────────────────────────
pg.setConfigOption('background', COLORS["bg_surface"])
pg.setConfigOption('foreground', COLORS["text_secondary"])
pg.setConfigOptions(antialias=True)


# ══════════════════════════════════════════════════════════════
# Widget Card Container — Premium wrapper for every panel
# ══════════════════════════════════════════════════════════════
class WidgetCard(QFrame):
    """Frosted-glass style card container wrapping each major widget."""

    def __init__(self, title: str = "", badge_text: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("WidgetCard")
        self.setStyleSheet(f"""
            QFrame#WidgetCard {{
                background-color: {COLORS['bg_surface']};
                border: 1px solid {COLORS['border_subtle']};
                border-radius: 8px;
            }}
        """)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

        if title:
            header = QFrame()
            header.setFixedHeight(36)
            header.setStyleSheet(f"""
                QFrame {{
                    background-color: {COLORS['bg_elevated']};
                    border-top-left-radius: 8px;
                    border-top-right-radius: 8px;
                    border-bottom: 1px solid {COLORS['border_subtle']};
                }}
            """)
            h_layout = QHBoxLayout(header)
            h_layout.setContentsMargins(14, 0, 14, 0)

            title_label = QLabel(title)
            title_label.setStyleSheet(f"""
                color: {COLORS['text_secondary']};
                font-family: {FONT_FAMILY};
                font-size: 11px;
                font-weight: 600;
                letter-spacing: 1.2px;
                background: transparent;
                border: none;
            """)
            h_layout.addWidget(title_label)

            if badge_text:
                badge = QLabel(badge_text)
                badge.setStyleSheet(f"""
                    color: {COLORS['accent_blue']};
                    background-color: {COLORS['bg_primary']};
                    font-family: {FONT_FAMILY};
                    font-size: 10px;
                    font-weight: 600;
                    padding: 2px 8px;
                    border-radius: 4px;
                    border: 1px solid {COLORS['border_subtle']};
                """)
                badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
                h_layout.addWidget(badge)

            # Live value readout slot (updated externally)
            self._value_label = QLabel("")
            self._value_label.setStyleSheet(f"""
                color: {COLORS['text_primary']};
                font-family: 'Consolas', 'SF Mono', monospace;
                font-size: 12px;
                font-weight: 700;
                background: transparent;
                border: none;
            """)
            self._value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            h_layout.addWidget(self._value_label)

            self._layout.addWidget(header)

    def set_live_value(self, text: str, color: str = None):
        if color:
            self._value_label.setStyleSheet(f"""
                color: {color};
                font-family: 'Consolas', 'SF Mono', monospace;
                font-size: 12px;
                font-weight: 700;
                background: transparent;
                border: none;
            """)
        self._value_label.setText(text)

    def add_content(self, widget: QWidget):
        self._layout.addWidget(widget)


# ══════════════════════════════════════════════════════════════
# Candlestick Item — Custom PyQtGraph Graphics Object
# ══════════════════════════════════════════════════════════════
class CandlestickItem(pg.GraphicsObject):
    def __init__(self):
        super().__init__()
        self.data = []
        self.picture = QPicture()
        self.generatePicture()

    def setData(self, data):
        self.data = data
        self.generatePicture()
        self.informViewBoundsChanged()

    def generatePicture(self):
        self.picture = QPicture()
        p = QPainter(self.picture)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = 0.3
        if len(self.data) > 1:
            w = (self.data[1][0] - self.data[0][0]) * 0.3

        wick_pen = pg.mkPen(COLORS["text_muted"], width=1)

        bull_body = QColor(COLORS["bull_green"])
        bull_pen = pg.mkPen(COLORS["bull_green"], width=1)
        bull_brush = QBrush(bull_body)

        bear_body = QColor(COLORS["bear_red"])
        bear_pen = pg.mkPen(COLORS["bear_red"], width=1)
        bear_brush = QBrush(bear_body)

        # Doji brush — very small body
        doji_brush = QBrush(QColor(COLORS["text_secondary"]))

        for (t, open_p, close_p, low_p, high_p) in self.data:
            # Draw wick
            p.setPen(wick_pen)
            p.drawLine(QPointF(t, low_p), QPointF(t, high_p))

            body_size = abs(close_p - open_p)
            if body_size < (high_p - low_p) * 0.02:
                # Doji — nearly flat candle
                p.setBrush(doji_brush)
                p.setPen(pg.mkPen(COLORS["text_secondary"], width=1))
            elif open_p > close_p:
                p.setBrush(bear_brush)
                p.setPen(bear_pen)
            else:
                p.setBrush(bull_brush)
                p.setPen(bull_pen)

            p.drawRect(QRectF(QPointF(t - w, open_p), QPointF(t + w, close_p)))

        p.end()

    def paint(self, p, *args):
        p.drawPicture(0, 0, self.picture)

    def boundingRect(self):
        return QRectF(self.picture.boundingRect())


# ══════════════════════════════════════════════════════════════
# Chart Widget — Enhanced Candlestick View
# ══════════════════════════════════════════════════════════════
class ChartWidget(QWidget):
    """Screen 1: Institutional-grade candlestick chart with trade overlays."""

    def __init__(self, buffer_size: int = 15):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Card wrapper
        self.card = WidgetCard(title="PRICE ACTION", badge_text="LIVE")
        layout.addWidget(self.card)

        # Chart container
        chart_container = QWidget()
        chart_layout = QVBoxLayout(chart_container)
        chart_layout.setContentsMargins(4, 4, 4, 4)
        chart_layout.setSpacing(0)

        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setStyleSheet(f"border: none; background-color: {COLORS['bg_surface']};")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.08)

        # Axis styling
        for axis_name in ['left', 'bottom']:
            axis = self.plot_widget.getAxis(axis_name)
            axis.setStyle(tickLength=-8)
            axis.setPen(pg.mkPen(COLORS["border_subtle"], width=1))
            axis.setTextPen(pg.mkPen(COLORS["text_muted"]))

        # Crosshair
        self.vLine = pg.InfiniteLine(angle=90, movable=False,
                                      pen=pg.mkPen(COLORS["text_muted"], width=0.8, style=Qt.PenStyle.DotLine))
        self.hLine = pg.InfiniteLine(angle=0, movable=False,
                                      pen=pg.mkPen(COLORS["text_muted"], width=0.8, style=Qt.PenStyle.DotLine))
        self.plot_widget.addItem(self.vLine, ignoreBounds=True)
        self.plot_widget.addItem(self.hLine, ignoreBounds=True)

        proxy = pg.SignalProxy(self.plot_widget.scene().sigMouseMoved, rateLimit=60, slot=self._mouse_moved)
        self._proxy = proxy  # prevent GC

        chart_layout.addWidget(self.plot_widget)
        self.card.add_content(chart_container)

        # Data state
        self.buffer_size = buffer_size
        self.candles = deque(maxlen=self.buffer_size)
        self.candlestick_item = CandlestickItem()
        self.plot_widget.addItem(self.candlestick_item)

        # Trade scatter overlay
        self.trade_scatter = pg.ScatterPlotItem(
            size=16,
            pen=pg.mkPen('#ffffff', width=1.5),
            symbol='t',  # triangle
        )
        self.plot_widget.addItem(self.trade_scatter)
        self.scatter_points = []

        # Current price tracking
        self._current_price = 0.0
        self._current_symbol = ""

    def _mouse_moved(self, evt):
        pos = evt[0]
        if self.plot_widget.sceneBoundingRect().contains(pos):
            mouse_point = self.plot_widget.getPlotItem().vb.mapSceneToView(pos)
            self.vLine.setPos(mouse_point.x())
            self.hLine.setPos(mouse_point.y())

    def update_price(self, data: Dict[str, Any]) -> None:
        t = float(data.get("time", len(self.candles)))
        open_p = float(data.get("open", data.get("price", 0.0)))
        high_p = float(data.get("high", data.get("price", 0.0)))
        low_p = float(data.get("low", data.get("price", 0.0)))
        close_p = float(data.get("close", data.get("price", 0.0)))

        new_candle = (t, open_p, close_p, low_p, high_p)

        if len(self.candles) > 0 and self.candles[-1][0] == t:
            self.candles[-1] = new_candle
        else:
            self.candles.append(new_candle)

        self.candlestick_item.setData(list(self.candles))

        # Update live price in card header
        self._current_price = close_p
        self._current_symbol = data.get("symbol", "")
        color = COLORS["bull_green"] if close_p >= open_p else COLORS["bear_red"]
        self.card.set_live_value(f"{self._current_symbol}  {close_p:.5f}", color)

    def add_trade(self, data: Dict[str, Any]) -> None:
        action = data.get("action", "")
        price = data.get("price", 0.0)

        if action == "BUY":
            brush = COLORS["bull_green"]
            symbol = 't1'  # up triangle
        else:
            brush = COLORS["bear_red"]
            symbol = 't'   # down triangle

        x_pos = self.candles[-1][0] if self.candles else 0

        self.scatter_points.append(
            {"pos": (x_pos, price), "data": 1, "brush": pg.mkBrush(brush), "symbol": symbol, "size": 18}
        )
        self.trade_scatter.setData(self.scatter_points)


# ══════════════════════════════════════════════════════════════
# Oscillator Widget — Z-Score / MACD Wave Visualization
# ══════════════════════════════════════════════════════════════
class OscillatorWidget(QWidget):
    """Screen 2: Professional oscillator with gradient fills and danger zones."""

    def __init__(self, buffer_size: int = 500):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Card wrapper
        self.card = WidgetCard(title="SIGNAL OSCILLATOR", badge_text="Z-SCORE")
        layout.addWidget(self.card)

        osc_container = QWidget()
        osc_layout = QVBoxLayout(osc_container)
        osc_layout.setContentsMargins(4, 4, 4, 4)
        osc_layout.setSpacing(0)

        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setStyleSheet(f"border: none; background-color: {COLORS['bg_surface']};")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.06)

        # Axis styling
        for axis_name in ['left', 'bottom']:
            axis = self.plot_widget.getAxis(axis_name)
            axis.setStyle(tickLength=-8)
            axis.setPen(pg.mkPen(COLORS["border_subtle"], width=1))
            axis.setTextPen(pg.mkPen(COLORS["text_muted"]))

        osc_layout.addWidget(self.plot_widget)
        self.card.add_content(osc_container)

        self.buffer_size = buffer_size
        self.values = deque(maxlen=self.buffer_size)

        # Zero line — emphasized
        zero_line = pg.InfiniteLine(
            angle=0, pos=0,
            pen=pg.mkPen(COLORS["text_muted"], width=1, style=Qt.PenStyle.DashLine)
        )
        self.plot_widget.addItem(zero_line)

        # Danger zone fills — translucent red regions
        self.upper_region = pg.LinearRegionItem(
            values=[2.0, 5.0], orientation='horizontal', movable=False,
            brush=pg.mkBrush(248, 81, 73, 18)
        )
        self.upper_region.setZValue(-10)
        for line in self.upper_region.lines:
            line.setPen(pg.mkPen(None))
        self.plot_widget.addItem(self.upper_region)

        self.lower_region = pg.LinearRegionItem(
            values=[-5.0, -2.0], orientation='horizontal', movable=False,
            brush=pg.mkBrush(248, 81, 73, 18)
        )
        self.lower_region.setZValue(-10)
        for line in self.lower_region.lines:
            line.setPen(pg.mkPen(None))
        self.plot_widget.addItem(self.lower_region)

        # Main oscillator curve with gradient fill
        self.osc_curve = self.plot_widget.plot(
            pen=pg.mkPen(COLORS["purple_accent"], width=2),
            fillLevel=0.0,
            fillBrush=pg.mkBrush(188, 140, 255, 30)
        )

        # Threshold lines
        self.upper_line = pg.InfiniteLine(
            angle=0,
            pen=pg.mkPen(COLORS["bear_red"], width=1, style=Qt.PenStyle.DashLine)
        )
        self.lower_line = pg.InfiniteLine(
            angle=0,
            pen=pg.mkPen(COLORS["bear_red"], width=1, style=Qt.PenStyle.DashLine)
        )
        self.plot_widget.addItem(self.upper_line)
        self.plot_widget.addItem(self.lower_line)
        self.upper_line.setPos(2.0)
        self.lower_line.setPos(-2.0)

        # Current value tracking
        self._current_value = 0.0

    def update_oscillator(self, data: Dict[str, Any]) -> None:
        val = data.get("value", 0.0)
        upper = data.get("upper_bound", 2.0)
        lower = data.get("lower_bound", -2.0)

        self.values.append(val)
        self._current_value = val

        x_data = list(range(len(self.values)))
        y_data = list(self.values)
        self.osc_curve.setData(x_data, y_data)

        # Adaptive thresholds
        if self.upper_line.value() != upper:
            self.upper_line.setPos(upper)
            self.upper_region.setRegion([upper, upper + 3.0])
        if self.lower_line.value() != lower:
            self.lower_line.setPos(lower)
            self.lower_region.setRegion([lower - 3.0, lower])

        # Update header value
        if abs(val) > abs(upper):
            color = COLORS["bear_red"]
        elif abs(val) < 0.5:
            color = COLORS["bull_green"]
        else:
            color = COLORS["text_primary"]

        self.card.set_live_value(f"{val:+.4f}", color)


# ══════════════════════════════════════════════════════════════
# Stats / Trade Panel — Execution Log
# ══════════════════════════════════════════════════════════════
class StatsWidget(QWidget):
    """Screen 3: Professional execution grid with direction pills and alternating rows."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Card wrapper
        self.card = WidgetCard(title="EXECUTION LOG", badge_text="0 FILLS")
        layout.addWidget(self.card)

        table_container = QWidget()
        table_layout = QVBoxLayout(table_container)
        table_layout.setContentsMargins(0, 0, 0, 0)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["TICKET", "STRATEGY", "SYMBOL", "SIDE", "EXEC PRICE"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        # Premium table stylesheet
        self.table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {COLORS['bg_surface']};
                color: {COLORS['text_primary']};
                gridline-color: transparent;
                border: none;
                font-family: 'Consolas', 'SF Mono', 'Fira Code', monospace;
                font-size: 12px;
                outline: none;
                selection-background-color: {COLORS['bg_elevated']};
                selection-color: {COLORS['text_primary']};
            }}
            QTableWidget::item {{
                padding: 8px 12px;
                border-bottom: 1px solid {COLORS['border_subtle']};
            }}
            QTableWidget::item:alternate {{
                background-color: {COLORS['bg_primary']};
            }}
            QHeaderView::section {{
                background-color: {COLORS['bg_elevated']};
                color: {COLORS['text_muted']};
                font-family: {FONT_FAMILY};
                font-weight: 700;
                font-size: 10px;
                letter-spacing: 1px;
                border: none;
                border-bottom: 2px solid {COLORS['border_subtle']};
                padding: 8px 12px;
                text-align: left;
            }}
            QHeaderView {{
                background-color: {COLORS['bg_elevated']};
                border: none;
            }}
            QScrollBar:vertical {{
                background-color: {COLORS['bg_surface']};
                width: 8px;
                margin: 0px;
                border: none;
            }}
            QScrollBar::handle:vertical {{
                background-color: {COLORS['border_subtle']};
                min-height: 30px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: {COLORS['text_muted']};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                background: none;
            }}
        """)

        self.table.setAlternatingRowColors(True)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

        # Empty state
        self._empty_label = QLabel("Awaiting first trade execution…")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setStyleSheet(f"""
            color: {COLORS['text_muted']};
            font-family: {FONT_FAMILY};
            font-size: 13px;
            font-style: italic;
            padding: 40px;
            background: transparent;
        """)

        table_layout.addWidget(self._empty_label)
        table_layout.addWidget(self.table)
        self.table.hide()

        self.card.add_content(table_container)

        self.active_trades = {}
        self._trade_count = 0

    def add_trade(self, data: Dict[str, Any]) -> None:
        ticket = str(data.get("ticket", "Unknown"))
        if ticket in self.active_trades:
            return

        # First trade — show table, hide empty state
        if self._trade_count == 0:
            self._empty_label.hide()
            self.table.show()

        self._trade_count += 1

        row = self.table.rowCount()
        self.table.insertRow(row)

        action = data.get("action", "UNKNOWN")
        strategy = data.get("strategy", "")
        symbol = data.get("symbol", "")
        price = float(data.get("price", 0.0))

        # Ticket — monospace
        ticket_item = QTableWidgetItem(ticket)
        ticket_item.setForeground(QColor(COLORS["text_secondary"]))
        self.table.setItem(row, 0, ticket_item)

        # Strategy
        strat_item = QTableWidgetItem(strategy.replace("_", " ").title())
        strat_item.setForeground(QColor(COLORS["text_secondary"]))
        self.table.setItem(row, 1, strat_item)

        # Symbol
        sym_item = QTableWidgetItem(symbol)
        sym_item.setForeground(QColor(COLORS["accent_blue"]))
        font = sym_item.font()
        font.setBold(True)
        sym_item.setFont(font)
        self.table.setItem(row, 2, sym_item)

        # Direction — colored pill style
        dir_item = QTableWidgetItem(f"  {action}  ")
        dir_color = COLORS["bull_green"] if action == "BUY" else COLORS["bear_red"]
        dir_item.setForeground(QColor(dir_color))
        dir_font = dir_item.font()
        dir_font.setBold(True)
        dir_item.setFont(dir_font)
        self.table.setItem(row, 3, dir_item)

        # Execution price
        price_item = QTableWidgetItem(f"{price:.5f}")
        price_item.setForeground(QColor(COLORS["text_primary"]))
        self.table.setItem(row, 4, price_item)

        self.active_trades[ticket] = row

        # Update badge count
        self.card._value_label.setText("")
        # Update badge through card header badge approach
        # We update the badge text with trade count
        self._update_fill_count()

        # Auto-scroll to latest
        self.table.scrollToBottom()

    def _update_fill_count(self):
        """Update the card title badge with current fill count."""
        # We access the header to update the badge
        header_frame = self.card._layout.itemAt(0)
        if header_frame:
            widget = header_frame.widget()
            if widget:
                badge_label = widget.findChildren(QLabel)
                for lbl in badge_label:
                    if "FILLS" in lbl.text() or lbl.text().startswith("0"):
                        lbl.setText(f"{self._trade_count} FILLS")
                        break


# ══════════════════════════════════════════════════════════════
# Metrics Bar — KPI Strip
# ══════════════════════════════════════════════════════════════
class MetricsBar(QWidget):
    """Horizontal strip of live KPI mini-cards."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(64)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self._metrics = {}
        metrics_config = [
            ("total_trades", "TOTAL TRADES", "0", COLORS["text_primary"]),
            ("buy_count",    "BUYS",         "0", COLORS["bull_green"]),
            ("sell_count",   "SELLS",        "0", COLORS["bear_red"]),
            ("last_price",   "LAST PRICE",   "—", COLORS["accent_blue"]),
            ("osc_value",    "OSCILLATOR",   "—", COLORS["purple_accent"]),
        ]

        for key, label, default_val, accent in metrics_config:
            card = self._create_metric_card(label, default_val, accent)
            layout.addWidget(card["frame"])
            self._metrics[key] = card

    def _create_metric_card(self, label: str, value: str, accent: str) -> dict:
        frame = QFrame()
        frame.setStyleSheet(f"""
            QFrame {{
                background-color: {COLORS['bg_surface']};
                border: 1px solid {COLORS['border_subtle']};
                border-radius: 6px;
            }}
        """)

        fl = QVBoxLayout(frame)
        fl.setContentsMargins(12, 6, 12, 6)
        fl.setSpacing(2)

        lbl = QLabel(label)
        lbl.setStyleSheet(f"""
            color: {COLORS['text_muted']};
            font-family: {FONT_FAMILY};
            font-size: 9px;
            font-weight: 600;
            letter-spacing: 1px;
            background: transparent;
            border: none;
        """)

        val_lbl = QLabel(value)
        val_lbl.setStyleSheet(f"""
            color: {accent};
            font-family: 'Consolas', 'SF Mono', monospace;
            font-size: 16px;
            font-weight: 700;
            background: transparent;
            border: none;
        """)

        fl.addWidget(lbl)
        fl.addWidget(val_lbl)

        return {"frame": frame, "label": lbl, "value": val_lbl, "accent": accent}

    def update_metric(self, key: str, value: str, color: str = None):
        if key in self._metrics:
            self._metrics[key]["value"].setText(value)
            if color:
                self._metrics[key]["value"].setStyleSheet(f"""
                    color: {color};
                    font-family: 'Consolas', 'SF Mono', monospace;
                    font-size: 16px;
                    font-weight: 700;
                    background: transparent;
                    border: none;
                """)
