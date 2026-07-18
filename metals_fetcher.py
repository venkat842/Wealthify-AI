import os
import sqlite3
import requests
from dotenv import load_dotenv

# Ensure environment variables are loaded
load_dotenv()

# Configuration
DB_FILE = 'wealthify.db'

def get_db_connection():
    """Returns a connection to the SQLite database."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row  # Returns rows as dictionary-like objects
    return conn

def db_init():
    """Initializes the SQLite database and creates the metal_prices and plans tables if not exists."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS metal_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            metal TEXT NOT NULL,
            price REAL NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            income REAL NOT NULL,
            goal TEXT NOT NULL,
            duration TEXT NOT NULL,
            investments TEXT NOT NULL,
            email TEXT,
            telegram_username TEXT,
            ai_response TEXT NOT NULL,
            price_data TEXT
        )
    ''')
    # Gracefully add price_data column to plans table if it already exists from a previous step
    try:
        cursor.execute("ALTER TABLE plans ADD COLUMN price_data TEXT")
    except sqlite3.OperationalError:
        # Column already exists
        pass
    conn.commit()

    # --- FALLBACK SEED DATA FOR DEMO PURPOSES WHEN LIVE HISTORY IS INSUFFICIENT ---
    cursor.execute("SELECT COUNT(*) FROM metal_prices")
    count = cursor.fetchone()[0]
    if count < 5:
        print("[DB] History count is low ({} entries). Seeding realistic fallback historical data...".format(count))
        # Default current baseline prices if API keys aren't configured yet
        gold_base = 139013.35
        silver_base = 175730.52
        
        # Try to get live baseline prices from API or latest entry first if possible, to keep variations accurate
        cursor.execute("SELECT price FROM metal_prices WHERE metal = 'Gold' ORDER BY id DESC LIMIT 1")
        last_gold = cursor.fetchone()
        if last_gold:
            gold_base = last_gold[0]
            
        cursor.execute("SELECT price FROM metal_prices WHERE metal = 'Silver' ORDER BY id DESC LIMIT 1")
        last_silver = cursor.fetchone()
        if last_silver:
            silver_base = last_silver[0]
            
        import random
        from datetime import datetime, timedelta
        
        # Seed 15 days of historical data
        for i in range(15, 0, -1):
            past_date = datetime.now() - timedelta(days=i)
            # SQLite format: YYYY-MM-DD HH:MM:SS
            past_date_str = past_date.strftime('%Y-%m-%d %H:%M:%S')
            
            # Vary prices randomly between -1% and +1%
            gold_var = gold_base * (1 + random.uniform(-0.01, 0.01))
            silver_var = silver_base * (1 + random.uniform(-0.01, 0.01))
            
            cursor.execute(
                "INSERT INTO metal_prices (timestamp, metal, price) VALUES (?, ?, ?)",
                (past_date_str, "Gold", round(gold_var, 2))
            )
            cursor.execute(
                "INSERT INTO metal_prices (timestamp, metal, price) VALUES (?, ?, ?)",
                (past_date_str, "Silver", round(silver_var, 2))
            )
        conn.commit()
        print("[DB] Successfully seeded 15 days of realistic fallback metal prices.")
    # -----------------------------------------------------------------------------

    conn.close()
    print("[DB] SQLite database initialized with metal_prices and plans tables.")

def send_email_via_brevo(recipient_email, subject, body_html):
    """
    Sends email alerts using Brevo's SMTP API v3.
    Requires BREVO_API_KEY environment variable.
    """
    api_key = os.environ.get('BREVO_API_KEY')
    if not api_key:
        print("[Mailer] Error: BREVO_API_KEY is not configured in .env.")
        return False
        
    url = "https://api.brevo.com/v3/smtp/email"
    headers = {
        "api-key": api_key,
        "Content-Type": "application/json"
    }
    payload = {
        "sender": {"name": "WealthifyAI Alerts", "email": "alerts@wealthifyai.local"},
        "to": [{"email": recipient_email}],
        "subject": subject,
        "htmlContent": body_html
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        if response.status_code in [200, 201, 202]:
            print(f"[Mailer] Email alert sent successfully to {recipient_email}.")
            return True
        else:
            print(f"[Mailer] Failed to send email alert. Status code: {response.status_code}, Response: {response.text}")
            return False
    except Exception as e:
        print(f"[Mailer] Exception sending email alert: {str(e)}")
        return False

def send_telegram_alert(message):
    """
    Sends messaging alerts using the Telegram Bot API.
    Requires TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in environment.
    """
    bot_token = os.environ.get('TELEGRAM_BOT_TOKEN')
    chat_id = os.environ.get('TELEGRAM_CHAT_ID')
    
    if not bot_token or not chat_id:
        print("[Telegram] Warning: TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not configured in .env.")
        return False
        
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML"
    }
    
    try:
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            print("[Telegram] Alert sent successfully.")
            return True
        else:
            print(f"[Telegram] Failed to send alert. Status code: {response.status_code}, Response: {response.text}")
            return False
    except Exception as e:
        print(f"[Telegram] Exception sending alert: {str(e)}")
        return False

def fetch_prices_from_metalpriceapi():
    """
    Fetches the latest Gold (XAU) and Silver (XAG) rates from MetalpriceAPI.
    Calculates actual value per ounce (1 / rate) in USD, saves them to the DB,
    and returns the fetched values.
    """
    api_key = os.environ.get('METALPRICEAPI_KEY')
    if not api_key:
        print("[Fetcher] Error: METALPRICEAPI_KEY is not configured in .env.")
        return None
        
    url = f"https://api.metalpriceapi.com/v1/latest?api_key={api_key}&base=USD&currencies=XAU,XAG,INR"
    
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            print(f"[Fetcher] Error: API returned status code {response.status_code}.")
            print(f"[Fetcher] Response content: {response.text}")
            return None
            
        data = response.json()
        if not data.get('success'):
            print(f"[Fetcher] Error: API returned success=False.")
            print(f"[Fetcher] Full Error Details: {data.get('error')}")
            return None
            
        rates = data.get('rates', {})
        
        # 1. Print raw API rates
        usd_to_inr = rates.get('INR')
        usd_per_oz_gold = rates.get('USDXAU')
        usd_per_oz_silver = rates.get('USDXAG')
        
        print("[Fetcher] Raw API response values:")
        print(f"  rates['INR'] (USD to INR rate): {usd_to_inr}")
        print(f"  rates['USDXAU'] (USD per oz gold): {usd_per_oz_gold}")
        print(f"  rates['USDXAG'] (USD per oz silver): {usd_per_oz_silver}")
        
        # Check decimal rate inverting as fallback
        if not usd_per_oz_gold and rates.get('XAU'):
            xau_val = rates.get('XAU')
            if xau_val < 1.0:
                usd_per_oz_gold = 1.0 / xau_val
                print(f"  Inverted XAU rate {xau_val} -> {usd_per_oz_gold} USD/oz")
            else:
                usd_per_oz_gold = xau_val

        if not usd_per_oz_silver and rates.get('XAG'):
            xag_val = rates.get('XAG')
            if xag_val < 1.0:
                usd_per_oz_silver = 1.0 / xag_val
                print(f"  Inverted XAG rate {xag_val} -> {usd_per_oz_silver} USD/oz")
            else:
                usd_per_oz_silver = xag_val
                
        if not usd_to_inr:
            print("[Fetcher] Error: INR rate not found in API response.")
            return None
        if not usd_per_oz_gold or not usd_per_oz_silver:
            print("[Fetcher] Error: Gold or Silver rates not found in API response.")
            return None
            
        # 2. Print each step of the calculation
        GRAMS_PER_TROY_OUNCE = 31.1035
        INDIA_LOADING_FACTOR_GOLD = 1.1235
        INDIA_LOADING_FACTOR_SILVER = 1.02
        
        # Gold (₹ per 10 grams)
        gold_price_per_gram_usd = usd_per_oz_gold / GRAMS_PER_TROY_OUNCE
        gold_price_per_gram_inr = gold_price_per_gram_usd * usd_to_inr
        gold_price = round(gold_price_per_gram_inr * INDIA_LOADING_FACTOR_GOLD * 10, 2)
        
        print("[Fetcher] Gold pricing calculation details:")
        print(f"  price_per_gram_usd = {usd_per_oz_gold} / {GRAMS_PER_TROY_OUNCE} = {gold_price_per_gram_usd:.4f} USD")
        print(f"  price_per_gram_inr = {gold_price_per_gram_usd:.4f} * {usd_to_inr} = {gold_price_per_gram_inr:.2f} INR")
        print(f"  final_price (per 10g) = {gold_price_per_gram_inr:.2f} * {INDIA_LOADING_FACTOR_GOLD} * 10 = ₹{gold_price:,.2f}")
        
        # Silver (₹ per 1 kg)
        silver_price_per_gram_usd = usd_per_oz_silver / GRAMS_PER_TROY_OUNCE
        silver_price_per_gram_inr = silver_price_per_gram_usd * usd_to_inr
        silver_price = round(silver_price_per_gram_inr * INDIA_LOADING_FACTOR_SILVER * 1000, 2)
        
        print("[Fetcher] Silver pricing calculation details:")
        print(f"  price_per_gram_usd = {usd_per_oz_silver} / {GRAMS_PER_TROY_OUNCE} = {silver_price_per_gram_usd:.4f} USD")
        print(f"  price_per_gram_inr = {silver_price_per_gram_usd:.4f} * {usd_to_inr} = {silver_price_per_gram_inr:.2f} INR")
        print(f"  final_price (per kg) = {silver_price_per_gram_inr:.2f} * {INDIA_LOADING_FACTOR_SILVER} * 1000 = ₹{silver_price:,.2f}")
        
        # Save to database
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("INSERT INTO metal_prices (metal, price) VALUES (?, ?)", ("Gold", gold_price))
        cursor.execute("INSERT INTO metal_prices (metal, price) VALUES (?, ?)", ("Silver", silver_price))
        
        conn.commit()
        conn.close()
        
        print(f"[Fetcher] Successfully saved live Indian prices: Gold = ₹{gold_price}/10g, Silver = ₹{silver_price}/kg.")
        return {"Gold": gold_price, "Silver": silver_price}
        
    except Exception as e:
        print(f"[Fetcher] Exception fetching metal prices: {str(e)}")
        return None

def get_recent_history(limit=10):
    """
    Retrieves recent historical records from the metal_prices table.
    Returns a list of dictionary items representing timestamps, metal, and price.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT timestamp, metal, price 
        FROM metal_prices 
        ORDER BY id DESC 
        LIMIT ?
    ''', (limit,))
    rows = cursor.fetchall()
    conn.close()
    
    return [dict(row) for row in rows]

