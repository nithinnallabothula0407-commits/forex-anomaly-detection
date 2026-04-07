"""
══════════════════════════════════════════════════════════════════════
  Quantitative Trading Terminal — Standalone Demo
  Bloomberg-grade dark-mode dashboard with synthetic M15 OHLC data.
  
  Run:  python demo_dashboard.py
  Deps: PyQt6, pyqtgraph, numpy, pandas
══════════════════════════════════════════════════════════════════════
"""

import sys
import time
import numpy as np
import pandas as pd
import pyqtgraph as pg

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QFrame, QLabel, QTextEdit, QPushButton, QSpinBox,
    QGridLayout, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt6.QtGui import (
    QColor, QPainter, QPicture, QBrush, QFont, QLinearGradient,
    QPainterPath, QPen
)


# ══════════════════════════════════════════════════════════════
# DESIGN TOKENS
# ══════════════════════════════════════════════════════════════
C = {
    "bg_base":        "#06090f",
    "bg_surface":     "#0c1018",
    "bg_elevated":    "#141a24",
    "bg_card":        "#111720",
    "border":         "#1c2333",
    "border_accent":  "#1f6feb44",
    "text_bright":    "#e6edf3",
    "text_primary":   "#c9d1d9",
    "text_secondary": "#8b949e",
    "text_muted":     "#484f58",
    "accent":         "#58a6ff",
    "accent_dim":     "#1f6feb",
    "bull":           "#3fb950",
    "bull_dim":       "#238636",
    "bear":           "#f85149",
    "bear_dim":       "#da3633",
    "purple":         "#bc8cff",
    "purple_dim":     "#8957e5",
    "amber":          "#d29922",
    "cyan":           "#39d2c0",
}

FONT = "'Segoe UI', 'SF Pro Display', 'Inter', sans-serif"
MONO = "'Cascadia Code', 'Consolas', 'SF Mono', 'Fira Code', monospace"

# PyQtGraph global config
pg.setConfigOption('background', C["bg_surface"])
pg.setConfigOption('foreground', C["text_secondary"])
pg.setConfigOptions(antialias=True)


# ══════════════════════════════════════════════════════════════
# SYNTHETIC DATA GENERATOR
# ══════════════════════════════════════════════════════════════
def generate_synthetic_ohlc(n: int = 100, seed: int = 42) -> pd.DataFrame:
    """Generate n rows of realistic M15 OHLC with correlated Z-score."""
    rng = np.random.default_rng(seed)

    # Start from a realistic forex price
    base_price = 1.08500  # EURUSD-like
    timestamps = pd.date_range("2026-04-07 00:00", periods=n, freq="15min")

    opens = np.empty(n)
    highs = np.empty(n)
    lows = np.empty(n)
    closes = np.empty(n)

    opens[0] = base_price
    for i in range(n):
        if i > 0:
            opens[i] = closes[i - 1] + rng.normal(0, 0.00005)

        # Realistic M15 candle body + wicks
        body = rng.normal(0, 0.00035)
        upper_wick = abs(rng.normal(0, 0.00025))
        lower_wick = abs(rng.normal(0, 0.00025))

        closes[i] = opens[i] + body

        if closes[i] >= opens[i]:
            highs[i] = closes[i] + upper_wick
            lows[i] = opens[i] - lower_wick
        else:
            highs[i] = opens[i] + upper_wick
            lows[i] = closes[i] - lower_wick

    # Z-score: rolling spread mean-reversion oscillator
    spread = closes - np.convolve(closes, np.ones(20) / 20, mode='same')
    z_scores = np.zeros(n)
    for i in range(20, n):
        window = spread[i - 20:i]
        std = np.std(window)
        if std > 0:
            z_scores[i] = (spread[i] - np.mean(window)) / std

    # Add some dramatic spikes for visual interest
    z_scores[35] = 2.8
    z_scores[36] = 3.1
    z_scores[62] = -2.6
    z_scores[63] = -2.9
    z_scores[88] = 2.4

    return pd.DataFrame({
        "time": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "z_score": z_scores
    })


