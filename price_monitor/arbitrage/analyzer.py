import logging

logger = logging.getLogger(__name__)


class ArbitrageAnalyzer:
    """
    Identifies arbitrage opportunities by buying on Amazon and selling on eBay UK.

    Fee assumptions (configurable):
        eBay seller fee:   12.8% final value fee + £0.30 per order
        Shipping estimate: configurable flat cost (default £4.00 each way)
    """

    def __init__(self, config):
        self.ebay_fee_pct = config.get('ebay_seller_fee_pct', 12.8) / 100
        self.ebay_fixed_fee = 0.30
        self.shipping = config.get('shipping_cost_estimate', 4.0)
        self.min_margin = config.get('min_profit_margin', 10.0)
        self.min_profit = config.get('min_profit_amount', 4.0)

    def find_opportunities(self, product_id, ebay_results, amazon_results):
        if not ebay_results or not amazon_results:
            return []

        # Buy the cheapest Amazon listing, sell against the highest eBay price
        cheapest_amazon = min(amazon_results, key=lambda x: x['price'])
        highest_ebay = max(ebay_results, key=lambda x: x['price'])

        opp = self._evaluate(
            buy_item=cheapest_amazon,
            sell_item=highest_ebay,
        )
        return [opp] if opp else []

    def _evaluate(self, buy_item, sell_item):
        buy_price = buy_item['price']
        sell_price = sell_item['price']

        # profit = eBay sale net − Amazon purchase cost − shipping both ways
        profit = (sell_price * (1 - self.ebay_fee_pct)) - self.ebay_fixed_fee - buy_price - (2 * self.shipping)

        if profit <= 0:
            return None

        margin = (profit / buy_price) * 100

        if profit < self.min_profit or margin < self.min_margin:
            return None

        return {
            'buy_platform': 'amazon',
            'sell_platform': 'ebay',
            'buy_price': buy_price,
            'sell_price': sell_price,
            'buy_url': buy_item.get('url'),
            'sell_url': sell_item.get('url'),
            'estimated_profit': round(profit, 2),
            'profit_margin': round(margin, 2),
            'buy_title': buy_item.get('title'),
            'sell_title': sell_item.get('title'),
        }

    @staticmethod
    def format_opportunity_summary(opp):
        return (
            f"Buy on AMAZON @ £{opp['buy_price']:.2f} → "
            f"Sell on EBAY @ £{opp['sell_price']:.2f} | "
            f"Profit: £{opp['estimated_profit']:.2f} ({opp['profit_margin']:.1f}%)"
        )
