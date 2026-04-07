import zmq
import json
import logging
import time
from typing import Dict, Any
from PyQt6.QtCore import QThread, pyqtSignal


class BusClient(QThread):
    """
    Component C (Process 2) Data Bus Client.
    Runs ZeroMQ SUB socket in a separate PyQt thread to prevent main UI freezing.
    Tracks message throughput and connection health for status bar indicators.
    """

    # Core data signals — same interface as before
    on_chart_update = pyqtSignal(dict)
    on_oscillator_update = pyqtSignal(dict)
    on_trade_update = pyqtSignal(dict)

    # New: system health signals for the professional UI chrome
    on_connection_state = pyqtSignal(bool)       # True = receiving data, False = stale
    on_tick_count = pyqtSignal(int)               # Cumulative message count
    on_latency = pyqtSignal(float)                # ms between messages

    def __init__(self, port: int):
        super().__init__()
        self.port = port
        self.running = False
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.SUB)

        # Connect to the hardware bus (must match Engine's broadcast interface)
        self.address = f"tcp://127.0.0.1:{self.port}"
        self.socket.connect(self.address)

        # Subscribe to all topics
        self.socket.setsockopt_string(zmq.SUBSCRIBE, "")

        # Telemetry state
        self._msg_count = 0
        self._last_msg_time = 0.0
        self._connected = False

        logging.info(f"UI BusClient SUB socket listening securely on {self.address}")

    def run(self) -> None:
        self.running = True
        poller = zmq.Poller()
        poller.register(self.socket, zmq.POLLIN)

        stale_threshold = 5.0  # seconds without message = "disconnected"

        while self.running:
            try:
                # 100ms non-blocking poll allows instantaneous UI scaling
                socks = dict(poller.poll(100))

                if self.socket in socks and socks[self.socket] == zmq.POLLIN:
                    topic = self.socket.recv_string()
                    json_msg = self.socket.recv_string()

                    now = time.time()
                    data = json.loads(json_msg)
                    payload = data.get("data", {})

                    # Telemetry
                    self._msg_count += 1
                    if self._last_msg_time > 0:
                        latency_ms = (now - self._last_msg_time) * 1000.0
                        self.on_latency.emit(latency_ms)
                    self._last_msg_time = now

                    self.on_tick_count.emit(self._msg_count)

                    if not self._connected:
                        self._connected = True
                        self.on_connection_state.emit(True)

                    # Decoupled emission to PyQt Widgets
                    if topic == "CHART_UPDATE":
                        self.on_chart_update.emit(payload)
                    elif topic == "OSCILLATOR_UPDATE":
                        self.on_oscillator_update.emit(payload)
                    elif topic == "TRADE_UPDATE":
                        self.on_trade_update.emit(payload)

                else:
                    # No message received in this poll cycle
                    if self._connected and self._last_msg_time > 0:
                        if (time.time() - self._last_msg_time) > stale_threshold:
                            self._connected = False
                            self.on_connection_state.emit(False)

            except Exception as e:
                logging.error(f"UI BusClient Thread Error: {e}")

    def stop(self) -> None:
        self.running = False
        self.wait()
        self.socket.close()
        self.context.term()
        logging.info("UI BusClient socket closed securely.")
