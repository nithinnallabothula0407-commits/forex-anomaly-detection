# Low-Latency MT5 Trading System Architecture

This document details the architectural design and data flow of the Python-based Low-Latency MT5 Trading System.

## High-Level Brief Flow

1. **Initialization**: The system bypasses the Python Global Interpreter Lock (GIL) by strictly dividing execution into two dedicated hardware execution domains (Operating System processes) via `autopilot.py`.
2. **The Quantitative Engine**: Process 1 runs the `Engine` loop, which polls MetaTrader 5 (MT5) on a precise interval (e.g., 1-second cadence). It downloads the latest tick/candle data, converts it immediately to hardware-optimized contiguous memory NumPy arrays, and routes it to analytical strategies like Mean Reversion (Pairs Trading).
3. **Evaluation and Failsafe Limits**: Strategies calculate their indicators vectorially (without Python `for`-loops or standard `pandas` library overhead). If a signal generates, the engine queries the MT5 Gateway for exact open position counts.
4. **Server-Side Execution**: Orders are pushed to the broker with strict execution flags (IOC - Immediate Or Cancel) and attached hard Stop Loss / Take Profit absolute prices. No risk logic is left to be handled on the client-side tick loops.
5. **Decoupled Inter-Process Communication (IPC)**: Information across processes is ferried via ultra-low latency ZeroMQ (ZMQ) publish-subscribe sockets rather than shared memory or standard Python queues.
6. **Decoupled Qt Visualization**: Process 2 houses the PyQT6 rendering logic. It subscribes to the ZMQ bus. As incoming data arrives (Chart ticks, Oscillator updates, Trade execution confirms), it emits thread-safe Qt signals that paint the screen components asynchronously.

---

## Architectural Diagram

```mermaid
flowchart TB
    subgraph Process1 ["Process 1: Headless Quantitative Daemon"]
        direction TB
        E[Engine : 1s Tick Loop]
        MD[Market Data Fetcher]
        STRAT[NumPy Vector Strategies]
        GW[MT5 Gateway]
        ZMQ_PUB[ZMQ PUB Socket : Port 5555]
        
        E -->|polls| MD
        MD -->|numpy arrays| STRAT
        STRAT -->|signals| E
        E <-->|broker executes & checks limits| GW
        E -->|publishes telemetry| ZMQ_PUB
    end

    subgraph Process2 ["Process 2: PyQt6 UI Rendering Domain"]
        direction TB
        ZMQ_SUB[ZMQ SUB Socket]
        BC[BusClient : QThread]
        DASH[TradingDashboard : QMainWindow]
        CW[ChartWidget]
        OW[OscillatorWidget]
        SW[StatsWidget]
        
        ZMQ_SUB --> BC
        BC -->|pyqtSignal Thread-safe emit| DASH
        DASH -->|update_price/add_trade| CW
        DASH -->|update_oscillator| OW
        DASH -->|add_trade| SW
    end

    Process1 -- "ZeroMQ TCP (Localhost)" --> Process2
    GW <==> |TCP APIs| MT5[MetaTrader 5 Terminal]
```

---

## Detailed Data Flow Overview (Function Tracing)

The following traces the application chronologically using the specific Python functions defined in the codebase.

### 1. Process Ignition (`autopilot.py`)

- `__main__`: Triggers an initial configuration start. It forks logic into two streams using `multiprocessing.Process`.
- `run_core_engine()`: Triggered in a dedicated background task. It instantiates `core.engine.Engine(config_path)` and hydrates the system with strategies (i.e. `PairsTrading`). 
- `Engine.start()`: Blocks the background OS thread indefinitely.
- `run_ui()`: Bound to the main thread to satisfy MacOS/Windows GUI threading safety rules. It initializes the `ui.dashboard.TradingDashboard` and kicks off `sys.exit(app.exec())`.

### 2. The Core Execution Hot-Path (`core/engine.py`)

