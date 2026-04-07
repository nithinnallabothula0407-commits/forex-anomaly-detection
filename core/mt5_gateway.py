import MetaTrader5 as mt5
import logging
import time
from typing import Optional, Dict, Any, List

class MT5Gateway:
    """Handles communication with MetaTrader 5 terminal, order routing, and failsafe risk management."""
    
    def __init__(self, account: int, password: str, server: str, slippage: int = 10, max_retries: int = 3):
        self.account = account
        self.password = password
        self.server = server
        self.slippage = slippage
        self.max_retries = max_retries
        self.connected = False

    def connect(self) -> bool:
        if not mt5.initialize():
            logging.error(f"MT5 initialize() failed, error code = {mt5.last_error()}")
            return False

        authorized = mt5.login(self.account, password=self.password, server=self.server)
        if not authorized:
            logging.error(f"MT5 login failed, error code = {mt5.last_error()}")
            return False

        self.connected = True
        logging.info("MT5 Gateway connected successfully.")
        return True

    def disconnect(self) -> None:
        mt5.shutdown()
        self.connected = False
        logging.info("MT5 Gateway disconnected.")

    def get_symbol_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        if not self.connected:
            return None
        
        info = mt5.symbol_info(symbol)
        if info is None:
            logging.error(f"{symbol} not found, can not check info.")
            return None
            
        if not info.visible:
            logging.info(f"{symbol} is not visible, trying to switch on")
            if not mt5.symbol_select(symbol, True):
                logging.error(f"symbol_select({symbol}) failed")
                return None
                
        return info._asdict()

    def get_rates(self, symbol: str, timeframe: int, count: int) -> Optional[List[Dict[str, Any]]]:
        if not self.connected:
            return None
            
        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, count)
        if rates is None:
            logging.error(f"Failed to get rates for {symbol}")
            return None
            
        return [rate for rate in rates] # returns a list of dictionaries/tuples 

    def execute_order(self, symbol: str, order_type: int, volume: float, price: float, 
                      sl: float, tp: float, magic: int, comment: str) -> Optional[Dict[str, Any]]:
        """
        Executes an order WITH hard Stop Loss and Take Profit attached server-side.
        """
        if not self.connected:
            logging.error("Cannot execute order: MT5 not connected.")
            return None

        # Verify symbol is available
        symbol_info = self.get_symbol_info(symbol)
        if symbol_info is None:
            return None

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": self.slippage,
            "magic": magic,
            "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC, # IOC reduces rejection rates
        }

        # Attempt to send order with retries
        for attempt in range(self.max_retries):
            result = mt5.order_send(request)
            if result is None:
                logging.error("order_send returned None")
                time.sleep(0.5)
                continue
                
            if result.retcode == mt5.TRADE_RETCODE_DONE:
                logging.info(f"Order executed successfully: Ticket {result.order}")
                return result._asdict()
            else:
                logging.warning(f"Order send failed (Attempt {attempt+1}/{self.max_retries}), retcode: {result.retcode}")
                time.sleep(0.5)

        logging.error(f"Order totally failed after {self.max_retries} attempts.")
        return None
        
    def get_open_positions(self, magic: Optional[int] = None) -> List[Dict[str, Any]]:
        if not self.connected:
            return []
            
        positions = mt5.positions_get()
        if positions is None:
            return []
            
        parsed_positions = [pos._asdict() for pos in positions]
        if magic is not None:
            parsed_positions = [pos for pos in parsed_positions if pos['magic'] == magic]
            
        return parsed_positions
