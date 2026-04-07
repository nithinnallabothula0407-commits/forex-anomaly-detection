import MetaTrader5 as mt5
import numpy as np
import logging
from typing import Dict, Any, List

class DataLoader:
    """Extracts heavy historical blocks dynamically from the MetaTrader 5 Socket."""
    
    def __init__(self, account: int, password: str, server: str):
        self.account = account
        self.password = password
        self.server = server
        self.connected = False

    def connect(self) -> bool:
        if not mt5.initialize():
            logging.error(f"MT5 Init Timeout [DataLoader]")
            return False

        if not mt5.login(self.account, password=self.password, server=self.server):
            logging.error(f"MT5 Auth Rejected [DataLoader]")
            return False

        self.connected = True
        return True

    def disconnect(self) -> None:
        mt5.shutdown()
        self.connected = False

    def fetch_history_numpy(self, symbol: str, timeframe: int, count: int) -> Dict[str, np.ndarray]:
        """
        Dumps raw server M15/H1 structural rates cleanly into 
        C-Contiguous NumPy arrays for instant backtest vectorization.
        """
        if not self.connected:
            raise RuntimeError("Backtest DataLoader offline. Check Router.")
            
        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, count)
        if rates is None:
            raise ValueError(f"Broker rejected historical fetch for symbol {symbol}")
            
        return {
            "time": np.array([r['time'] for r in rates], dtype=np.int64),
            "open": np.array([r['open'] for r in rates], dtype=np.float64),
            "high": np.array([r['high'] for r in rates], dtype=np.float64),
            "low": np.array([r['low'] for r in rates], dtype=np.float64),
            "close": np.array([r['close'] for r in rates], dtype=np.float64),
            "volume": np.array([r['real_volume'] for r in rates], dtype=np.float64)
        }
