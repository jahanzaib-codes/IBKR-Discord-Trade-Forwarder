"""
install_and_run.py
Double-click this file (or run: python install_and_run.py)
to auto-install dependencies and launch the dashboard.
"""
import subprocess
import sys
import os

def main():
    print("="*50)
    print("  IBKR → Discord Trade Forwarder — Setup")
    print("="*50)
    print()

    reqs = os.path.join(os.path.dirname(__file__), "requirements.txt")
    print("[1/2] Installing requirements...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", reqs, "--quiet"])
    print("      Done.")
    print()
    print("[2/2] Launching dashboard...")

    main_py = os.path.join(os.path.dirname(__file__), "main.py")
    os.execv(sys.executable, [sys.executable, main_py])

if __name__ == "__main__":
    main()
