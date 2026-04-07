import multiprocessing
import sys
import logging
import time

def run_core_engine(shutdown_event):
    """Process 1: The Headless Quantitative Core (ZMQ PUB)."""
    from core.engine import Engine
    from strategies.pairs import PairsTrading
    from strategies.trend import TrendFollowing
    import yaml

    engine = None
    try:
        engine = Engine(config_path="config.yaml")

        # Hydrate active strategies
        with open("config.yaml", "r") as f:
            cfg = yaml.safe_load(f)

        s_cfg = cfg.get("strategies", {})
        
        if s_cfg.get("pairs_trading", {}).get("enabled", False):
            engine.strategies.append(PairsTrading("pairs_trading", s_cfg["pairs_trading"]))
            
        if s_cfg.get("trend_following", {}).get("enabled", False):
            engine.strategies.append(TrendFollowing("trend_following", s_cfg["trend_following"]))

        logging.info("Process 1: Engine armed. Launching headless polling loop.")
        
        # Pass the event to the engine so it checks it every loop tick
        engine.start(shutdown_event) 
        
    except KeyboardInterrupt:
        logging.info("KeyboardInterrupt in Core Engine.")
    except Exception as e:
        logging.error(f"FATAL: Core Engine hardware execution loop failed: {e}")
    finally:
        if engine:
            logging.info("Process 1: Safely decoupling MT5 and ZeroMQ...")
            engine.stop()

def run_ui():
    """Process 2: The Decoupled PyQT6 Pixel Manager (ZMQ SUB)."""
    # Import specific UI late to avoid GIL overhead in Core Process
    from PyQt6.QtWidgets import QApplication
    from ui.dashboard import TradingDashboard

    app = QApplication(sys.argv)
    
    dashboard = TradingDashboard(config_path="config.yaml")
    dashboard.show()
    
    # Do NOT call sys.exit() here. Just return the exit code.
    return app.exec()

if __name__ == "__main__":
    # Windows Multi-Processing failsafe requirement
    multiprocessing.freeze_support()
    
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] ARCH: %(message)s")
    logging.info("INITIALIZING THE DECOUPLED TRINITY LOW-LATENCY ARCHITECTURE.")

    # Create the clean-shutdown signal
    shutdown_event = multiprocessing.Event()

    # Component A: Spawn Process 1 and pass the event
    core_process = multiprocessing.Process(
        target=run_core_engine, 
        args=(shutdown_event,), 
        name="QuantitativeEngine"
    )
    core_process.start()
    
    # Component C: Run Process 2 natively in Main thread for OpenGL/Qt6 safety
    try:
        exit_code = run_ui() # This blocks until the user clicks the 'X' on the window
    except KeyboardInterrupt:
        logging.info("Ctrl+C detected.")
    except Exception as e:
        logging.error(f"UI Window failure: {e}")
    finally:
        logging.info("User requested exit. Sending graceful shutdown signal to Core Engine...")
        
        # 1. Ask the engine nicely to stop what it's doing
        shutdown_event.set()
        
        # 2. Wait up to 5 seconds for it to close MT5 and pack up its memory
        core_process.join(timeout=5)
        
        # 3. If it's frozen and refuses to close after 5 seconds, THEN we shoot it.
        if core_process.is_alive():
            logging.warning("Core Engine refused to exit gracefully. Forcing termination.")
            core_process.terminate()
            core_process.join()
            
        logging.info("ARCHITECTURE SUCCESSFULLY DISMANTLED.")
        sys.exit(0)
