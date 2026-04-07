import logging
import uuid
import MetaTrader5 as mt5
from typing import Optional, Dict, Any, List

class SimBroker:
    """
    Paper Trading Gateway explicitly mirroring the MT5 connection footprint.
    Instantiates severe deterministic mathematical penalties on spreads.
    """
    
    def __init__(self, slippage_points: int = 10):
        self.slippage = slippage_points
        self.connected = True
        self.open_positions = []
        self._current_prices = {}

    def connect(self) -> bool:
        logging.info("[SANDBOX] Engine swapped to Simulation Broker.")
        return True

    def disconnect(self) -> None:
        pass

    def get_symbol_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        hist = self._current_prices.get(symbol)
        if hist:
            return {"point": hist['point'], "ask": hist['ask'], "bid": hist['bid']}
        # Approximation mapping
        return {"point": 0.00001 if "JPY" not in symbol else 0.001, "ask": 1.0, "bid": 1.0}

    def set_current_prices(self, symbol: str, bid: float, ask: float, point: float) -> None:
        self._current_prices[symbol] = {'bid': bid, 'ask': ask, 'point': point}

    def get_rates(self, symbol: str, timeframe: int, count: int) -> Optional[List[Dict[str, Any]]]:
        # Interface mocked natively; Backtest Engine passes history arrays directly.
        pass

    def execute_order(self, symbol: str, order_type: int, volume: float, price: float, 
                      sl: float, tp: float, magic: int, comment: str) -> Optional[Dict[str, Any]]:
        """
        Executes orders algorithmically injecting hardware Wi-Fi drops via slippage metrics.
        """
        info = self.get_symbol_info(symbol)
        if not info:
            return None
            
        point = info['point']
        slippage_cost = self.slippage * point
        
        execution_price = price
        if order_type == mt5.ORDER_TYPE_BUY:
            execution_price += slippage_cost # Penalty 
        elif order_type == mt5.ORDER_TYPE_SELL:
            execution_price -= slippage_cost # Penalty
            
        # Generating deterministic 8-digit server ticket Mock
        ticket = int(uuid.uuid4().int % 100000000)
        
        position = {
            "ticket": ticket,
            "symbol": symbol,
            "volume": volume,
            "type": order_type,
            "price_open": execution_price,
            "sl": sl,
            "tp": tp,
            "magic": magic,
            "comment": comment
        }
        
        self.open_positions.append(position)
        logging.info(f"[SIM] Server Fill -> {symbol} | Type {order_type} | @ {execution_price:.5f} [SL: {sl:.5f} | TP: {tp:.5f}] (Slippage: {self.slippage})")
        
        return {"order": ticket, "retcode": 10009} # TRADE_RETCODE_DONE equivalent

    def get_open_positions(self, magic: Optional[int] = None) -> List[Dict[str, Any]]:
        if magic is not None:
            return [p for p in self.open_positions if p['magic'] == magic]
        return self.open_positions
        
    def evaluate_sl_tp_triggers(self, current_prices: Dict[str, Dict[str, float]]) -> List[Dict[str, Any]]:
        """
        Tick-by-Tick mock simulating MetaTrader validating stops server-side.
        """
        closed_this_tick = []
        
        for pos in self.open_positions[:]:
            sym = pos["symbol"]
            prices = current_prices.get(sym)
            if not prices:
                continue
                
            bid = prices["bid"]
            ask = prices["ask"]
            
            if pos["type"] == mt5.ORDER_TYPE_BUY:
                if bid <= pos["sl"] or bid >= pos["tp"]:
                    closed_this_tick.append(pos)
                    self.open_positions.remove(pos)
            elif pos["type"] == mt5.ORDER_TYPE_SELL:
                if ask >= pos["sl"] or ask <= pos["tp"]:
                    closed_this_tick.append(pos)
                    self.open_positions.remove(pos)
                    
        return closed_this_tick
