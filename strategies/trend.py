import numpy as np
from typing import Dict, Any, Tuple, Optional, List
from strategies.base import BaseStrategy

class TrendFollowing(BaseStrategy):
    """Fast/Slow EMA Crossover via highly optimized NumPy execution."""

    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        self.sym = self.config["symbol"]
        self.fast_period = self.config["fast_ema_period"]
        self.slow_period = self.config["slow_ema_period"]
        self.tf = self._parse_timeframe(self.config["timeframe"])

    def get_required_symbols(self) -> List[str]:
        return [self.sym]

    def get_mt5_timeframe(self) -> int:
        return self.tf

    def _calc_ema(self, series: np.ndarray, period: int) -> np.ndarray:
        """
        Calculates EMA. Since Python recursive loops over small arrays (100 elements) 
        are sub-millisecond, this completely bypasses massive Pandas memory instantiation.
        """
        alpha = 2.0 / (period + 1.0)
        ema = np.zeros_like(series)
        ema[period-1] = np.mean(series[:period])
        
        for i in range(period, len(series)):
            ema[i] = (series[i] - ema[i-1]) * alpha + ema[i-1]
        return ema

    def evaluate(self, market_data: Dict[str, Dict[str, np.ndarray]]) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        if self.sym not in market_data:
            return None, None

        close = market_data[self.sym]["close"]
        if len(close) < self.slow_period + 10:
            return None, None

        fast_ema = self._calc_ema(close, self.fast_period)
        slow_ema = self._calc_ema(close, self.slow_period)

        current_fast = fast_ema[-1]
        current_slow = slow_ema[-1]
        prev_fast = fast_ema[-2]
        prev_slow = slow_ema[-2]

        signal = None
        # Golden Cross (Fast crosses above Slow)
        if current_fast > current_slow and prev_fast <= prev_slow:
            signal = {
                "action": "BUY",
                "symbol": self.sym,
                "sl_points": self.config["stop_loss_points"],
                "tp_points": self.config["take_profit_points"],
                "lot_size": self.config["lot_size"]
            }
        # Death Cross (Fast crosses below Slow)
        elif current_fast < current_slow and prev_fast >= prev_slow:
            signal = {
                "action": "SELL",
                "symbol": self.sym,
                "sl_points": self.config["stop_loss_points"],
                "tp_points": self.config["take_profit_points"],
                "lot_size": self.config["lot_size"]
            }

        # Passing difference to plot the MACD-style histogram in the UI Oscillator
        macd_diff = float(current_fast - current_slow)
        oscillator_payload = {
            "value": macd_diff,
            "upper_bound": 0.0,
            "lower_bound": 0.0
        }

        return signal, oscillator_payload
