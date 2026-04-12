import hashlib
import hmac
import json
import random
import requests
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# Demo Amazon UK prices (GBP) — discounted/sale prices, cheaper than eBay market
# to represent the buy side of the Amazon→eBay arbitrage
DEMO_DATA = {
    "sony wh-1000xm5": [
        {"title": "Sony WH-1000XM5 Industry Leading Noise Cancelling Headphones", "price": 219.00, "condition": "New", "url": "https://www.amazon.co.uk/dp/B09Y2BKPC7", "asin": "B09Y2BKPC7"},
        {"title": "Sony WH1000XM5 Wireless Noise Cancelling Bluetooth Headphones", "price": 229.00, "condition": "New", "url": "https://www.amazon.co.uk/dp/B0B2BKPC7X", "asin": "B0B2BKPC7X"},
    ],
    "airpods pro": [
        {"title": "Apple AirPods Pro (2nd Generation) Wireless Earbuds", "price": 169.00, "condition": "New", "url": "https://www.amazon.co.uk/dp/B0CHWRXH8B", "asin": "B0CHWRXH8B"},
        {"title": "Apple AirPods Pro 2nd Gen with MagSafe Charging Case (USB-C)", "price": 179.00, "condition": "New", "url": "https://www.amazon.co.uk/dp/B0D1XD1ZV3", "asin": "B0D1XD1ZV3"},
    ],
    "nintendo switch oled": [
        {"title": "Nintendo Switch – OLED Model w/ White Joy-Con", "price": 249.99, "condition": "New", "url": "https://www.amazon.co.uk/dp/B098RL6SBJ", "asin": "B098RL6SBJ"},
        {"title": "Nintendo Switch OLED Model - Neon Blue & Red", "price": 254.99, "condition": "New", "url": "https://www.amazon.co.uk/dp/B098RLW4BH", "asin": "B098RLW4BH"},
    ],
    "samsung qled 65": [
        {"title": "SAMSUNG 65-Inch Class QLED 4K Q70C Series TV", "price": 699.00, "condition": "New", "url": "https://www.amazon.co.uk/dp/B0BV4BMMG2", "asin": "B0BV4BMMG2"},
        {"title": "SAMSUNG 65-Inch Neo QLED 4K QN90C Smart TV", "price": 749.00, "condition": "New", "url": "https://www.amazon.co.uk/dp/B0C2JB5Q8G", "asin": "B0C2JB5Q8G"},
    ],
    "rtx 4070": [
        {"title": "ASUS Dual GeForce RTX 4070 OC Edition 12GB GDDR6X", "price": 389.99, "condition": "New", "url": "https://www.amazon.co.uk/dp/B0BX3LMQMQ", "asin": "B0BX3LMQMQ"},
        {"title": "MSI Gaming GeForce RTX 4070 12GB GDDR6X Ventus 2X OC", "price": 379.99, "condition": "New", "url": "https://www.amazon.co.uk/dp/B0BXGN5GMD", "asin": "B0BXGN5GMD"},
    ],
    "ipad air": [
        {"title": "Apple iPad Air (5th Generation): Wi-Fi, 64GB - Space Grey", "price": 389.00, "condition": "New", "url": "https://www.amazon.co.uk/dp/B09V3GFT5G", "asin": "B09V3GFT5G"},
        {"title": "Apple iPad Air 5th Gen, 256GB, Blue, Wi-Fi", "price": 519.00, "condition": "New", "url": "https://www.amazon.co.uk/dp/B09V3JJT5D", "asin": "B09V3JJT5D"},
    ],
}

DEFAULT_DEMO = [
    {"title": "Product on Amazon UK (Demo)", "price": round(random.uniform(50, 500), 2), "condition": "New", "url": "https://www.amazon.co.uk/dp/DEMO", "asin": "DEMO"},
]

ENDPOINTS = {
    "US": ("webservices.amazon.com", "us-east-1"),
    "UK": ("webservices.amazon.co.uk", "eu-west-1"),
    "DE": ("webservices.amazon.de", "eu-west-1"),
    "CA": ("webservices.amazon.ca", "us-east-1"),
    "JP": ("webservices.amazon.co.jp", "us-west-2"),
    "AU": ("webservices.amazon.com.au", "us-west-2"),
}


def _sign(key, msg):
    return hmac.new(key, msg.encode('utf-8'), hashlib.sha256).digest()


