"""
MediBot on this computer:  python run_medibot.py      then open http://127.0.0.1:5001
Other address or port: MEDIBOT_HOST, MEDIBOT_PORT.
"""
import logging

from medibot_app import create_app
from preventvital import server
from preventvital.config import MEDIBOT

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    server.serve(create_app, MEDIBOT)
