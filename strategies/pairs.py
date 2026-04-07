import numpy as np
from typing import Dict, Any, Tuple, Optional, List
from strategies.base import BaseStrategy

class PairsTrading(BaseStrategy):
    """Mean Reversion using the Statistical Z-score of a spread between two assets."""

    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        self.sym1 = self.config["symbol_1"]
        self.sym2 = self.config["symbol_2"]
        self.lookback = self.config["z_score_lookback"]
        self.entry_threshold = self.config["entry_z_score_threshold"]
        self.exit_threshold = self.config["exit_z_score_threshold"]
        self.tf = self._parse_timeframe(self.config["timeframe"])

    def get_required_symbols(self) -> List[str]:
        return [self.sym1, self.sym2]

    def get_mt5_timeframe(self) -> int:
        return self.tf

    def evaluate(self, market_data: Dict[str, Dict[str, np.ndarray]]) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        if self.sym1 not in market_data or self.sym2 not in market_data:
            return None, None

        close1 = market_data[self.sym1]["close"]
        close2 = market_data[self.sym2]["close"]

        # Ensure same length arrays for vector math
        min_len = min(len(close1), len(close2))
        if min_len < self.lookback:
            return None, None

        c1 = close1[-min_len:]
        c2 = close2[-min_len:]

        # Calculate absolute spread (NumPy vectorized subtraction)
        spread = c1 - c2
        
        # Calculate Rolling Mean and Std over the lookback window
        window = spread[-self.lookback:]
        mean_spread = np.mean(window)
        std_spread = np.std(window)

        if std_spread == 0:
            return None, None

        current_spread = spread[-1]
        
        # The true Z-Score
        z_score = float((current_spread - mean_spread) / std_spread)

        signal = None
        
        # Primary execution targets symbol 1.
        # Spreads expanding beyond +2 std dev signal mean reversion (short spread: short sym1, long sym2 proxy)
        if z_score > self.entry_threshold:
            signal = {
                "action": "SELL",
                "symbol": self.sym1,
                "sl_points": self.config["stop_loss_points"],
                "tp_points": self.config["take_profit_points"],
                "lot_size": self.config["lot_size"]
            }
        # Spreads compressing below -2 std dev signal expansion (long spread: long sym1, short sym2 proxy)
        elif z_score < -self.entry_threshold:
            signal = {
                "action": "BUY",
                "symbol": self.sym1,
                "sl_points": self.config["stop_loss_points"],
                "tp_points": self.config["take_profit_points"],
                "lot_size": self.config["lot_size"]
            }

        oscillator_payload = {
            "value": z_score,
            "upper_bound": self.entry_threshold,
            "lower_bound": -self.entry_threshold
        }

        return signal, oscillator_payload
