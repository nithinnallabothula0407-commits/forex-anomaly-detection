import yaml
import logging
import time
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QFrame, QLabel, QApplication
)
from PyQt6.QtCore import Qt, QTimer

from ui.widgets import (
    ChartWidget, OscillatorWidget, StatsWidget, MetricsBar,
    COLORS, FONT_FAMILY
)
from ui.bus_client import BusClient


class TradingDashboard(QMainWindow):
    """Component C: Professional Institutional Trading Terminal."""

    def __init__(self, config_path: str = "config.yaml"):
        super().__init__()

        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)

        ui_cfg = self.config.get("ui", {})
        self.setWindowTitle(ui_cfg.get("window_title", "Quantitative Trading Terminal"))
        self.resize(ui_cfg.get("window_width", 1400), ui_cfg.get("window_height", 900))

        # ── Global Stylesheet ────────────────────────────────
        self.setStyleSheet(self._build_global_stylesheet())

        # ── Central Widget ───────────────────────────────────
        central = QWidget()
        central.setObjectName("CentralWidget")
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ── 1. HEADER BAR ───────────────────────────────────
        root_layout.addWidget(self._build_header_bar())

        # ── 2. BODY (Sidebar + Content) ─────────────────────
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        body.addWidget(self._build_sidebar())

        # ── Main Content Area ────────────────────────────────
        content_wrapper = QWidget()
        content_layout = QVBoxLayout(content_wrapper)
        content_layout.setContentsMargins(10, 10, 10, 6)
        content_layout.setSpacing(8)

        # Metrics bar
        self.metrics_bar = MetricsBar()
        content_layout.addWidget(self.metrics_bar)

        # Main splitters
        chart_buf = ui_cfg.get("chart_buffer_size", 15)
        osc_buf = ui_cfg.get("oscillator_buffer_size", 500)

        self.chart_screen = ChartWidget(buffer_size=chart_buf)
        self.oscillator_screen = OscillatorWidget(buffer_size=osc_buf)
        self.stats_screen = StatsWidget()

        v_splitter = QSplitter(Qt.Orientation.Vertical)
        h_splitter = QSplitter(Qt.Orientation.Horizontal)

        h_splitter.addWidget(self.chart_screen)
        h_splitter.addWidget(self.stats_screen)
        h_splitter.setSizes([900, 500])
        h_splitter.setHandleWidth(3)

        v_splitter.addWidget(h_splitter)
        v_splitter.addWidget(self.oscillator_screen)
        v_splitter.setSizes([600, 250])
        v_splitter.setHandleWidth(3)

        content_layout.addWidget(v_splitter)

        body.addWidget(content_wrapper)
        root_layout.addLayout(body)

        # ── 3. STATUS BAR ───────────────────────────────────
        root_layout.addWidget(self._build_status_bar())

        # ── 4. ZMQ Bus Client ────────────────────────────────
        port = self.config.get("system", {}).get("zmq_sub_port", 5555)
        self.bus_client = BusClient(port=port)

        # Core signal wiring (unchanged interface)
        self.bus_client.on_chart_update.connect(self.chart_screen.update_price)
        self.bus_client.on_trade_update.connect(self.chart_screen.add_trade)
        self.bus_client.on_oscillator_update.connect(self.oscillator_screen.update_oscillator)
        self.bus_client.on_trade_update.connect(self.stats_screen.add_trade)

        # New telemetry wiring
        self.bus_client.on_connection_state.connect(self._on_connection_state)
        self.bus_client.on_tick_count.connect(self._on_tick_count)
        self.bus_client.on_latency.connect(self._on_latency)

        # Metrics wiring
        self.bus_client.on_chart_update.connect(self._update_price_metric)
        self.bus_client.on_oscillator_update.connect(self._update_osc_metric)
        self.bus_client.on_trade_update.connect(self._update_trade_metrics)

        self.bus_client.start()

        # ── 5. Clock Timer ──────────────────────────────────
        self._trade_buy_count = 0
        self._trade_sell_count = 0
        self._clock_timer = QTimer()
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._update_clock()

    # ═══════════════════════════════════════════════════════
    # HEADER BAR
    # ═══════════════════════════════════════════════════════
    def _build_header_bar(self) -> QFrame:
        header = QFrame()
        header.setObjectName("HeaderBar")
        header.setFixedHeight(48)
        header.setStyleSheet(f"""
            QFrame#HeaderBar {{
                background-color: {COLORS['bg_primary']};
                border-bottom: 1px solid {COLORS['border_subtle']};
            }}
        """)

        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(12)

        # Logo + Title
        logo_label = QLabel("◆")
        logo_label.setStyleSheet(f"""
            color: {COLORS['accent_blue']};
            font-size: 18px;
            font-weight: 900;
            background: transparent;
            border: none;
        """)
        layout.addWidget(logo_label)

        title = QLabel("QUANTITATIVE TRADING TERMINAL")
        title.setStyleSheet(f"""
            color: {COLORS['text_primary']};
            font-family: {FONT_FAMILY};
            font-size: 13px;
            font-weight: 700;
            letter-spacing: 2px;
            background: transparent;
            border: none;
        """)
        layout.addWidget(title)

        # Separator
        layout.addStretch()

        # Strategy badges
        strat_cfg = self.config.get("strategies", {})
        for strat_name, strat_data in strat_cfg.items():
            enabled = strat_data.get("enabled", False)
            badge = QLabel(f"  {'●' if enabled else '○'}  {strat_name.replace('_', ' ').upper()}  ")
            status_color = COLORS["bull_green"] if enabled else COLORS["text_muted"]
            badge.setStyleSheet(f"""
                color: {status_color};
                background-color: {COLORS['bg_elevated']};
                font-family: {FONT_FAMILY};
                font-size: 10px;
                font-weight: 600;
                letter-spacing: 0.8px;
                padding: 3px 10px;
                border-radius: 4px;
                border: 1px solid {COLORS['border_subtle']};
            """)
            layout.addWidget(badge)

        # Connection indicator
        self._conn_dot = QLabel("●")
        self._conn_dot.setStyleSheet(f"""
            color: {COLORS['warning_amber']};
            font-size: 12px;
            background: transparent;
            border: none;
        """)
        layout.addWidget(self._conn_dot)

        self._conn_label = QLabel("CONNECTING")
        self._conn_label.setStyleSheet(f"""
            color: {COLORS['warning_amber']};
            font-family: {FONT_FAMILY};
            font-size: 10px;
            font-weight: 600;
            letter-spacing: 0.8px;
            background: transparent;
            border: none;
        """)
        layout.addWidget(self._conn_label)

        # Clock
        self._clock_label = QLabel("--:--:--")
        self._clock_label.setStyleSheet(f"""
            color: {COLORS['text_secondary']};
            font-family: 'Consolas', 'SF Mono', monospace;
            font-size: 12px;
            font-weight: 600;
            background: transparent;
            border: none;
        """)
        layout.addWidget(self._clock_label)

        return header

    # ═══════════════════════════════════════════════════════
    # SIDEBAR NAVIGATION
    # ═══════════════════════════════════════════════════════
    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(52)
        sidebar.setStyleSheet(f"""
            QFrame#Sidebar {{
                background-color: {COLORS['bg_primary']};
                border-right: 1px solid {COLORS['border_subtle']};
            }}
        """)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 12, 0, 12)
        layout.setSpacing(4)

        nav_items = [
            ("⬡", "Dashboard", True),
            ("⚡", "Strategies", False),
            ("▦", "Backtest", False),
            ("⚙", "Settings", False),
        ]

        for icon, tooltip, active in nav_items:
            btn = QLabel(icon)
            btn.setAlignment(Qt.AlignmentFlag.AlignCenter)
            btn.setFixedSize(44, 40)
            btn.setToolTip(tooltip)

            if active:
                btn.setStyleSheet(f"""
                    QLabel {{
                        color: {COLORS['accent_blue']};
                        font-size: 18px;
                        background-color: {COLORS['bg_elevated']};
                        border-left: 3px solid {COLORS['accent_blue']};
                        border-radius: 0px;
                        margin-left: 0px;
                        padding-left: 2px;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QLabel {{
                        color: {COLORS['text_muted']};
                        font-size: 18px;
                        background: transparent;
                        border: none;
                    }}
                    QLabel:hover {{
                        color: {COLORS['text_secondary']};
                        background-color: {COLORS['bg_elevated']};
                    }}
                """)

            layout.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)

        layout.addStretch()

        # Bottom indicator — system health dot
        health = QLabel("◈")
        health.setAlignment(Qt.AlignmentFlag.AlignCenter)
        health.setFixedSize(44, 40)
        health.setStyleSheet(f"""
            color: {COLORS['bull_green']};
            font-size: 14px;
            background: transparent;
            border: none;
        """)
        health.setToolTip("System Health: OK")
        layout.addWidget(health, 0, Qt.AlignmentFlag.AlignHCenter)

        return sidebar

    # ═══════════════════════════════════════════════════════
    # STATUS BAR
    # ═══════════════════════════════════════════════════════
    def _build_status_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("StatusBar")
        bar.setFixedHeight(28)
        bar.setStyleSheet(f"""
            QFrame#StatusBar {{
                background-color: {COLORS['bg_primary']};
                border-top: 1px solid {COLORS['border_subtle']};
            }}
        """)

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(20)

        status_style = f"""
            color: {COLORS['text_muted']};
            font-family: {FONT_FAMILY};
            font-size: 10px;
            font-weight: 500;
            background: transparent;
            border: none;
        """

        # ZMQ Status
        zmq_label = QLabel(f"ZMQ ● tcp://127.0.0.1:{self.config.get('system', {}).get('zmq_sub_port', 5555)}")
        zmq_label.setStyleSheet(status_style)
        layout.addWidget(zmq_label)

        # Tick counter
        self._tick_label = QLabel("TICKS: 0")
        self._tick_label.setStyleSheet(status_style)
        layout.addWidget(self._tick_label)

        # Latency
        self._latency_label = QLabel("LATENCY: —")
        self._latency_label.setStyleSheet(status_style)
        layout.addWidget(self._latency_label)

        layout.addStretch()

        # Engine info
        poll = self.config.get("system", {}).get("polling_interval_sec", 1.0)
        engine_label = QLabel(f"ENGINE CADENCE: {poll}s")
        engine_label.setStyleSheet(status_style)
        layout.addWidget(engine_label)

        # Architecture badge
        arch_label = QLabel("DECOUPLED MULTI-PROCESS ARCH")
        arch_label.setStyleSheet(f"""
            color: {COLORS['accent_blue']};
            font-family: {FONT_FAMILY};
            font-size: 9px;
            font-weight: 700;
            letter-spacing: 1px;
            background: transparent;
            border: none;
        """)
        layout.addWidget(arch_label)

        return bar

    # ═══════════════════════════════════════════════════════
    # GLOBAL STYLESHEET
    # ═══════════════════════════════════════════════════════
    def _build_global_stylesheet(self) -> str:
        return f"""
            QWidget#CentralWidget {{
                background-color: {COLORS['bg_primary']};
            }}

            QSplitter::handle {{
                background-color: {COLORS['border_subtle']};
                border-radius: 1px;
            }}
            QSplitter::handle:hover {{
                background-color: {COLORS['accent_blue']};
            }}
            QSplitter::handle:vertical {{
                height: 3px;
                margin: 4px 40px;
            }}
            QSplitter::handle:horizontal {{
                width: 3px;
                margin: 40px 4px;
            }}

            QToolTip {{
                background-color: {COLORS['bg_elevated']};
                color: {COLORS['text_primary']};
                font-family: {FONT_FAMILY};
                font-size: 11px;
                border: 1px solid {COLORS['border_subtle']};
                border-radius: 4px;
                padding: 4px 8px;
            }}

            QScrollBar:vertical {{
                background-color: {COLORS['bg_surface']};
                width: 8px;
                margin: 0;
                border: none;
            }}
            QScrollBar::handle:vertical {{
                background-color: {COLORS['border_subtle']};
                border-radius: 4px;
                min-height: 30px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: {COLORS['text_muted']};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0;
            }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                background: none;
            }}
        """

    # ═══════════════════════════════════════════════════════
    # SIGNAL HANDLERS
    # ═══════════════════════════════════════════════════════
    def _on_connection_state(self, connected: bool):
        if connected:
            self._conn_dot.setStyleSheet(f"color: {COLORS['bull_green']}; font-size: 12px; background: transparent; border: none;")
            self._conn_label.setText("CONNECTED")
            self._conn_label.setStyleSheet(f"""
                color: {COLORS['bull_green']};
                font-family: {FONT_FAMILY};
                font-size: 10px; font-weight: 600;
                letter-spacing: 0.8px;
                background: transparent; border: none;
            """)
        else:
            self._conn_dot.setStyleSheet(f"color: {COLORS['bear_red']}; font-size: 12px; background: transparent; border: none;")
            self._conn_label.setText("STALE")
            self._conn_label.setStyleSheet(f"""
                color: {COLORS['bear_red']};
                font-family: {FONT_FAMILY};
                font-size: 10px; font-weight: 600;
                letter-spacing: 0.8px;
                background: transparent; border: none;
            """)

    def _on_tick_count(self, count: int):
        self._tick_label.setText(f"TICKS: {count:,}")

    def _on_latency(self, ms: float):
        color = COLORS['text_muted']
        if ms > 2000:
            color = COLORS['bear_red']
        elif ms > 500:
            color = COLORS['warning_amber']
        self._latency_label.setStyleSheet(f"""
            color: {color};
            font-family: {FONT_FAMILY};
            font-size: 10px; font-weight: 500;
            background: transparent; border: none;
        """)
        self._latency_label.setText(f"LATENCY: {ms:.0f}ms")

    def _update_clock(self):
        now = time.strftime("%H:%M:%S")
        self._clock_label.setText(now)

    def _update_price_metric(self, data: dict):
        price = data.get("close", data.get("price", 0.0))
        symbol = data.get("symbol", "")
        self.metrics_bar.update_metric("last_price", f"{float(price):.5f}")

    def _update_osc_metric(self, data: dict):
        val = data.get("value", 0.0)
        color = COLORS["purple_accent"]
        if abs(val) > 2.0:
            color = COLORS["bear_red"]
        self.metrics_bar.update_metric("osc_value", f"{val:+.4f}", color)

    def _update_trade_metrics(self, data: dict):
        action = data.get("action", "")
        if action == "BUY":
            self._trade_buy_count += 1
        elif action == "SELL":
            self._trade_sell_count += 1

        total = self._trade_buy_count + self._trade_sell_count
        self.metrics_bar.update_metric("total_trades", str(total))
        self.metrics_bar.update_metric("buy_count", str(self._trade_buy_count))
        self.metrics_bar.update_metric("sell_count", str(self._trade_sell_count))

    # ═══════════════════════════════════════════════════════
    # SHUTDOWN
    # ═══════════════════════════════════════════════════════
    def closeEvent(self, event):
        """Safely wind down the active SUB thread on window OS exit request."""
        logging.info("UI Shutdown initiated. Terminating hardware Client Bus.")
        self._clock_timer.stop()
        self.bus_client.stop()
        event.accept()
