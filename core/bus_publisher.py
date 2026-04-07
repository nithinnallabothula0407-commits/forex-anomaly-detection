import zmq
import json
import logging
from typing import Dict, Any

class BusPublisher:
    """ZeroMQ Publisher for broadcasting events to the UI Component."""
    
    def __init__(self, port: int):
        self.port = port
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.PUB)
        
        # In a low latency system, bind is preferred on the stable core component
        bind_address = f"tcp://127.0.0.1:{self.port}"
        self.socket.bind(bind_address)
        logging.info(f"BusPublisher initialized and bound to {bind_address}")

    def publish(self, topic: str, payload: Dict[str, Any]) -> None:
        """
        Publishes a JSON payload to a specific topic.
        Topics expected: 'CHART_UPDATE', 'OSCILLATOR_UPDATE', 'TRADE_UPDATE'
        """
        try:
            message = {
                "topic": topic,
                "data": payload
            }
            # Serialize payload to JSON
            json_message = json.dumps(message)
            
            # Send multipart message: Topic, JSON Payload
            self.socket.send_string(topic, zmq.SNDMORE)
            self.socket.send_string(json_message)
        except Exception as e:
            logging.error(f"Failed to publish message to topic {topic}: {e}")

    def close(self) -> None:
        """Graceful shutdown of the publisher socket."""
        self.socket.close()
        self.context.term()
        logging.info("BusPublisher socket closed and context terminated.")

