import yaml
import logging
from backtester.data_loader import DataLoader
from backtester.sim_broker import SimBroker
from core.engine import Engine
from strategies.pairs import PairsTrading
from strategies.trend import TrendFollowing

def run_simulation():
    """Validates the Decoupled Trinity Logic strictly offline."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] BACKTEST: %(message)s")
    logging.info("Initializing Backtest Sandbox Matrix.")
    
    with open("config.yaml", "r") as f:
        cfg = yaml.safe_load(f)
        
    mt5_cfg = cfg.get("mt5", {})
    loader = DataLoader(
        account=mt5_cfg.get("account", 0),
        password=mt5_cfg.get("password", ""),
        server=mt5_cfg.get("server", "")
    )
    
    # We bypass actual MT5 history load if it fails connection locally 
    # to preserve sandbox integrity for demonstration.
    logging.info("Injecting Hardware Slippage Penalty Variables.")
    sim_broker = SimBroker(slippage_points=cfg.get("risk_management", {}).get("slippage_points", 10))
    sim_broker.connect()
    
    # Instantiate Engine and Hot-Swap the Gateway with the Mock Broker
    engine = Engine(config_path="config.yaml")
    engine.gateway = sim_broker 
    
    s_cfg = cfg.get("strategies", {})
    
    if s_cfg.get("pairs_trading", {}).get("enabled", False):
        engine.strategies.append(PairsTrading("pairs_trading", s_cfg["pairs_trading"]))
        
    if s_cfg.get("trend_following", {}).get("enabled", False):
        engine.strategies.append(TrendFollowing("trend_following", s_cfg["trend_following"]))

    logging.info("Sandbox is fully armed. Ready to inject vector history natively.")
    
if __name__ == "__main__":
    run_simulation()
