import os
import requests
import sqlite3
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Ensure environment variables are loaded
load_dotenv()

DB_FILE = 'wealthify.db'

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_cache_table():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS cached_stocks (
                symbol TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                price REAL NOT NULL,
                trend TEXT,
                price_change_percent TEXT,
                currency TEXT,
                last_updated DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[StockFetcher] Error initializing cache table: {str(e)}")

def get_stock_data_via_serpapi(symbol):
    """
    Fallback method to fetch stock price from SerpAPI's Google Finance engine.
    Requires SERPAPI_KEY in the environment.
    Note: For Google Finance, tickers should include exchange suffix (e.g. SBIN:NSE, AAPL:NASDAQ).
    """
    api_key = os.environ.get('SERPAPI_KEY')
    if not api_key:
        err_msg = "SERPAPI_KEY is not configured in .env."
        print(f"[StockFetcher] Error: {err_msg}")
        return {"error": err_msg}
        
    url = "https://serpapi.com/search.json"
    params = {
        "engine": "google_finance",
        "q": symbol,
        "api_key": api_key
    }
    
    try:
        print(f"[StockFetcher] Fetching '{symbol}' via SerpAPI Google Finance...")
        response = requests.get(url, params=params, timeout=10)
        if response.status_code != 200:
            err_msg = f"SerpAPI returned status code {response.status_code}: {response.text}"
            print(f"[StockFetcher] {err_msg}")
            return {"error": err_msg}
            
        data = response.json()
        summary = data.get("summary", {})
        if not summary:
            err_msg = f"No summary data found for ticker '{symbol}' in SerpAPI response. Please ensure ticker has correct exchange suffix (e.g. AAPL:NASDAQ)."
            print(f"[StockFetcher] {err_msg}")
            return {"error": err_msg}
            
        price_str = summary.get("price")
        # Extract numeric float value from string (e.g. "USD330.36" or "INR1,030.8" -> 330.36)
        price = None
        if price_str:
            import re
            try:
                clean_price = re.sub(r'[^\d.]', '', price_str)
                price = float(clean_price)
            except (ValueError, TypeError):
                price = price_str
                
        price_change_percent = summary.get("price_change_percent")
        
        # Determine trend based on price change percentage
        trend = "stable"
        if price_change_percent:
            try:
                pct = float(price_change_percent.replace("%", "").strip())
                if pct > 0:
                    trend = "up"
                elif pct < 0:
                    trend = "down"
            except ValueError:
                pass
                
        result = {
            "name": summary.get("title", symbol),
            "price": price,
            "trend": trend,
            "price_change_percent": price_change_percent,
            "currency": summary.get("currency", "USD"),
            "source": "SerpAPI Google Finance"
        }
        print(f"[StockFetcher] SerpAPI Success: {result['name']} = {result['currency']} {result['price']} ({result['trend']})")
        return result
        
    except Exception as e:
        err_msg = f"Exception calling SerpAPI: {str(e)}"
        print(f"[StockFetcher] {err_msg}")
        return {"error": err_msg}

def get_stock_data(symbol):
    """
    Fetches stock price from SQLite cache (TTL: 15 mins) or queries live API fallback.
    """
    init_cache_table()
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT name, price, trend, price_change_percent, currency, last_updated FROM cached_stocks WHERE symbol = ?",
            (symbol,)
        )
        cached = cursor.fetchone()
        
        if cached:
            last_updated = datetime.strptime(cached['last_updated'], '%Y-%m-%d %H:%M:%S')
            if datetime.now() - last_updated < timedelta(minutes=15):
                conn.close()
                print(f"[StockFetcher] Cache Hit: {symbol} = {cached['currency']} {cached['price']} (Updated {cached['last_updated']})")
                return {
                    "name": cached['name'],
                    "price": cached['price'],
                    "trend": cached['trend'],
                    "price_change_percent": cached['price_change_percent'],
                    "currency": cached['currency'],
                    "source": "SQLite Cache"
                }
        conn.close()
    except Exception as e:
        print(f"[StockFetcher] Cache lookup failed: {str(e)}")

    # Proceed with live fetch
    result = _fetch_live_stock_data(symbol)
    
    # Save successfully fetched result to cache
    if result and "error" not in result:
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO cached_stocks (symbol, name, price, trend, price_change_percent, currency, last_updated) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (symbol, result['name'], result['price'], result['trend'], result['price_change_percent'], result['currency'], datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            )
            conn.commit()
            conn.close()
            print(f"[StockFetcher] Cache Saved for {symbol}")
        except Exception as e:
            print(f"[StockFetcher] Cache write failed: {str(e)}")
            
    return result