Once `Engine.start()` runs, it calls `MT5Gateway.connect()`, followed by diving into a tight `while self.running:` interval sleep loop based on the config.

The core work happens inside `Engine._tick()`, repeating reliably at high speed:

1. **Market Fetching:** Iterates over mapped strategies and finds all unique symbols requested via `strategy.get_required_symbols()`.
2. **Gateway Bridge:** Hits `MT5Gateway.get_rates()` calling standard `mt5.copy_rates_from_pos()`.
3. **NumPy Casting (The "Secret Sauce"):** The `list` of `dict` returned is routed into `Engine.convert_rates_to_numpy()`. This strips objects and loads memory into isolated strict vectors (`np.empty(..., dtype=np.float64)`), which C-compiled NumPy runs at machine code speed.
4. **Data Broadcasting:** The Engine pushes the raw primary price immediately over IPC via `BusPublisher.publish("CHART_UPDATE", ...)` ensuring the decoupled UI remains perfectly in sync.

### 3. Vectorized Calculation Strategies (`strategies/pairs.py`)

Within the tick, the data payload (`market_data`) is pushed to `PairsTrading.evaluate()`:
- Two price vectors (`close1`, `close2`) are extracted.
- Arrays are constrained strictly cleanly via `[-min_len:]` slices ensuring vector safety.
- **Hardware Math**: Spread isolation is as fast as `spread = c1 - c2`. The engine avoids loops, natively computing rolling lookbacks via slices `spread[-self.lookback:]`, `np.mean()`, and `np.std()`.
- Calculates statistical anomalies `z_score = (current_spread - mean_spread) / std_spread`.
- If the true `z_score` breaches config `entry_threshold` bounds, an action signal `dict` is returned. A separate purely telemetry-bound `oscillator_payload` is generated either way.

The Engine captures these results. If an `oscillator_payload` triggered, it fires `BusPublisher.publish("OSCILLATOR_UPDATE", oscillator_data)`.

### 4. Broker Communication & Guardrails (`core/mt5_gateway.py`)

If `PairsTrading.evaluate()` returns an execution logic dictionary (the "signal"), the following occurs back in `Engine._tick()`:
- `MT5Gateway.get_open_positions(magic_num)` restricts catastrophic loops. If position count exceeds the fail-safe boundary `max_open_trades_per_strategy`, the signal evaporates.
- Engine executes via `Engine._execute_signal(...)`.
- The logic maps "points" into absolute precision decimals. Stop losses are physically mapped to exact prices `sl_price = price - (sl_points * point)`.
- **Order Shipment**: `MT5Gateway.execute_order(...)` wraps `mt5.order_send()`, configuring tight standard flags (`ORDER_TIME_GTC` coupled with `ORDER_FILLING_IOC` Immediate-Or-Cancel) to suppress standard slip rejections.
- If successful, it publishes a `TRADE_UPDATE` via the IPC Publisher bus.

### 5. Asynchronous User Interface Ingestion (`ui/dashboard.py` via `ui/bus_client.py`)

Over in Process 2, the `TradingDashboard` initialized a PyQT `QSplitter` mapping standard widgets out algorithmically.

- It initiated a `BusClient(QThread)`.
- `BusClient.run()` acts as a localized polling barrier polling the ZMQ subset port. It unpacks binary JSON blobs emitted by the quantitative engine.
- Upon receiving a topic array (e.g., `["CHART_UPDATE", payload_dict]`), the `BusClient` triggers pure, native Qt pyqtSignal variables natively across thread lines (e.g., `self.on_chart_update.emit(payload)`).
- The `TradingDashboard.__init__` previously hard-wired these bounds (`self.bus_client.on_chart_update.connect(self.chart_screen.update_price)`).
- Specific UI components react. `ChartWidget.update_price()` executes, extending internal UI state arrays and forcing localized PyQtGraph rendering updates on the next UI screen pulse frame. This guarantees the quantitative MT5 backend never hitches or halts waiting for OpenGL renders to resolve.
