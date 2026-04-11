import logging

logger = logging.getLogger(__name__)


class ArbitrageAnalyzer:
    """
    Compares prices between Amazon and eBay and identifies
    profitable arbitrage opportunities after accounting for fees.

    Fee assumptions (configurable):
        eBay seller fee:    13.25% final value fee + $0.30 per order
        Amazon seller fee:  15% referral fee
        Shipping estimate:  configurable flat cost (default $5.00)
    """

    def __init__(self, config):
        self.ebay_fee_pct = config.get('ebay_seller_fee_pct', 13.25) / 100
        self.amazon_fee_pct = config.get('amazon_seller_fee_pct', 15.0) / 100
        self.ebay_fixed_fee = 0.30
        self.shipping = config.get('shipping_cost_estimate', 5.0)
        self.min_margin = config.get('min_profit_margin', 10.0)
        self.min_profit = config.get('min_profit_amount', 5.0)

    def find_opportunities(self, product_id, ebay_results, amazon_results):
        opportunities = []

        if not ebay_results or not amazon_results:
            return opportunities

        # Use the cheapest available price on each platform
        cheapest_ebay = min(ebay_results, key=lambda x: x['price'])
        cheapest_amazon = min(amazon_results, key=lambda x: x['price'])

        # Scenario 1: Buy on eBay, sell on Amazon
        opp = self._evaluate(
            buy_item=cheapest_ebay,
            sell_item=cheapest_amazon,
            buy_platform='ebay',
            sell_platform='amazon',
            sell_fee_pct=self.amazon_fee_pct,
            sell_fixed_fee=0.0,
        )
        if opp:
            opportunities.append(opp)

        # Scenario 2: Buy on Amazon, sell on eBay
        opp = self._evaluate(
            buy_item=cheapest_amazon,
            sell_item=cheapest_ebay,
            buy_platform='amazon',
            sell_platform='ebay',
            sell_fee_pct=self.ebay_fee_pct,
            sell_fixed_fee=self.ebay_fixed_fee,
        )
        if opp:
            opportunities.append(opp)

        return opportunities

    def _evaluate(self, buy_item, sell_item, buy_platform, sell_platform,
                  sell_fee_pct, sell_fixed_fee):
        buy_price = buy_item['price']
        sell_price = sell_item['price']

        # Total cost: purchase price + inbound shipping
        total_cost = buy_price + self.shipping

        # Net revenue after platform selling fees and outbound shipping
        net_revenue = sell_price * (1 - sell_fee_pct) - sell_fixed_fee - self.shipping

        profit = net_revenue - buy_price  # shipping already in both directions above
        # Simpler: profit = sell_price*(1-fee) - fixed_fee - buy_price - (2 * shipping)
        profit = (sell_price * (1 - sell_fee_pct)) - sell_fixed_fee - buy_price - (2 * self.shipping)

        if profit <= 0:
            return None

        margin = (profit / buy_price) * 100

        if profit < self.min_profit or margin < self.min_margin:
            return None

        return {
            'buy_platform': buy_platform,
            'sell_platform': sell_platform,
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
            f"Buy on {opp['buy_platform'].upper()} @ ${opp['buy_price']:.2f} → "
            f"Sell on {opp['sell_platform'].upper()} @ ${opp['sell_price']:.2f} | "
            f"Profit: ${opp['estimated_profit']:.2f} ({opp['profit_margin']:.1f}%)"
        )
