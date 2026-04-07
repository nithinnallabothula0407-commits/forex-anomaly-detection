import abc
import numpy as np
import MetaTrader5 as mt5
from typing import Dict, Any, Tuple, Optional, List

class BaseStrategy(abc.ABC):
    """
    Abstract base class forcing strict vectorized logic using NumPy.
    NO Pandas is permitted in implementations to respect GIL performance limits.
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.config = config
        self.is_enabled = config.get("enabled", False)
        
    @abc.abstractmethod
    def get_required_symbols(self) -> List[str]:
        """Returns the lists of symbols this strategy needs to fetch."""
        pass
        
    @abc.abstractmethod
    def get_mt5_timeframe(self) -> int:
        """Converts string config timeframe to mt5 constants."""
        pass

    def _parse_timeframe(self, tf_str: str) -> int:
        timeframes = {
            "M15": mt5.TIMEFRAME_M15,
            "H1": mt5.TIMEFRAME_H1,
            "H4": mt5.TIMEFRAME_H4
        }
        return timeframes.get(tf_str.upper(), mt5.TIMEFRAME_H1)

    @abc.abstractmethod
    def evaluate(self, market_data: Dict[str, Dict[str, np.ndarray]]) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        Calculates indicators purely over NumPy arrays.
        
        Args:
            market_data: Dictionary mapping symbol to vector dictionaries 
                         (e.g. market_data['EURUSD']['close'])
        
        Returns:
            Tuple(Signal, OscillatorData)
            
            Signal format:
            {
                "action": "BUY" | "SELL",
                "symbol": str,
                "sl_points": int,
                "tp_points": int,
                "lot_size": float
            } or None
            
            OscillatorData format:
            {
                "value": float,
                "upper_bound": float,
                "lower_bound": float
            } or None
        """
        pass