def get_gold_silver_summary():
    """
    Generates a summary of latest prices and calculated trends.
    Compares the most recent records with the previous records to determine the trend ("up", "down", "stable").
    Returns a dictionary structure containing price and trend information for Gold and Silver.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    summary = {}
    
    for metal in ["Gold", "Silver"]:
        # Query the latest two entries for this metal
        cursor.execute('''
            SELECT price 
            FROM metal_prices 
            WHERE metal = ? 
            ORDER BY id DESC 
            LIMIT 2
        ''', (metal,))
        rows = cursor.fetchall()
        
        if not rows:
            # Fallback values if no DB entries exist
            summary[metal] = {"price": 0.0, "trend": "stable"}
            continue
            
        latest_price = rows[0]['price']
        
        if len(rows) < 2:
            trend = "stable"
        else:
            previous_price = rows[1]['price']
            if latest_price > previous_price:
                trend = "up"
            elif latest_price < previous_price:
                trend = "down"
            else:
                trend = "stable"
                
        summary[metal] = {
            "price": latest_price,
            "trend": trend
        }
        
    conn.close()
    return summary

def get_metal_history(metal, limit=15):
    """
    Fetches the historical database records for a specific metal (Gold/Silver).
    Returns a list of dicts: [{'date': 'DateStr', 'price': FloatPrice}, ...]
    sorted in chronological order (oldest first).
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            SELECT timestamp, price 
            FROM metal_prices 
            WHERE metal = ? 
            ORDER BY id DESC 
            LIMIT ?
        ''', (metal, limit))
        rows = cursor.fetchall()
        # Sort oldest first (chronological) for Chart.js
        formatted = []
        for row in reversed(rows):
            # Parse timestamp to a simpler display format, e.g. "YYYY-MM-DD HH:MM"
            raw_time = row['timestamp'] # E.g. "2026-07-16 14:45:00"
            display_time = raw_time.split(' ')[0] if ' ' in raw_time else raw_time
            formatted.append({
                "date": display_time,
                "price": row['price']
            })
        return formatted
    except Exception as e:
        print(f"[Fetcher] Metal history lookup failed for {metal}: {str(e)}")
        return []
    finally:
        conn.close()