def _get_signature_key(key, date_stamp, region, service):
    k_date = _sign(('AWS4' + key).encode('utf-8'), date_stamp)
    k_region = _sign(k_date, region)
    k_service = _sign(k_region, service)
    return _sign(k_service, 'aws4_request')


class AmazonFetcher:
    SERVICE = "ProductAdvertisingAPI"
    PATH = "/paapi5/searchitems"

    def __init__(self, config):
        self.access_key = config.get('amazon_access_key', '')
        self.secret_key = config.get('amazon_secret_key', '')
        self.associate_tag = config.get('amazon_associate_tag', '')
        self.country = config.get('amazon_country', 'US')
        self.demo_mode = config.get('demo_mode', True)

    def search(self, keyword, limit=5):
        if self.demo_mode or not self.access_key:
            return self._demo_search(keyword, limit)
        try:
            return self._api_search(keyword, limit)
        except Exception as e:
            logger.error(f"Amazon API error: {e}. Falling back to demo data.")
            return self._demo_search(keyword, limit)

    def _api_search(self, keyword, limit):
        host, region = ENDPOINTS.get(self.country, ENDPOINTS['US'])
        endpoint = f"https://{host}{self.PATH}"

        payload = {
            "Keywords": keyword,
            "Resources": [
                "ItemInfo.Title",
                "Offers.Listings.Price",
                "Offers.Listings.Condition",
                "ItemInfo.Features",
            ],
            "SearchIndex": "All",
            "ItemCount": limit,
            "PartnerTag": self.associate_tag,
            "PartnerType": "Associates",
            "Marketplace": f"www.amazon.{'com' if self.country == 'US' else self.country.lower()}",
        }

        payload_str = json.dumps(payload)
        now = datetime.now(timezone.utc)
        amz_date = now.strftime('%Y%m%dT%H%M%SZ')
        date_stamp = now.strftime('%Y%m%d')

        canonical_headers = (
            f"content-encoding:amz-1.0\n"
            f"content-type:application/json; charset=utf-8\n"
            f"host:{host}\n"
            f"x-amz-date:{amz_date}\n"
            f"x-amz-target:com.amazon.paapi5.v1.ProductAdvertisingAPIv1.SearchItems\n"
        )
        signed_headers = "content-encoding;content-type;host;x-amz-date;x-amz-target"
        payload_hash = hashlib.sha256(payload_str.encode('utf-8')).hexdigest()

        canonical_request = "\n".join([
            "POST", self.PATH, "",
            canonical_headers, signed_headers, payload_hash
        ])

        credential_scope = f"{date_stamp}/{region}/{self.SERVICE}/aws4_request"
        string_to_sign = "\n".join([
            "AWS4-HMAC-SHA256", amz_date, credential_scope,
            hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()
        ])

        signing_key = _get_signature_key(self.secret_key, date_stamp, region, self.SERVICE)
        signature = hmac.new(signing_key, string_to_sign.encode('utf-8'), hashlib.sha256).hexdigest()

        authorization = (
            f"AWS4-HMAC-SHA256 Credential={self.access_key}/{credential_scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}"
        )

        headers = {
            "content-encoding": "amz-1.0",
            "content-type": "application/json; charset=utf-8",
            "host": host,
            "x-amz-date": amz_date,
            "x-amz-target": "com.amazon.paapi5.v1.ProductAdvertisingAPIv1.SearchItems",
            "Authorization": authorization,
        }

        resp = requests.post(endpoint, data=payload_str, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        results = []
        for item in data.get('SearchResult', {}).get('Items', []):
            asin = item.get('ASIN', '')
            title = item.get('ItemInfo', {}).get('Title', {}).get('DisplayValue', '')
            detail_url = item.get('DetailPageURL', f"https://www.amazon.com/dp/{asin}")

            listings = item.get('Offers', {}).get('Listings', [])
            if not listings:
                continue
            price = listings[0].get('Price', {}).get('Amount', 0)
            condition = listings[0].get('Condition', {}).get('Value', 'New')

            if price <= 0:
                continue
            results.append({
                'title': title,
                'price': float(price),
                'url': detail_url,
                'condition': condition,
                'asin': asin,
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

        out = []
        for item in results[:limit]:
            variation = random.uniform(-0.02, 0.02)
            out.append({
                'title': item['title'],
                'price': round(item['price'] * (1 + variation), 2),
                'url': item['url'],
                'condition': item['condition'],
                'asin': item.get('asin', ''),
            })
        return out
