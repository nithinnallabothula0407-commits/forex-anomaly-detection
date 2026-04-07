import time
import yaml
import logging
import numpy as np
import MetaTrader5 as mt5
from typing import Dict, Any, List

from core.mt5_gateway import MT5Gateway
from core.bus_publisher import BusPublisher

class Engine:
    """The Headless Core Daemon. Ensures fast 1-second cadence completely isolated from GUI rendering."""
    
    def __init__(self, config_path: str = "config.yaml"):
        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)
            
        system_cfg = self.config.get("system", {})
        self.poll_interval = system_cfg.get("polling_interval_sec", 1.0)
        
        pub_port = system_cfg.get("zmq_pub_port", 5555)
        self.publisher = BusPublisher(port=pub_port)
        
        mt5_cfg = self.config.get("mt5", {})
        self.gateway = MT5Gateway(
            account=mt5_cfg.get("account", 0),
            password=mt5_cfg.get("password", ""),
            server=mt5_cfg.get("server", ""),
            slippage=self.config.get("risk_management", {}).get("slippage_points", 10),
            max_retries=mt5_cfg.get("max_retries", 3)
        )
        
        self.strategies = []
        self.running = False
        
        self._setup_logging(system_cfg.get("log_level", "INFO"))

    def _setup_logging(self, level: str) -> None:
        numeric_level = getattr(logging, level.upper(), logging.INFO)
        logging.basicConfig(
            level=numeric_level,
            format="%(asctime)s [%(levelname)s] CORE: %(message)s"
        )
        
    def convert_rates_to_numpy(self, rates: List[Dict[str, Any]]) -> Dict[str, np.ndarray]:
        """Convert MT5 structured data into raw NumPy arrays to bypass Python GIL limitations on iterations."""
        count = len(rates)
        times = np.empty(count, dtype=np.int64)
        opens = np.empty(count, dtype=np.float64)
        highs = np.empty(count, dtype=np.float64)
        lows = np.empty(count, dtype=np.float64)
        closes = np.empty(count, dtype=np.float64)
        volumes = np.empty(count, dtype=np.float64)
        
        for i, r in enumerate(rates):
            times[i] = r['time']
            opens[i] = r['open']
            highs[i] = r['high']
            lows[i] = r['low']
            closes[i] = r['close']
            volumes[i] = r['real_volume']
            
        return {
            "time": times,
            "open": opens,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": volumes
        }

    def start(self, shutdown_event=None) -> None:
        if not self.gateway.connect():
            logging.error("Engine failed to start: Gateway not connected.")
            return
            
        self.running = True
        logging.info("Core Engine started successfully.")
        
        # Production Hot-Path Polling Loop
        while self.running:
            if shutdown_event and shutdown_event.is_set():
                logging.info("Engine received external shutdown signal. Breaking polling loop...")
                break
                
            start_time = time.time()
            
            self._tick()
            
            elapsed = time.time() - start_time
            sleep_time = max(0, self.poll_interval - elapsed)
            time.sleep(sleep_time)

    def _tick(self) -> None:
        """A single iteration of the quantitative trading loop."""
        for strategy in self.strategies:
            if not strategy.is_enabled:
                continue
                
            required_symbols = strategy.get_required_symbols()
            timeframe_val = strategy.get_mt5_timeframe()
            
            market_data = {}
            data_valid = True
            
            # 1. Fetch data
            for sym in required_symbols:
                lookback = self.config["strategies"].get(strategy.name, {}).get("z_score_lookback", 100)
                # Pad lookback slightly to ensure window fills correctly
                rates = self.gateway.get_rates(sym, timeframe_val, lookback + 50)
                if not rates:
                    data_valid = False
                    break
                market_data[sym] = self.convert_rates_to_numpy(rates)
                
            if not data_valid:
                continue
                
            # Broadcast the latest full candle for the candlestick visualization 
            if required_symbols:
                main_sym = required_symbols[0]
                last_time = int(market_data[main_sym]["time"][-1])
                self.publisher.publish("CHART_UPDATE", {
                    "symbol": main_sym, 
                    "time": last_time,
                    "open": float(market_data[main_sym]["open"][-1]),
                    "high": float(market_data[main_sym]["high"][-1]),
                    "low": float(market_data[main_sym]["low"][-1]),
                    "close": float(market_data[main_sym]["close"][-1]),
                    "price": float(market_data[main_sym]["close"][-1]) # Kept for backward compatibility if needed
                })
            
            # 2. Vectorized Evaluation
            signal, oscillator_data = strategy.evaluate(market_data)
            
            if oscillator_data:
                self.publisher.publish("OSCILLATOR_UPDATE", oscillator_data)
            
            # 3. Hardware Failsafe Risk Management Check
            if signal:
                magic_num = self.config["risk_management"]["magic_number_base"] + (hash(strategy.name) % 1000)
                open_positions = self.gateway.get_open_positions(magic=magic_num)
                if len(open_positions) >= self.config["risk_management"]["max_open_trades_per_strategy"]:
                    logging.info(f"Skipping signal for {strategy.name}, max open trades reached.")
                    continue
                
                # 4. Strict Server-Side Execution
                self._execute_signal(strategy.name, signal, magic_num)

    def _execute_signal(self, strategy_name: str, signal: Dict[str, Any], magic: int) -> None:
        action = signal["action"]
        symbol = signal["symbol"]
        lot_size = signal["lot_size"]
        sl_points = signal["sl_points"]
        tp_points = signal["tp_points"]
        
        symbol_info = self.gateway.get_symbol_info(symbol)
        if not symbol_info:
            return
            
        point = symbol_info["point"]
        ask = symbol_info["ask"]
        bid = symbol_info["bid"]
        
        if action == "BUY":
            price = ask
            sl_price = price - (sl_points * point)
            tp_price = price + (tp_points * point)
            order_type = mt5.ORDER_TYPE_BUY
        elif action == "SELL":
            price = bid
            sl_price = price + (sl_points * point)
            tp_price = price - (tp_points * point)
            order_type = mt5.ORDER_TYPE_SELL
        else:
            return
            
        result = self.gateway.execute_order(
            symbol=symbol,
            order_type=order_type,
            volume=lot_size,
            price=price,
            sl=sl_price,
            tp=tp_price,
            magic=magic,
            comment=f"{strategy_name}_ALG"
        )
        
        if result:
            self.publisher.publish("TRADE_UPDATE", {
                "ticket": result["order"],
                "strategy": strategy_name,
                "action": action,
                "symbol": symbol,
                "volume": lot_size,
                "price": price
            })

    def stop(self) -> None:
        self.running = False
        self.gateway.disconnect()
        self.publisher.close()
        logging.info("Core Engine visually stopped.")
