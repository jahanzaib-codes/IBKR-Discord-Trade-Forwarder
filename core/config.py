"""
Configuration manager — loads/saves settings to config.json
Handles multi-account configurations
"""

import json
import os
from typing import Dict, Any

CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.json")

DEFAULT_CONFIG = {
    "accounts": {
        "account_a": {
            "label": "Account A",
            "enabled": True,
            "ibkr": {
                "host": "127.0.0.1",
                "port": 7497,
                "client_id": 1,
                "account_id": ""
            },
            "discord": {
                "webhook_url": "",
                "bot_name": "IBKR Trade Bot",
                "avatar_url": ""
            },
            "message_format": {
                "entry_color": 3066993,
                "exit_color": 15548997,
                "show_pnl": True,
                "show_order_id": True,
                "show_account": False,
                "show_avg_price": True,
                "embed_style": True,
                "entry_title": "📈 New Trade Executed",
                "exit_title": "📉 Trade Closed",
                "footer_text": "IBKR Trade Forwarder"
            }
        },
        "account_b": {
            "label": "Account B",
            "enabled": False,
            "ibkr": {
                "host": "127.0.0.1",
                "port": 4001,
                "client_id": 2,
                "account_id": ""
            },
            "discord": {
                "webhook_url": "",
                "bot_name": "IBKR Trade Bot 2",
                "avatar_url": ""
            },
            "message_format": {
                "entry_color": 3066993,
                "exit_color": 15548997,
                "show_pnl": True,
                "show_order_id": True,
                "show_account": False,
                "show_avg_price": True,
                "embed_style": True,
                "entry_title": "📈 New Trade Executed",
                "exit_title": "📉 Trade Closed",
                "footer_text": "IBKR Trade Forwarder"
            }
        }
    },
    "app": {
        "auto_reconnect": True,
        "reconnect_delay": 5,
        "log_level": "INFO",
        "duplicate_filter_seconds": 10
    }
}


def load_config() -> Dict[str, Any]:
    """Load config from disk or return defaults."""
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            # Merge with defaults so new keys appear
            return _deep_merge(DEFAULT_CONFIG, cfg)
        except Exception:
            pass
    return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(cfg: Dict[str, Any]) -> None:
    """Save config to disk."""
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def _deep_merge(base: Dict, override: Dict) -> Dict:
    """Recursively merge override into base."""
    result = json.loads(json.dumps(base))
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result
