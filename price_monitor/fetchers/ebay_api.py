import requests
import base64
import random
import logging
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)

# Demo eBay UK prices (GBP) — the sell side, priced above Amazon
# to represent what buyers pay on eBay vs discounted Amazon listings
DEMO_DATA = {
    "sony wh-1000xm5": [
        {"title": "Sony WH-1000XM5 Wireless Noise Cancelling Headphones - Black", "price": 275.00, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo1"},
        {"title": "Sony WH-1000XM5 Headphones (Open Box)", "price": 249.00, "condition": "Open Box", "url": "https://www.ebay.co.uk/itm/demo2"},
        {"title": "Sony WH-1000XM5 - Silver, Brand New Sealed", "price": 285.00, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo3"},
    ],
    "airpods pro": [
        {"title": "Apple AirPods Pro 2nd Gen with MagSafe Case (USB-C)", "price": 219.00, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo4"},
        {"title": "Apple AirPods Pro 2nd Generation - Sealed Box", "price": 224.99, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo5"},
        {"title": "AirPods Pro Gen 2 - Lightly Used, Excellent Condition", "price": 195.00, "condition": "Used", "url": "https://www.ebay.co.uk/itm/demo6"},
    ],
    "nintendo switch oled": [
        {"title": "Nintendo Switch OLED Model - White Joy-Con", "price": 299.00, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo7"},
        {"title": "Nintendo Switch OLED - Neon Blue/Red", "price": 309.00, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo8"},
        {"title": "Nintendo Switch OLED Bundle + 2 Games", "price": 325.00, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo9"},
    ],
    "samsung qled 65": [
        {"title": "Samsung 65\" QN90C Neo QLED 4K Smart TV 2023", "price": 849.00, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo10"},
        {"title": "Samsung 65 Inch QLED Q70C 4K UHD", "price": 819.00, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo11"},
    ],
    "rtx 4070": [
        {"title": "NVIDIA GeForce RTX 4070 12GB GDDR6X - Founders Edition", "price": 469.00, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo12"},
        {"title": "ASUS Dual GeForce RTX 4070 OC Edition 12GB", "price": 479.00, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo13"},
        {"title": "MSI VENTUS 2X RTX 4070 12G OC", "price": 459.00, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo14"},
    ],
    "ipad air": [
        {"title": "Apple iPad Air 5th Gen 64GB Wi-Fi - Space Grey", "price": 469.00, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo15"},
        {"title": "iPad Air 5th Generation 256GB - Blue (Wi-Fi)", "price": 599.00, "condition": "New", "url": "https://www.ebay.co.uk/itm/demo16"},
        {"title": "Apple iPad Air 5 64GB - Starlight - Mint Condition", "price": 439.00, "condition": "Used", "url": "https://www.ebay.co.uk/itm/demo17"},
    ],
}

DEFAULT_DEMO = [
    {"title": "Item on eBay UK (Demo)", "price": round(random.uniform(40, 400), 2), "condition": "New", "url": "https://www.ebay.co.uk/itm/demo99"},
]


class EbayFetcher:
    TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
    SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"

    def __init__(self, config):
        self.app_id = config.get('ebay_app_id', '')
        self.cert_id = config.get('ebay_cert_id', '')
        self.demo_mode = config.get('demo_mode', True)
        self._token = None
        self._token_expiry = None

    def search(self, keyword, limit=5):
        if self.demo_mode or not self.app_id:
            return self._demo_search(keyword, limit)
        try:
            return self._api_search(keyword, limit)
        except Exception as e:
            logger.error(f"eBay API error: {e}. Falling back to demo data.")
            return self._demo_search(keyword, limit)

    def _get_token(self):
        if self._token and self._token_expiry and datetime.now() < self._token_expiry:
            return self._token

        credentials = f"{self.app_id}:{self.cert_id}"
        encoded = base64.b64encode(credentials.encode()).decode()
        headers = {
            "Authorization": f"Basic {encoded}",
            "Content-Type": "application/x-www-form-urlencoded",
        }
        data = "grant_type=client_credentials&scope=https%3A%2F%2Fapi.ebay.com%2Foauth%2Fapi_scope"

        resp = requests.post(self.TOKEN_URL, headers=headers, data=data, timeout=10)
        resp.raise_for_status()
        token_data = resp.json()
        self._token = token_data['access_token']
        self._token_expiry = datetime.now() + timedelta(seconds=token_data.get('expires_in', 7200) - 60)
        return self._token

    def _api_search(self, keyword, limit):
        token = self._get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-EBAY-C-MARKETPLACE-ID": "EBAY_GB",
        }
        params = {
            "q": keyword,
            "limit": limit,
            "filter": "conditions:{NEW|USED_EXCELLENT}",
        }
        resp = requests.get(self.SEARCH_URL, headers=headers, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        results = []
        for item in data.get('itemSummaries', []):
            price_info = item.get('price', {})
            price = float(price_info.get('value', 0))
            if price <= 0:
                continue
            results.append({
                'title': item.get('title', ''),
                'price': price,
                'url': item.get('itemWebUrl', ''),
                'condition': item.get('condition', 'Unknown'),
            })
        return results

    def _demo_search(self, keyword, limit):
        kw = keyword.lower()
        results = None
        for key, data in DEMO_DATA.items():
            if any(part in kw for part in key.split()):
                results = data
                break

        if not results:
            results = DEFAULT_DEMO

        # Add slight random variation to prices to simulate live data
        out = []
        for item in results[:limit]:
            variation = random.uniform(-0.03, 0.03)
            out.append({
                'title': item['title'],
                'price': round(item['price'] * (1 + variation), 2),
                'url': item['url'],
                'condition': item['condition'],
            })
        return out

    # ------------------------------------------------------------------
    # Sold / completed listings history
    # ------------------------------------------------------------------

    FINDING_URL = "https://svcs.ebay.com/services/search/FindingService/v1"

    # Base sold prices for demo (GBP) — reflect eBay sell-side market prices
    _SOLD_BASE = {
        "sony wh-1000xm5":      (272, "Sony WH-1000XM5 Wireless Noise Cancelling Headphones"),
        "airpods pro":           (217, "Apple AirPods Pro 2nd Generation (USB-C)"),
        "nintendo switch oled":  (301, "Nintendo Switch OLED Model Console"),
        "samsung qled 65":       (835, "Samsung 65\" QLED 4K Smart TV"),
        "rtx 4070":              (465, "ASUS/MSI GeForce RTX 4070 12GB GDDR6X"),
        "ipad air":              (461, "Apple iPad Air 5th Generation 64GB Wi-Fi"),
    }

    def get_sold_history(self, keyword, limit=5):
        """Return the last `limit` sold/completed eBay UK listings for keyword."""
        if self.demo_mode or not self.app_id:
            return self._demo_sold_history(keyword, limit)
        try:
            return self._api_sold_history(keyword, limit)
        except Exception as e:
            logger.error(f"eBay sold history error: {e}. Falling back to demo.")
            return self._demo_sold_history(keyword, limit)

    def _api_sold_history(self, keyword, limit):
        params = {
            "OPERATION-NAME": "findCompletedItems",
            "SERVICE-VERSION": "1.0.0",
            "SECURITY-APPNAME": self.app_id,
            "RESPONSE-DATA-FORMAT": "JSON",
            "keywords": keyword,
            "itemFilter(0).name": "SoldItemsOnly",
            "itemFilter(0).value": "true",
            "paginationInput.entriesPerPage": str(limit),
            "sortOrder": "EndTimeSoonest",
            "globalId": "EBAY-GB",
        }
        resp = requests.get(self.FINDING_URL, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        items = (data
                 .get("findCompletedItemsResponse", [{}])[0]
                 .get("searchResult", [{}])[0]
                 .get("item", []))

        results = []
        for item in items[:limit]:
            try:
                price = float(
                    item["sellingStatus"][0]["currentPrice"][0]["__value__"]
                )
                end_time_raw = item["listingInfo"][0]["endTime"][0]
                # e.g. "2024-03-15T14:22:00.000Z" → "2024-03-15 14:22"
                end_time = end_time_raw[:16].replace("T", " ")
                title = item["title"][0]
                url = item["viewItemURL"][0]
            except (KeyError, IndexError, ValueError):
                continue

            if price <= 0:
                continue
            results.append({
                "title": title[:70] + ("…" if len(title) > 70 else ""),
                "price": price,
                "date": end_time,
                "url": url,
            })
        return results

    def _demo_sold_history(self, keyword, limit=5):
        kw = keyword.lower()
        base_price = 180
        base_title = "Item on eBay UK"

        for key, (price, title) in self._SOLD_BASE.items():
            if any(part in kw for part in key.split()):
                base_price = price
                base_title = title
                break

        now = datetime.now(timezone.utc)
        results = []
        # Spread sales across the last ~35 days, most recent first
        day_offsets = sorted(
            [random.randint(1, 35) for _ in range(limit)]
        )
        for i, days_ago in enumerate(day_offsets):
            sale_dt = now - timedelta(days=days_ago,
                                      hours=random.randint(0, 23),
                                      minutes=random.randint(0, 59))
            variation = random.uniform(-0.06, 0.09)
            sale_price = round(base_price * (1 + variation), 2)
            results.append({
                "title": base_title,
                "price": sale_price,
                "date": sale_dt.strftime("%Y-%m-%d %H:%M"),
                "url": f"https://www.ebay.co.uk/itm/sold-demo-{i + 1}",
            })
        # Return most-recent first
        results.sort(key=lambda x: x["date"], reverse=True)
        return results
