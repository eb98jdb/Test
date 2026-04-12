import logging
import os

from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask, flash, jsonify, redirect, render_template, request, url_for

import config as cfg
import database.db as db
from arbitrage.analyzer import ArbitrageAnalyzer
from fetchers.amazon_api import AmazonFetcher
from fetchers.ebay_api import EbayFetcher

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.urandom(24)

scheduler = BackgroundScheduler(daemon=True)


# ---------------------------------------------------------------------------
# Background price-check job
# ---------------------------------------------------------------------------

def check_all_products():
    """Fetch prices for every active product and detect arbitrage opportunities."""
    conf = cfg.load_config()
    ebay = EbayFetcher(conf)
    amazon = AmazonFetcher(conf)
    analyzer = ArbitrageAnalyzer(conf)

    products = db.get_active_products()
    logger.info(f"Starting price check for {len(products)} products …")

    for product in products:
        try:
            ebay_results = ebay.search(product['ebay_search'])
            amazon_results = amazon.search(product['amazon_search'])

            for result in ebay_results:
                db.add_price_check(product['id'], 'ebay', result)
            for result in amazon_results:
                db.add_price_check(product['id'], 'amazon', result)

            opportunities = analyzer.find_opportunities(
                product['id'], ebay_results, amazon_results
            )
            for opp in opportunities:
                db.add_opportunity(product['id'], opp)
                logger.info(
                    f"  [{product['name']}] {ArbitrageAnalyzer.format_opportunity_summary(opp)}"
                )

        except Exception as exc:
            logger.error(f"Error checking '{product['name']}': {exc}", exc_info=True)

    logger.info("Price check complete.")


# ---------------------------------------------------------------------------
# Routes — Pages
# ---------------------------------------------------------------------------

@app.route('/')
def dashboard():
    opportunities = db.get_recent_opportunities(limit=50)
    stats = db.get_stats()
    conf = cfg.load_config()
    return render_template('dashboard.html', opportunities=opportunities,
                           stats=stats, config=conf)


@app.route('/products')
def products():
    products_list = db.get_all_products()
    return render_template('products.html', products=products_list)


@app.route('/products/add', methods=['POST'])
def add_product():
    name = request.form.get('name', '').strip()
    amazon_search = request.form.get('amazon_search', '').strip()
    ebay_search = request.form.get('ebay_search', '').strip()

    if not name or not amazon_search or not ebay_search:
        flash('All three fields are required.', 'danger')
        return redirect(url_for('products'))

    db.add_product(name, amazon_search, ebay_search)
    flash(f'Product "{name}" added. Run a check to see prices.', 'success')
    return redirect(url_for('products'))


@app.route('/products/delete/<int:product_id>', methods=['POST'])
def delete_product(product_id):
    db.delete_product(product_id)
    flash('Product removed.', 'success')
    return redirect(url_for('products'))


@app.route('/products/toggle/<int:product_id>', methods=['POST'])
def toggle_product(product_id):
    db.toggle_product(product_id)
    return redirect(url_for('products'))


@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if request.method == 'POST':
        new_conf = {
            'ebay_app_id': request.form.get('ebay_app_id', '').strip(),
            'ebay_cert_id': request.form.get('ebay_cert_id', '').strip(),
            'amazon_access_key': request.form.get('amazon_access_key', '').strip(),
            'amazon_secret_key': request.form.get('amazon_secret_key', '').strip(),
            'amazon_associate_tag': request.form.get('amazon_associate_tag', '').strip(),
            'amazon_country': request.form.get('amazon_country', 'US'),
            'check_interval_minutes': int(request.form.get('check_interval_minutes', 30)),
            'min_profit_margin': float(request.form.get('min_profit_margin', 10.0)),
            'min_profit_amount': float(request.form.get('min_profit_amount', 5.0)),
            'ebay_seller_fee_pct': float(request.form.get('ebay_seller_fee_pct', 13.25)),
            'amazon_seller_fee_pct': float(request.form.get('amazon_seller_fee_pct', 15.0)),
            'shipping_cost_estimate': float(request.form.get('shipping_cost_estimate', 5.0)),
            'demo_mode': 'demo_mode' in request.form,
        }
        cfg.save_config(new_conf)

        # Reschedule background job with new interval
        if scheduler.get_job('price_check'):
            scheduler.reschedule_job(
                'price_check',
                trigger='interval',
                minutes=new_conf['check_interval_minutes']
            )

        flash('Settings saved successfully.', 'success')
        return redirect(url_for('settings'))

    conf = cfg.load_config()
    return render_template('settings.html', config=conf)


# ---------------------------------------------------------------------------
# Routes — JSON API
# ---------------------------------------------------------------------------

@app.route('/api/check-now', methods=['POST'])
def api_check_now():
    try:
        check_all_products()
        return jsonify({'success': True, 'message': 'Price check completed.'})
    except Exception as exc:
        return jsonify({'success': False, 'message': str(exc)}), 500


@app.route('/api/opportunities')
def api_opportunities():
    return jsonify(db.get_recent_opportunities(limit=100))


@app.route('/api/price-history/<int:product_id>')
def api_price_history(product_id):
    return jsonify(db.get_price_history(product_id))


@app.route('/api/ebay-sold-history/<int:product_id>')
def api_ebay_sold_history(product_id):
    product = db.get_product_by_id(product_id)
    if not product:
        return jsonify({'error': 'Product not found'}), 404
    conf = cfg.load_config()
    ebay = EbayFetcher(conf)
    history = ebay.get_sold_history(product['ebay_search'])
    return jsonify(history)


@app.route('/api/stats')
def api_stats():
    return jsonify(db.get_stats())


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    db.init_db()

    conf = cfg.load_config()
    scheduler.add_job(
        check_all_products,
        trigger='interval',
        minutes=conf['check_interval_minutes'],
        id='price_check',
        replace_existing=True,
    )
    scheduler.start()

    # Run an initial check on startup
    import threading
    threading.Thread(target=check_all_products, daemon=True).start()

    print()
    print("=" * 60)
    print("  Price Monitor — Amazon/eBay Arbitrage Detection")
    print("=" * 60)
    print(f"  Open: http://localhost:5000")
    print(f"  Demo mode: {'ON  (no API keys needed)' if conf.get('demo_mode') else 'OFF (live APIs)'}")
    print(f"  Auto-check every: {conf['check_interval_minutes']} minutes")
    print()
    print("  Press Ctrl+C to stop.")
    print("=" * 60)
    print()

    try:
        app.run(debug=False, host='127.0.0.1', port=5000)
    finally:
        scheduler.shutdown()