# ══════════════════════════════════════════════════════════════
# CANDLESTICK GRAPHICS OBJECT
# ══════════════════════════════════════════════════════════════
class CandlestickItem(pg.GraphicsObject):
    """High-performance custom candlestick renderer using QPicture caching."""

    def __init__(self):
        super().__init__()
        self.data = []
        self.picture = QPicture()
        self._generate()

    def set_data(self, data: list):
        """data = list of (index, open, high, low, close)"""
        self.data = data
        self._generate()
        self.informViewBoundsChanged()
        self.update()

    def _generate(self):
        self.picture = QPicture()
        if not self.data:
            return

        p = QPainter(self.picture)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = 0.35  # half-width of candle body

        for (idx, o, h, l, c) in self.data:
            bullish = c >= o

            # Wick
            wick_color = QColor(C["bull_dim"] if bullish else C["bear_dim"])
            p.setPen(QPen(wick_color, 1.2))
            p.drawLine(QPointF(idx, l), QPointF(idx, h))

            # Body
            body_color = QColor(C["bull"] if bullish else C["bear"])
            p.setPen(QPen(body_color, 1.0))
            p.setBrush(QBrush(body_color))

            body_top = max(o, c)
            body_bottom = min(o, c)
            body_height = body_top - body_bottom

            # Minimum visible body for doji candles
            if body_height < (h - l) * 0.015:
                p.setPen(QPen(QColor(C["text_muted"]), 1.5))
                p.setBrush(QBrush(QColor(C["text_muted"])))
                p.drawRect(QRectF(idx - w, o - 0.000005, 2 * w, 0.00001))
            else:
                p.drawRect(QRectF(idx - w, body_bottom, 2 * w, body_height))

        p.end()

    def paint(self, p, *args):
        p.drawPicture(0, 0, self.picture)

    def boundingRect(self):
        return QRectF(self.picture.boundingRect())


