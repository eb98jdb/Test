import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'price_monitor.db')


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                amazon_search TEXT NOT NULL,
                ebay_search TEXT NOT NULL,
                active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS price_checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                platform TEXT NOT NULL,
                price REAL NOT NULL,
                title TEXT,
                url TEXT,
                condition TEXT DEFAULT 'New',
                checked_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (product_id) REFERENCES products(id)
            );

            CREATE TABLE IF NOT EXISTS opportunities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                buy_platform TEXT NOT NULL,
                sell_platform TEXT NOT NULL,
                buy_price REAL NOT NULL,
                sell_price REAL NOT NULL,
                buy_url TEXT,
                sell_url TEXT,
                estimated_profit REAL NOT NULL,
                profit_margin REAL NOT NULL,
                buy_title TEXT,
                sell_title TEXT,
                detected_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (product_id) REFERENCES products(id)
            );
        """)

        # Seed demo products if none exist
        count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if count == 0:
            _seed_demo_products(conn)


def _seed_demo_products(conn):
    demo_products = [
        ("Sony WH-1000XM5 Headphones", "Sony WH-1000XM5", "Sony WH-1000XM5 headphones"),
        ("Apple AirPods Pro 2nd Gen", "AirPods Pro 2nd generation", "Apple AirPods Pro 2"),
        ("Nintendo Switch OLED", "Nintendo Switch OLED", "Nintendo Switch OLED console"),
        ("Samsung 65\" 4K QLED TV", "Samsung 65 inch QLED 4K TV", "Samsung QLED 65 4K television"),
        ("NVIDIA RTX 4070 GPU", "NVIDIA GeForce RTX 4070", "RTX 4070 graphics card"),
        ("iPad Air 5th Generation", "iPad Air 5th generation", "Apple iPad Air 5th gen"),
    ]
    for name, amazon_search, ebay_search in demo_products:
        conn.execute(
            "INSERT INTO products (name, amazon_search, ebay_search) VALUES (?, ?, ?)",
            (name, amazon_search, ebay_search)
        )


# --- Products ---

def get_all_products():
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT p.*,
                   (SELECT checked_at FROM price_checks
                    WHERE product_id = p.id ORDER BY checked_at DESC LIMIT 1) AS last_checked
            FROM products p
            ORDER BY p.created_at DESC
        """).fetchall()
        return [dict(r) for r in rows]


def get_active_products():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM products WHERE active = 1"
        ).fetchall()
        return [dict(r) for r in rows]


def get_product_by_id(product_id):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM products WHERE id = ?", (product_id,)
        ).fetchone()
        return dict(row) if row else None


def add_product(name, amazon_search, ebay_search):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO products (name, amazon_search, ebay_search) VALUES (?, ?, ?)",
            (name, amazon_search, ebay_search)
        )


def delete_product(product_id):
    with get_conn() as conn:
        conn.execute("DELETE FROM opportunities WHERE product_id = ?", (product_id,))
        conn.execute("DELETE FROM price_checks WHERE product_id = ?", (product_id,))
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))


def toggle_product(product_id):
    with get_conn() as conn:
        conn.execute(
            "UPDATE products SET active = CASE WHEN active = 1 THEN 0 ELSE 1 END WHERE id = ?",
            (product_id,)
        )


# --- Price Checks ---

def add_price_check(product_id, platform, result):
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO price_checks (product_id, platform, price, title, url, condition)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (product_id, platform, result['price'], result.get('title'),
             result.get('url'), result.get('condition', 'New'))
        )


def get_price_history(product_id, limit=100):
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT platform, price, checked_at
            FROM price_checks
            WHERE product_id = ?
            ORDER BY checked_at DESC
            LIMIT ?
        """, (product_id, limit)).fetchall()
        return [dict(r) for r in rows]


# --- Opportunities ---

def add_opportunity(product_id, opp):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO opportunities
                (product_id, buy_platform, sell_platform, buy_price, sell_price,
                 buy_url, sell_url, estimated_profit, profit_margin, buy_title, sell_title)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            product_id,
            opp['buy_platform'], opp['sell_platform'],
            opp['buy_price'], opp['sell_price'],
            opp.get('buy_url'), opp.get('sell_url'),
            opp['estimated_profit'], opp['profit_margin'],
            opp.get('buy_title'), opp.get('sell_title')
        ))


def get_recent_opportunities(limit=50):
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT o.*, p.name AS product_name
            FROM opportunities o
            JOIN products p ON p.id = o.product_id
            ORDER BY o.detected_at DESC
            LIMIT ?
        """, (limit,)).fetchall()
        return [dict(r) for r in rows]


def get_stats():
    with get_conn() as conn:
        total_products = conn.execute("SELECT COUNT(*) FROM products WHERE active = 1").fetchone()[0]
        total_opportunities = conn.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0]

        best = conn.execute(
            "SELECT MAX(estimated_profit) FROM opportunities"
        ).fetchone()[0] or 0.0

        avg_margin = conn.execute(
            "SELECT AVG(profit_margin) FROM opportunities"
        ).fetchone()[0] or 0.0

        recent_24h = conn.execute("""
            SELECT COUNT(*) FROM opportunities
            WHERE detected_at >= datetime('now', '-24 hours')
        """).fetchone()[0]

        return {
            "total_products": total_products,
            "total_opportunities": total_opportunities,
            "best_profit": round(best, 2),
            "avg_margin": round(avg_margin, 2),
            "recent_24h": recent_24h
        }
