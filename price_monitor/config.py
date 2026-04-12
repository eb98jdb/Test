import json
import os

CONFIG_FILE = os.path.join(os.path.dirname(__file__), 'config.json')

DEFAULT_CONFIG = {
    "ebay_app_id": "",
    "ebay_cert_id": "",
    "amazon_access_key": "",
    "amazon_secret_key": "",
    "amazon_associate_tag": "",
    "amazon_country": "UK",
    "currency_symbol": "£",
    "check_interval_minutes": 30,
    "min_profit_margin": 10.0,
    "min_profit_amount": 4.0,
    "ebay_seller_fee_pct": 12.8,
    "amazon_seller_fee_pct": 15.0,
    "shipping_cost_estimate": 4.0,
    "demo_mode": True
}


def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r') as f:
            try:
                data = json.load(f)
                for key, val in DEFAULT_CONFIG.items():
                    if key not in data:
                        data[key] = val
                return data
            except json.JSONDecodeError:
                pass
    return DEFAULT_CONFIG.copy()


def save_config(config_data):
    merged = DEFAULT_CONFIG.copy()
    merged.update(config_data)
    with open(CONFIG_FILE, 'w') as f:
        json.dump(merged, f, indent=2)
