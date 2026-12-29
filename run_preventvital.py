"""
PreventVital on this computer:  python run_preventvital.py      then open http://127.0.0.1:5000
Other address or port: PREVENTVITAL_HOST, PREVENTVITAL_PORT.
"""
import logging

from preventvital_app import create_app
from preventvital import server
from preventvital.config import PREVENTVITAL

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    server.serve(create_app, PREVENTVITAL, server.load_search)