def _fetch_live_stock_data(symbol):
    """
    Fetches real-time stock price from NSE India.
    If blocked by Akamai bot defense (403), gracefully falls back to SerpAPI Google Finance.
    """
    print(f"[StockFetcher] Attempting NSE India API check for '{symbol}'...")
    
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
        'Referer': 'https://www.nseindia.com/'
    })
    
    try:
        # Strip the exchange suffix if present for NSE (e.g. SBIN:NSE -> SBIN)
        clean_symbol = symbol.split(":")[0]
        
        # 1. Visit homepage to fetch valid cookies
        homepage_response = session.get('https://www.nseindia.com', timeout=5)
        if homepage_response.status_code != 200:
            print(f"[StockFetcher] NSE homepage call returned code {homepage_response.status_code}.")
            
        # 2. Query quote details endpoint
        api_url = f"https://www.nseindia.com/api/quote-equity?symbol={clean_symbol}"
        response = session.get(api_url, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            price_info = data.get('priceInfo', {})
            last_price = price_info.get('lastPrice')
            p_change = price_info.get('pChange')
            
            if not last_price:
                print(f"[StockFetcher] Failed to find lastPrice in NSE response for {clean_symbol}.")
                return get_stock_data_via_serpapi(symbol)
                
            trend = "stable"
            if p_change:
                if p_change > 0:
                    trend = "up"
                elif p_change < 0:
                    trend = "down"
                    
            result = {
                "name": data.get('info', {}).get('companyName', clean_symbol),
                "price": last_price,
                "trend": trend,
                "price_change_percent": f"{p_change:.2f}%" if p_change else "0.00%",
                "currency": "INR",
                "source": "NSE India API"
            }
            print(f"[StockFetcher] NSE India Success: {result['name']} = {result['currency']} {result['price']}")
            return result
            
        elif response.status_code == 403:
            print(f"[StockFetcher] Warning: NSE blocked with 403 (Access Denied). Falling back to SerpAPI...")
            return get_stock_data_via_serpapi(symbol)
        else:
            print(f"[StockFetcher] Warning: NSE API returned code {response.status_code}. Falling back to SerpAPI...")
            return get_stock_data_via_serpapi(symbol)
            
    except Exception as e:
        print(f"[StockFetcher] Warning: NSE API request failed ({str(e)}). Falling back to SerpAPI...")
        return get_stock_data_via_serpapi(symbol)

def get_mutual_fund_data(scheme_name):
    """
    Fetches live NAV and trend statistics from the mfapi.in API.
    Handles spaces and search limits programmatically using aliases and bypass searches.
    """
    print(f"[FundFetcher] Resolving code for mutual fund '{scheme_name}'...")
    
    # 1. Clear known mappings (Direct code overrides for renamed/sought schemes)
    name_clean = scheme_name.lower().replace("fund", "").replace("mutual", "").strip()
    
    scheme_code = None
    if "sbi" in name_clean and ("bluechip" in name_clean or "large cap" in name_clean):
        scheme_code = 119598  # SBI Large Cap Fund (renamed SBI Bluechip Fund) - Growth
    elif "axis" in name_clean and ("bluechip" in name_clean or "large cap" in name_clean):
        scheme_code = 120465  # Axis Large Cap Fund (renamed Axis Bluechip Fund) - Growth
        
    # 2. Dynamic space-bypass search algorithm
    if not scheme_code:
        # Split search terms
        terms = [t for t in scheme_name.split() if t.lower() not in ["fund", "mutual", "plan", "growth"]]
        if not terms:
            return {"error": "Invalid search query: no keywords supplied."}
            
        # Run search query on the longest/most unique word (e.g. 'Contra' or 'Bluechip')
        primary_keyword = max(terms, key=len)
        print(f"[FundFetcher] API space bypass: searching primary word '{primary_keyword}' on mfapi.in...")
        
        search_url = "https://api.mfapi.in/mf/search"
        try:
            search_res = requests.get(search_url, params={"q": primary_keyword}, timeout=10)
            if search_res.status_code != 200:
                err_msg = f"Search API failed with status {search_res.status_code}"
                print(f"[FundFetcher] {err_msg}")
                return {"error": err_msg}
                
            search_results = search_res.json()
            
            # Programmatically filter results to find one containing all other terms
            filtered_results = []
            for res in search_results:
                s_name = res.get('schemeName', '').lower()
                if all(t.lower() in s_name for t in terms):
                    filtered_results.append(res)
                    
            if not filtered_results:
                err_msg = f"No mutual fund found matching all terms of '{scheme_name}'."
                print(f"[FundFetcher] {err_msg}")
                return {"error": err_msg}
                
            matched_scheme = filtered_results[0]
            scheme_code = matched_scheme.get('schemeCode')
            print(f"[FundFetcher] Match located: {matched_scheme.get('schemeName')} -> Code: {scheme_code}")
            
        except Exception as e:
            err_msg = f"Exception searching mutual fund: {str(e)}"
            print(f"[FundFetcher] {err_msg}")
            return {"error": err_msg}
            
    # 3. Pull actual historical NAV logs for the scheme_code
    nav_url = f"https://api.mfapi.in/mf/{scheme_code}"
    
    import time
    max_attempts = 3
    attempt = 0
    response_success = False
    nav_res = None
    
    while attempt < max_attempts:
        attempt += 1
        try:
            print(f"[FundFetcher] Querying real NAV logs from api.mfapi.in for code {scheme_code} (Attempt {attempt}/{max_attempts})...")
            nav_res = requests.get(nav_url, timeout=25)
            if nav_res.status_code == 200:
                response_success = True
                break
            else:
                print(f"[FundFetcher] Attempt {attempt} failed with status code {nav_res.status_code}.")
        except Exception as e:
            print(f"[FundFetcher] Attempt {attempt} failed due to exception: {str(e)}")
            
        if attempt < max_attempts:
            print("[FundFetcher] Sleeping for 2 seconds before retry...")
            time.sleep(2)
            
    if not response_success:
        err_msg = "Data temporarily unavailable, please try again"
        print(f"[FundFetcher] Error: {err_msg}")
        return {"error": err_msg}
        
    try:
        nav_data = nav_res.json()
        status = nav_data.get('status', '')
        if status.upper() != "SUCCESS":
            err_msg = f"NAV API returned unsuccessful status: {status}"
            print(f"[FundFetcher] {err_msg}")
            return {"error": err_msg}
            
        history = nav_data.get('data', [])
        meta = nav_data.get('meta', {})
        
        # Display the real raw JSON structure in the terminal logs as requested by the user
        print(f"[FundFetcher] Real NAV response metadata: {meta}")
        if history:
            print(f"[FundFetcher] Real NAV latest entry: {history[0]}")
            
        if not history:
            err_msg = "No historical NAV records found for this fund."
            print(f"[FundFetcher] {err_msg}")
            return {"error": err_msg}
            
        # Parse price and trends
        latest_nav = float(history[0].get('nav', 0.0))
        latest_date = history[0].get('date')
        
        trend = "stable"
        if len(history) >= 2:
            prev_nav = float(history[1].get('nav', 0.0))
            if latest_nav > prev_nav:
                trend = "up"
            elif latest_nav < prev_nav:
                trend = "down"
                
        result = {
            "name": meta.get("scheme_name", scheme_name),
            "price": latest_nav,
            "trend": trend,
            "date": latest_date,
            "scheme_code": scheme_code,
            "currency": "INR",
            "source": "mfapi.in API"
        }
        print(f"[FundFetcher] Success: {result['name']} = {result['price']} ({result['trend']})")
        return result
        
    except Exception as e:
        err_msg = f"Exception fetching historical mutual fund logs: {str(e)}"
        print(f"[FundFetcher] {err_msg}")
        return {"error": err_msg}

def get_stock_history(symbol):
    """
    Fetches historical stock prices from SerpAPI Google Finance.
    Returns a list of dicts: [{'date': 'DateStr', 'price': FloatPrice}, ...]
    """
    api_key = os.environ.get('SERPAPI_KEY')
    if not api_key:
        print("[StockFetcher] Error: SERPAPI_KEY is not configured in .env for history lookup.")
        return []
        
    url = "https://serpapi.com/search.json"
    params = {
        "engine": "google_finance",
        "q": symbol,
        "api_key": api_key
    }
    
    try:
        print(f"[StockFetcher] Fetching history for '{symbol}' from SerpAPI...")
        response = requests.get(url, params=params, timeout=10)
        if response.status_code != 200:
            print(f"[StockFetcher] Warning: SerpAPI returned status code {response.status_code} for history.")
            return []
            
        data = response.json()
        graph = data.get("graph", [])
        if not graph:
            print(f"[StockFetcher] Warning: No graph history points found for '{symbol}'.")
            return []
            
        # Downsample to maximum 15 points to keep chart clean
        if len(graph) > 15:
            step = len(graph) // 15
            downsampled = graph[::step][:15]
        else:
            downsampled = graph
            
        formatted = []
        for entry in downsampled:
            raw_date = entry.get('date', '')
            # Print a few raw entries to terminal as requested to confirm format
            print(f"[StockFetcher] Raw graph date entry: '{raw_date}'")
            short_date = raw_date
            if ',' in raw_date:
                # E.g. "Jul 17 2026, 09:30 AM UTC-04:00" -> extract "09:30 AM"
                parts = raw_date.split(',')
                if len(parts) > 1:
                    time_part = parts[1].strip()
                    time_tokens = time_part.split(' ')
                    if len(time_tokens) >= 2:
                        short_date = f"{time_tokens[0]} {time_tokens[1]}" # "09:30 AM"
            
            # Extract clean float price
            raw_price = entry.get('price')
            price_val = None
            if raw_price is not None:
                try:
                    price_val = float(raw_price)
                except (ValueError, TypeError):
                    import re
                    try:
                        clean_p = re.sub(r'[^\d.]', '', str(raw_price))
                        price_val = float(clean_p)
                    except:
                        pass
            
            if price_val is not None:
                formatted.append({
                    "date": short_date,
                    "price": price_val
                })
        print(f"[StockFetcher] Success: Loaded {len(formatted)} history points for '{symbol}'.")
        return formatted
        
    except Exception as e:
        print(f"[StockFetcher] History lookup failed: {str(e)}")
        return []

def get_mutual_fund_history(scheme_code):
    """
    Fetches historical NAV prices for a given scheme code from mfapi.in.
    Returns a list of dicts: [{'date': 'DateStr', 'price': FloatNAV}, ...]
    """
    url = f"https://api.mfapi.in/mf/{scheme_code}"
    try:
        print(f"[FundFetcher] Fetching NAV history from api.mfapi.in for code {scheme_code}...")
        res = requests.get(url, timeout=10)
        if res.status_code == 200:
            data = res.json()
            history = data.get('data', [])
            if not history:
                print(f"[FundFetcher] Warning: No historical NAV logs found for code {scheme_code}.")
                return []
                
            # Downsample to maximum 15 points
            if len(history) > 15:
                step = len(history) // 15
                downsampled = history[::step][:15]
            else:
                downsampled = history
                
            # Sort oldest first (chronological) for the line chart
            downsampled = list(reversed(downsampled))
            
            formatted = []
            for entry in downsampled:
                try:
                    formatted.append({
                        "date": entry.get('date', ''),
                        "price": float(entry.get('nav', 0.0))
                    })
                except (ValueError, TypeError):
                    pass
            print(f"[FundFetcher] Success: Loaded {len(formatted)} NAV history points for code {scheme_code}.")
            return formatted
            
    except Exception as e:
        print(f"[FundFetcher] History lookup failed for code {scheme_code}: {str(e)}")
        
    return []
