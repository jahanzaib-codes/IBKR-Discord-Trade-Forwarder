"""
IBKR → Discord Trade Forwarder
Entry point: launches the GUI dashboard
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gui.dashboard import TradeDashboard

if __name__ == "__main__":
    app = TradeDashboard()
    app.run()