# ══════════════════════════════════════════════════════════════
# WIDGET CARD CONTAINER
# ══════════════════════════════════════════════════════════════
class CardFrame(QFrame):
    """Frosted-glass panel wrapper with micro-title header."""

    def __init__(self, title: str = "", badge: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("CardFrame")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

        self.setStyleSheet(f"""
            QFrame#CardFrame {{
                background-color: {C['bg_card']};
                border: 1px solid {C['border']};
                border-radius: 8px;
            }}
        """)

        if title:
            header = QFrame()
            header.setFixedHeight(34)
            header.setStyleSheet(f"""
                QFrame {{
                    background-color: {C['bg_elevated']};
                    border-top-left-radius: 8px;
                    border-top-right-radius: 8px;
                    border-bottom: 1px solid {C['border']};
                }}
            """)
            hl = QHBoxLayout(header)
            hl.setContentsMargins(14, 0, 14, 0)

            t = QLabel(title)
            t.setStyleSheet(f"""
                color: {C['text_secondary']};
                font-family: {FONT};
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 1.4px;
                background: transparent; border: none;
            """)
            hl.addWidget(t)

            if badge:
                b = QLabel(badge)
                b.setStyleSheet(f"""
                    color: {C['accent']};
                    background: {C['bg_base']};
                    font-family: {FONT};
                    font-size: 9px;
                    font-weight: 700;
                    padding: 2px 8px;
                    border-radius: 3px;
                    border: 1px solid {C['border']};
                """)
                hl.addWidget(b)

            hl.addStretch()

            self._value_label = QLabel("")
            self._value_label.setStyleSheet(f"""
                color: {C['text_bright']};
                font-family: {MONO};
                font-size: 12px;
                font-weight: 700;
                background: transparent; border: none;
            """)
            self._value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            hl.addWidget(self._value_label)

            self._layout.addWidget(header)

    def set_value(self, text: str, color: str = None):
        if hasattr(self, '_value_label'):
            if color:
                self._value_label.setStyleSheet(f"""
                    color: {color};
                    font-family: {MONO};
                    font-size: 12px;
                    font-weight: 700;
                    background: transparent; border: none;
                """)
            self._value_label.setText(text)

    def add(self, widget):
        self._layout.addWidget(widget)


# ══════════════════════════════════════════════════════════════
# MAIN DASHBOARD WINDOW
# ══════════════════════════════════════════════════════════════
class TradingDashboard(QMainWindow):
    """Bloomberg-grade quantitative trading terminal demo."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("◆ Quantitative Trading Terminal — M15 Analytics")
        self.resize(1500, 950)

        # Generate synthetic data
        self.df = generate_synthetic_ohlc(100)
        self._engine_running = False
        self._log_lines = 0
        self._z_threshold = 2.0

        # Build UI
        self.setStyleSheet(self._global_qss())

        central = QWidget()
        central.setObjectName("Central")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header
        root.addWidget(self._build_header())

        # Body
        body_layout = QHBoxLayout()
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        # Sidebar
        body_layout.addWidget(self._build_sidebar())

        # Main content
        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(10, 10, 10, 6)
        cl.setSpacing(8)

        # Metrics strip
        cl.addWidget(self._build_metrics_strip())

        # Chart + Right panel splitter
        main_h_splitter = QSplitter(Qt.Orientation.Horizontal)
        main_h_splitter.setHandleWidth(3)

        # Left: Charts stacked vertically
        chart_v_splitter = QSplitter(Qt.Orientation.Vertical)
        chart_v_splitter.setHandleWidth(3)

        chart_v_splitter.addWidget(self._build_price_chart())
        chart_v_splitter.addWidget(self._build_oscillator_chart())
        chart_v_splitter.setSizes([550, 220])

        main_h_splitter.addWidget(chart_v_splitter)

        # Right: Telemetry + Controls
        right_panel = QWidget()
        rpl = QVBoxLayout(right_panel)
        rpl.setContentsMargins(0, 0, 0, 0)
        rpl.setSpacing(8)
        rpl.addWidget(self._build_console_panel())
        rpl.addWidget(self._build_control_panel())

        main_h_splitter.addWidget(right_panel)
        main_h_splitter.setSizes([1000, 380])

        cl.addWidget(main_h_splitter)
        body_layout.addWidget(content)
        root.addLayout(body_layout)

        # Status bar
        root.addWidget(self._build_status_bar())

        # Populate charts with data
        self._render_all_data()

        # Simulated live log feed
        self._log_timer = QTimer()
        self._log_timer.timeout.connect(self._simulate_log_entry)
        self._log_timer.start(1500)

        # Initial log entries
        self._log("SYS", "Quantitative Trading Terminal initialized.", C["accent"])
        self._log("DATA", f"Loaded {len(self.df)} synthetic M15 candles.", C["cyan"])
        self._log("ZMQ", "SUB socket bound to tcp://127.0.0.1:5555", C["text_secondary"])
        self._log("RISK", f"Z-Score threshold set to ±{self._z_threshold:.1f}", C["amber"])

    # ═══════════════════════════════════════════════════════
    # HEADER
    # ═══════════════════════════════════════════════════════
    def _build_header(self) -> QFrame:
        h = QFrame()
        h.setObjectName("Header")
        h.setFixedHeight(50)
        h.setStyleSheet(f"""
            QFrame#Header {{
                background-color: {C['bg_base']};
                border-bottom: 1px solid {C['border']};
            }}
        """)

        layout = QHBoxLayout(h)
        layout.setContentsMargins(18, 0, 18, 0)
        layout.setSpacing(14)

        # Logo
        logo = QLabel("◆")
        logo.setStyleSheet(f"color: {C['accent']}; font-size: 22px; font-weight: 900; background:transparent; border:none;")
        layout.addWidget(logo)

        title = QLabel("QUANTITATIVE TRADING TERMINAL")
        title.setStyleSheet(f"""
            color: {C['text_bright']};
            font-family: {FONT};
            font-size: 14px;
            font-weight: 700;
            letter-spacing: 2.5px;
            background: transparent; border: none;
        """)
        layout.addWidget(title)

        sep = QLabel("│")
        sep.setStyleSheet(f"color: {C['border']}; font-size: 18px; background:transparent; border:none;")
        layout.addWidget(sep)

        subtitle = QLabel("M15 ALGORITHMIC ANALYTICS")
        subtitle.setStyleSheet(f"""
            color: {C['text_muted']};
            font-family: {FONT};
            font-size: 11px;
            font-weight: 500;
            letter-spacing: 1.5px;
            background: transparent; border: none;
        """)
        layout.addWidget(subtitle)

        layout.addStretch()

        # Strategy badges
        for name, color, enabled in [
            ("PAIRS TRADING", C["bull"], True),
            ("TREND FOLLOWING", C["purple"], True),
        ]:
            badge = QLabel(f"  {'●' if enabled else '○'}  {name}  ")
            badge.setStyleSheet(f"""
                color: {color};
                background: {C['bg_elevated']};
                font-family: {FONT};
                font-size: 9px;
                font-weight: 700;
                letter-spacing: 0.8px;
                padding: 4px 10px;
                border-radius: 4px;
                border: 1px solid {C['border']};
            """)
            layout.addWidget(badge)

        # Connection dot
        self._conn_dot = QLabel("●  LIVE")
        self._conn_dot.setStyleSheet(f"""
            color: {C['bull']};
            font-family: {FONT};
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 0.8px;
            background: transparent; border: none;
        """)
        layout.addWidget(self._conn_dot)

        # Clock
        self._clock = QLabel("--:--:--")
        self._clock.setStyleSheet(f"""
            color: {C['text_secondary']};
            font-family: {MONO};
            font-size: 12px;
            font-weight: 600;
            background: transparent; border: none;
        """)
        layout.addWidget(self._clock)

        self._clock_timer = QTimer()
        self._clock_timer.timeout.connect(lambda: self._clock.setText(time.strftime("%H:%M:%S")))
        self._clock_timer.start(1000)
        self._clock.setText(time.strftime("%H:%M:%S"))

        return h

    # ═══════════════════════════════════════════════════════
    # SIDEBAR
    # ═══════════════════════════════════════════════════════
    def _build_sidebar(self) -> QFrame:
        sb = QFrame()
        sb.setObjectName("Sidebar")
        sb.setFixedWidth(54)
        sb.setStyleSheet(f"""
            QFrame#Sidebar {{
                background-color: {C['bg_base']};
                border-right: 1px solid {C['border']};
            }}
        """)

        layout = QVBoxLayout(sb)
        layout.setContentsMargins(0, 14, 0, 14)
        layout.setSpacing(4)

        icons = [
            ("⬡", "Dashboard", True),
            ("⚡", "Strategies", False),
            ("◧", "Backtest", False),
            ("⊞", "Analytics", False),
            ("⚙", "Settings", False),
        ]

        for icon, tip, active in icons:
            lbl = QLabel(icon)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setFixedSize(46, 42)
            lbl.setToolTip(tip)

            if active:
                lbl.setStyleSheet(f"""
                    QLabel {{
                        color: {C['accent']};
                        font-size: 18px;
                        background: {C['bg_elevated']};
                        border-left: 3px solid {C['accent']};
                        border-radius: 0px;
                        padding-left: 1px;
                    }}
                """)
            else:
                lbl.setStyleSheet(f"""
                    QLabel {{
                        color: {C['text_muted']};
                        font-size: 17px;
                        background: transparent;
                        border: none;
                    }}
                """)

            layout.addWidget(lbl, 0, Qt.AlignmentFlag.AlignHCenter)

        layout.addStretch()

        # Bottom health
        health = QLabel("◈")
        health.setAlignment(Qt.AlignmentFlag.AlignCenter)
        health.setFixedSize(46, 42)
        health.setToolTip("System: Nominal")
        health.setStyleSheet(f"color: {C['bull']}; font-size: 15px; background:transparent; border:none;")
        layout.addWidget(health, 0, Qt.AlignmentFlag.AlignHCenter)

        return sb

    # ═══════════════════════════════════════════════════════
    # METRICS STRIP
    # ═══════════════════════════════════════════════════════
    def _build_metrics_strip(self) -> QWidget:
        strip = QWidget()
        strip.setFixedHeight(66)
        sl = QHBoxLayout(strip)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(8)

        df = self.df
        last = df.iloc[-1]
        prev = df.iloc[-2]
        change = last["close"] - prev["close"]
        pct = (change / prev["close"]) * 100

        metrics = [
            ("LAST PRICE",  f"{last['close']:.5f}",         C["accent"]),
            ("CHANGE",      f"{change:+.5f} ({pct:+.2f}%)", C["bull"] if change >= 0 else C["bear"]),
            ("SESSION HIGH", f"{df['high'].max():.5f}",     C["bull"]),
            ("SESSION LOW",  f"{df['low'].min():.5f}",      C["bear"]),
            ("Z-SCORE",      f"{last['z_score']:+.4f}",     C["purple"]),
            ("CANDLES",      f"{len(df)}",                   C["text_primary"]),
        ]

        for label, value, color in metrics:
            card = QFrame()
            card.setStyleSheet(f"""
                QFrame {{
                    background: {C['bg_card']};
                    border: 1px solid {C['border']};
                    border-radius: 6px;
                }}
            """)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(14, 6, 14, 6)
            cl.setSpacing(1)

            lbl = QLabel(label)
            lbl.setStyleSheet(f"""
                color: {C['text_muted']};
                font-family: {FONT};
                font-size: 9px;
                font-weight: 700;
                letter-spacing: 1px;
                background: transparent; border: none;
            """)
            cl.addWidget(lbl)

            val = QLabel(value)
            val.setStyleSheet(f"""
                color: {color};
                font-family: {MONO};
                font-size: 15px;
                font-weight: 700;
                background: transparent; border: none;
            """)
            cl.addWidget(val)

            sl.addWidget(card)

        return strip

    # ═══════════════════════════════════════════════════════
    # PRICE CHART (CANDLESTICK)
    # ═══════════════════════════════════════════════════════
    def _build_price_chart(self) -> QWidget:
        wrapper = QWidget()
        wl = QVBoxLayout(wrapper)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.setSpacing(0)

        self.price_card = CardFrame("PRICE ACTION — M15 OHLC", "EURUSD")
        wl.addWidget(self.price_card)

        container = QWidget()
        cl = QVBoxLayout(container)
        cl.setContentsMargins(4, 4, 4, 4)
        cl.setSpacing(0)

        self.price_plot = pg.PlotWidget()
        self.price_plot.setStyleSheet(f"border: none; background: {C['bg_card']};")
        self.price_plot.showGrid(x=True, y=True, alpha=0.06)
        self.price_plot.setMouseEnabled(x=True, y=True)

        # Axis styling
        for ax in ['left', 'bottom']:
            a = self.price_plot.getAxis(ax)
            a.setStyle(tickLength=-8)
            a.setPen(pg.mkPen(C["border"], width=1))
            a.setTextPen(pg.mkPen(C["text_muted"]))

        # Crosshair
        self._ch_v = pg.InfiniteLine(angle=90, movable=False,
                                      pen=pg.mkPen(C["text_muted"], width=0.6, style=Qt.PenStyle.DotLine))
        self._ch_h = pg.InfiniteLine(angle=0, movable=False,
                                      pen=pg.mkPen(C["text_muted"], width=0.6, style=Qt.PenStyle.DotLine))
        self.price_plot.addItem(self._ch_v, ignoreBounds=True)
        self.price_plot.addItem(self._ch_h, ignoreBounds=True)

        proxy = pg.SignalProxy(self.price_plot.scene().sigMouseMoved, rateLimit=60, slot=self._on_mouse)
        self._proxy = proxy

        self.candle_item = CandlestickItem()
        self.price_plot.addItem(self.candle_item)

        # Trade markers (simulated entries at z-score extremes)
        self.trade_scatter = pg.ScatterPlotItem(size=16, pen=pg.mkPen('#ffffff', width=1.5))
        self.price_plot.addItem(self.trade_scatter)

        cl.addWidget(self.price_plot)
        self.price_card.add(container)

        return wrapper

    def _on_mouse(self, evt):
        pos = evt[0]
        if self.price_plot.sceneBoundingRect().contains(pos):
            mp = self.price_plot.getPlotItem().vb.mapSceneToView(pos)
            self._ch_v.setPos(mp.x())
            self._ch_h.setPos(mp.y())

    # ═══════════════════════════════════════════════════════
    # OSCILLATOR CHART (Z-SCORE)
    # ═══════════════════════════════════════════════════════
    def _build_oscillator_chart(self) -> QWidget:
        wrapper = QWidget()
        wl = QVBoxLayout(wrapper)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.setSpacing(0)

        self.osc_card = CardFrame("STATISTICAL ANOMALY — Z-SCORE VARIANCE", "PAIRS")
        wl.addWidget(self.osc_card)

        container = QWidget()
        cl = QVBoxLayout(container)
        cl.setContentsMargins(4, 4, 4, 4)
        cl.setSpacing(0)

        self.osc_plot = pg.PlotWidget()
        self.osc_plot.setStyleSheet(f"border: none; background: {C['bg_card']};")
        self.osc_plot.showGrid(x=True, y=True, alpha=0.06)

        for ax in ['left', 'bottom']:
            a = self.osc_plot.getAxis(ax)
            a.setStyle(tickLength=-8)
            a.setPen(pg.mkPen(C["border"], width=1))
            a.setTextPen(pg.mkPen(C["text_muted"]))

        # Sync X-axis with price chart
        self.osc_plot.setXLink(self.price_plot)

        # Zero line
        zero = pg.InfiniteLine(angle=0, pos=0,
                               pen=pg.mkPen(C["text_muted"], width=1, style=Qt.PenStyle.DashLine))
        self.osc_plot.addItem(zero)

        # Danger zone fills
        upper_region = pg.LinearRegionItem(
            values=[2.0, 4.5], orientation='horizontal', movable=False,
            brush=pg.mkBrush(248, 81, 73, 20)
        )
        upper_region.setZValue(-10)
        for ln in upper_region.lines:
            ln.setPen(pg.mkPen(None))
        self.osc_plot.addItem(upper_region)

        lower_region = pg.LinearRegionItem(
            values=[-4.5, -2.0], orientation='horizontal', movable=False,
            brush=pg.mkBrush(248, 81, 73, 20)
        )
        lower_region.setZValue(-10)
        for ln in lower_region.lines:
            ln.setPen(pg.mkPen(None))
        self.osc_plot.addItem(lower_region)

        # Threshold lines
        self._upper_thresh = pg.InfiniteLine(
            angle=0, pos=2.0,
            pen=pg.mkPen(C["bear"], width=1.2, style=Qt.PenStyle.DashLine),
            label='+2.0σ', labelOpts={'color': C['bear'], 'position': 0.95}
        )
        self._lower_thresh = pg.InfiniteLine(
            angle=0, pos=-2.0,
            pen=pg.mkPen(C["bear"], width=1.2, style=Qt.PenStyle.DashLine),
            label='-2.0σ', labelOpts={'color': C['bear'], 'position': 0.95}
        )
        self.osc_plot.addItem(self._upper_thresh)
        self.osc_plot.addItem(self._lower_thresh)

        # Z-score curve
        self.z_curve = self.osc_plot.plot(
            pen=pg.mkPen(C["purple"], width=2.0),
            fillLevel=0.0,
            fillBrush=pg.mkBrush(188, 140, 255, 25)
        )

        cl.addWidget(self.osc_plot)
        self.osc_card.add(container)

        return wrapper

    # ═══════════════════════════════════════════════════════
    # TELEMETRY CONSOLE
    # ═══════════════════════════════════════════════════════
    def _build_console_panel(self) -> QWidget:
        wrapper = QWidget()
        wl = QVBoxLayout(wrapper)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.setSpacing(0)

        card = CardFrame("SYSTEM TELEMETRY", "LOG")
        wl.addWidget(card)

        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setStyleSheet(f"""
            QTextEdit {{
                background-color: {C['bg_base']};
                color: {C['text_secondary']};
                font-family: {MONO};
                font-size: 11px;
                border: none;
                padding: 10px;
                selection-background-color: {C['bg_elevated']};
            }}
            QScrollBar:vertical {{
                background: {C['bg_base']};
                width: 6px;
                border: none;
            }}
            QScrollBar::handle:vertical {{
                background: {C['border']};
                border-radius: 3px;
                min-height: 30px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {C['text_muted']};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
        """)

        card.add(self.console)
        return wrapper

    def _log(self, tag: str, msg: str, color: str = None):
        """Append a styled log entry to the console."""
        color = color or C["text_secondary"]
        ts = time.strftime("%H:%M:%S")
        self._log_lines += 1
        html = (
            f'<span style="color:{C["text_muted"]}">{ts}</span> '
            f'<span style="color:{C["accent"]};font-weight:700">[{tag}]</span> '
            f'<span style="color:{color}">{msg}</span>'
        )
        self.console.append(html)
        # Auto-scroll
        sb = self.console.verticalScrollBar()
        sb.setValue(sb.maximum())

    # ═══════════════════════════════════════════════════════
    # CONTROL PANEL
    # ═══════════════════════════════════════════════════════
    def _build_control_panel(self) -> QWidget:
        wrapper = QWidget()
        wl = QVBoxLayout(wrapper)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.setSpacing(0)

        card = CardFrame("ENGINE CONTROLS")
        wl.addWidget(card)

        panel = QWidget()
        panel.setStyleSheet(f"background: transparent;")
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(14, 12, 14, 12)
        pl.setSpacing(10)

        btn_style_base = f"""
            QPushButton {{
                font-family: {FONT};
                font-size: 12px;
                font-weight: 700;
                letter-spacing: 0.8px;
                padding: 10px 20px;
                border-radius: 6px;
                border: 1px solid {C['border']};
            }}
        """

        # Start button
        self.start_btn = QPushButton("▶  START ENGINE")
        self.start_btn.setStyleSheet(btn_style_base + f"""
            QPushButton {{
                background-color: {C['bull_dim']};
                color: {C['text_bright']};
                border-color: {C['bull']};
            }}
            QPushButton:hover {{
                background-color: {C['bull']};
            }}
            QPushButton:pressed {{
                background-color: {C['bull_dim']};
            }}
        """)
        self.start_btn.clicked.connect(self._on_start)
        pl.addWidget(self.start_btn)

        # Stop button
        self.stop_btn = QPushButton("■  STOP ENGINE")
        self.stop_btn.setEnabled(False)
        self.stop_btn.setStyleSheet(btn_style_base + f"""
            QPushButton {{
                background-color: {C['bear_dim']};
                color: {C['text_bright']};
                border-color: {C['bear']};
            }}
            QPushButton:hover {{
                background-color: {C['bear']};
            }}
            QPushButton:disabled {{
                background-color: {C['bg_elevated']};
                color: {C['text_muted']};
                border-color: {C['border']};
            }}
        """)
        self.stop_btn.clicked.connect(self._on_stop)
        pl.addWidget(self.stop_btn)

        # Threshold control
        thresh_frame = QFrame()
        thresh_frame.setStyleSheet(f"""
            QFrame {{
                background: {C['bg_elevated']};
                border: 1px solid {C['border']};
                border-radius: 6px;
            }}
        """)
        tfl = QVBoxLayout(thresh_frame)
        tfl.setContentsMargins(14, 10, 14, 10)
        tfl.setSpacing(6)

        thresh_label = QLabel("Z-SCORE THRESHOLD (σ)")
        thresh_label.setStyleSheet(f"""
            color: {C['text_muted']};
            font-family: {FONT};
            font-size: 9px;
            font-weight: 700;
            letter-spacing: 1px;
            background: transparent; border: none;
        """)
        tfl.addWidget(thresh_label)

        spin_row = QHBoxLayout()
        self.z_spin = QSpinBox()
        self.z_spin.setRange(1, 5)
        self.z_spin.setValue(2)
        self.z_spin.setSuffix(" σ")
        self.z_spin.setStyleSheet(f"""
            QSpinBox {{
                background: {C['bg_base']};
                color: {C['purple']};
                font-family: {MONO};
                font-size: 14px;
                font-weight: 700;
                border: 1px solid {C['border']};
                border-radius: 4px;
                padding: 6px 10px;
            }}
            QSpinBox::up-button, QSpinBox::down-button {{
                background: {C['bg_elevated']};
                border: 1px solid {C['border']};
                width: 20px;
            }}
            QSpinBox::up-arrow {{
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-bottom: 5px solid {C['text_secondary']};
                width: 0; height: 0;
            }}
            QSpinBox::down-arrow {{
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 5px solid {C['text_secondary']};
                width: 0; height: 0;
            }}
        """)
        self.z_spin.valueChanged.connect(self._on_threshold_changed)
        spin_row.addWidget(self.z_spin)
        spin_row.addStretch()

        apply_btn = QPushButton("APPLY")
        apply_btn.setStyleSheet(btn_style_base + f"""
            QPushButton {{
                background: {C['purple_dim']};
                color: {C['text_bright']};
                border-color: {C['purple']};
                padding: 8px 16px;
            }}
            QPushButton:hover {{
                background: {C['purple']};
                color: {C['bg_base']};
            }}
        """)
        apply_btn.clicked.connect(self._on_threshold_changed)
        spin_row.addWidget(apply_btn)

        tfl.addLayout(spin_row)
        pl.addWidget(thresh_frame)

        pl.addStretch()

        # System info
        info = QLabel("ENGINE: Python 3.x + NumPy\nBUS: ZeroMQ PUB/SUB\nUI: PyQt6 + PyQtGraph")
        info.setStyleSheet(f"""
            color: {C['text_muted']};
            font-family: {MONO};
            font-size: 10px;
            line-height: 1.6;
            background: transparent; border: none;
        """)
        pl.addWidget(info)

        card.add(panel)
        return wrapper

    # ═══════════════════════════════════════════════════════
    # STATUS BAR
    # ═══════════════════════════════════════════════════════
    def _build_status_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("StatusBar")
        bar.setFixedHeight(28)
        bar.setStyleSheet(f"""
            QFrame#StatusBar {{
                background: {C['bg_base']};
                border-top: 1px solid {C['border']};
            }}
        """)

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(18, 0, 18, 0)
        layout.setSpacing(24)

        ss = f"color:{C['text_muted']}; font-family:{FONT}; font-size:10px; font-weight:500; background:transparent; border:none;"

        for text in [
            "ZMQ ● tcp://127.0.0.1:5555",
            "CADENCE: 1.0s",
            "TICKS: 100",
            f"THRESHOLD: ±{self._z_threshold:.1f}σ"
        ]:
            lbl = QLabel(text)
            lbl.setStyleSheet(ss)
            layout.addWidget(lbl)
            if text.startswith("THRESHOLD"):
                self._thresh_status = lbl

        layout.addStretch()

        arch = QLabel("DECOUPLED MULTI-PROCESS ARCHITECTURE")
        arch.setStyleSheet(f"""
            color: {C['accent']};
            font-family: {FONT};
            font-size: 9px;
            font-weight: 700;
            letter-spacing: 1.2px;
            background: transparent; border: none;
        """)
        layout.addWidget(arch)

        return bar

    # ═══════════════════════════════════════════════════════
    # DATA RENDERING
    # ═══════════════════════════════════════════════════════
    def _render_all_data(self):
        df = self.df

        # Candlesticks
        candle_data = []
        for i, row in df.iterrows():
            candle_data.append((i, row["open"], row["high"], row["low"], row["close"]))
        self.candle_item.set_data(candle_data)

        # Trade markers at Z-score extremes
        scatter_pts = []
        for i, row in df.iterrows():
            if row["z_score"] > 2.0:
                scatter_pts.append({
                    "pos": (i, row["high"] + 0.0002),
                    "brush": pg.mkBrush(C["bear"]),
                    "symbol": 't',
                    "size": 14
                })
            elif row["z_score"] < -2.0:
                scatter_pts.append({
                    "pos": (i, row["low"] - 0.0002),
                    "brush": pg.mkBrush(C["bull"]),
                    "symbol": 't1',
                    "size": 14
                })
        if scatter_pts:
            self.trade_scatter.setData(scatter_pts)

        # Z-score curve
        x = list(range(len(df)))
        y = df["z_score"].tolist()
        self.z_curve.setData(x, y)

        # Update card value
        last = df.iloc[-1]
        color = C["bull"] if last["close"] >= last["open"] else C["bear"]
        self.price_card.set_value(f"{last['close']:.5f}", color)
        self.osc_card.set_value(f"{last['z_score']:+.4f}", C["purple"])

    # ═══════════════════════════════════════════════════════
    # BUTTON HANDLERS
    # ═══════════════════════════════════════════════════════
    def _on_start(self):
        self._engine_running = True
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self._log("ENGINE", "▶ Core Engine started. Polling at 1.0s cadence.", C["bull"])
        self._log("ZMQ", "PUB socket broadcasting on tcp://127.0.0.1:5555", C["text_secondary"])
        self._conn_dot.setText("●  LIVE")
        self._conn_dot.setStyleSheet(f"color:{C['bull']}; font-family:{FONT}; font-size:10px; font-weight:700; letter-spacing:0.8px; background:transparent; border:none;")

    def _on_stop(self):
        self._engine_running = False
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self._log("ENGINE", "■ Core Engine stopped. All positions preserved.", C["bear"])
        self._conn_dot.setText("●  OFFLINE")
        self._conn_dot.setStyleSheet(f"color:{C['bear']}; font-family:{FONT}; font-size:10px; font-weight:700; letter-spacing:0.8px; background:transparent; border:none;")

    def _on_threshold_changed(self):
        val = float(self.z_spin.value())
        self._z_threshold = val
        self._upper_thresh.setPos(val)
        self._lower_thresh.setPos(-val)
        self._log("RISK", f"Z-Score threshold updated to ±{val:.1f}σ", C["amber"])
        if hasattr(self, '_thresh_status'):
            self._thresh_status.setText(f"THRESHOLD: ±{val:.1f}σ")

    def _simulate_log_entry(self):
        """Feed simulated telemetry entries for immersion."""
        if not self._engine_running:
            return

        rng = np.random.default_rng(int(time.time() * 1000) % 2**31)
        templates = [
            ("TICK", f"EURUSD mid={1.08500 + rng.normal(0, 0.001):.5f}  spread=0.{rng.integers(1,3)}  latency={rng.integers(2, 18)}ms", C["text_secondary"]),
            ("ZMQ", f"PUB → CHART_UPDATE  payload={rng.integers(80, 200)}B  seq={self._log_lines}", C["text_muted"]),
            ("EVAL", f"pairs_trading z={rng.normal(0, 1.5):+.4f}  signal={'NONE' if abs(rng.normal(0,1)) < 2 else 'ACTIVE'}", C["purple"]),
            ("EVAL", f"trend_following EMA20={1.085 + rng.normal(0, 0.0005):.5f}  EMA50={1.085 + rng.normal(0, 0.0003):.5f}", C["cyan"]),
        ]
        tag, msg, color = templates[rng.integers(0, len(templates))]
        self._log(tag, msg, color)

    # ═══════════════════════════════════════════════════════
    # GLOBAL QSS
    # ═══════════════════════════════════════════════════════
    def _global_qss(self) -> str:
        return f"""
            QWidget#Central {{
                background: {C['bg_base']};
            }}
            QSplitter::handle {{
                background: {C['border']};
                border-radius: 1px;
            }}
            QSplitter::handle:hover {{
                background: {C['accent']};
            }}
            QSplitter::handle:vertical {{
                height: 3px;
                margin: 4px 50px;
            }}
            QSplitter::handle:horizontal {{
                width: 3px;
                margin: 50px 4px;
            }}
            QToolTip {{
                background: {C['bg_elevated']};
                color: {C['text_bright']};
                font-family: {FONT};
                font-size: 11px;
                border: 1px solid {C['border']};
                border-radius: 4px;
                padding: 4px 8px;
            }}
        """


# ══════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    app = QApplication(sys.argv)

    # Force dark window frame on Windows
    app.setStyle("Fusion")

    dashboard = TradingDashboard()
    dashboard.show()

    sys.exit(app.exec())
