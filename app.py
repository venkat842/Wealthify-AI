import os
import sqlite3
import json
from flask import Flask, render_template, request, redirect, url_for, flash
from dotenv import load_dotenv
import metals_fetcher
import data_fetcher
import ai_advisor
import company_domains

# Load environment variables from the local .env file.
# This allows us to access API keys or secrets via os.environ.get()
load_dotenv()

# Initialize SQLite database and tables
metals_fetcher.db_init()

# Create the main Flask application instance.
# By default, Flask looks for templates in the 'templates' directory and static assets in the 'static' directory.
app = Flask(__name__)

# Register Jinja2 filter for company logo resolutions
@app.template_filter('resolve_logo')
def resolve_logo_filter(asset_name):
    return company_domains.resolve_logo(asset_name)

# Configure a fallback secret key for security (useful for sessions, CSRF tokens, etc.).
# We attempt to load this from the environment first, and fallback to a default developer key.
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'wealthify_dev_secret_key_98765')

@app.route('/')
def home():
    """
    Home Route "/"
    Renders the new premium 'landing.html' template.
    """
    try:
        metals_summary = metals_fetcher.get_gold_silver_summary()
    except Exception:
        metals_summary = {
            "Gold": {"price": 139013.35, "trend": "up"},
            "Silver": {"price": 175730.52, "trend": "up"}
        }
        
    try:
        sbi_stock = data_fetcher.get_stock_data("SBIN:NSE")
    except Exception as e:
        print(f"[Home] Error fetching SBIN stock summary: {str(e)}")
        sbi_stock = {"price": 1043.20, "trend": "up", "price_change_percent": "+1.85%"}
        
    try:
        infy_stock = data_fetcher.get_stock_data("INFY:NSE")
    except Exception as e:
        print(f"[Home] Error fetching INFY stock summary: {str(e)}")
        infy_stock = {"price": 1094.20, "trend": "down", "price_change_percent": "-0.40%"}
        
    return render_template(
        'landing.html', 
        metals=metals_summary,
        sbi=sbi_stock,
        infy=infy_stock
    )

@app.route('/start')
def start():
    """
    Start Route "/start"
    Renders the 'index.html' template containing the main wealth planning form.
    """
    return render_template('index.html')

@app.route('/test-keys')
def test_keys():
    """
    Test Route "/test-keys"
    Confirms whether the required API keys are loaded successfully from the .env file.
    For security, we only return whether each key exists (True/False) and never expose the actual keys.
    """
    gemini_exists = bool(os.environ.get('GEMINI_API_KEY'))
    brevo_exists = bool(os.environ.get('BREVO_API_KEY'))
    telegram_exists = bool(os.environ.get('TELEGRAM_BOT_TOKEN'))
    metalprice_exists = bool(os.environ.get('METALPRICEAPI_KEY'))
    serp_exists = bool(os.environ.get('SERPAPI_KEY'))
    telegram_chat_exists = bool(os.environ.get('TELEGRAM_CHAT_ID'))

    return {
        "GEMINI_API_KEY_loaded": gemini_exists,
        "BREVO_API_KEY_loaded": brevo_exists,
        "TELEGRAM_BOT_TOKEN_loaded": telegram_exists,
        "METALPRICEAPI_KEY_loaded": metalprice_exists,
        "SERPAPI_KEY_loaded": serp_exists,
        "TELEGRAM_CHAT_ID_loaded": telegram_chat_exists
    }

@app.route('/test-data')
def test_data():
    """
    Test Route "/test-data"
    Combines gold & silver price summaries from metals_fetcher with real API retrievals
    for stocks and mutual funds from data_fetcher.
    """
    # 1. Trigger live metals fetch
    metals_fetcher.fetch_prices_from_metalpriceapi()
    metals_summary = metals_fetcher.get_gold_silver_summary()
    
    # 2. Get real stock data (tries NSE, falls back to SerpAPI)
    # We query SBIN (NSE) and AAPL (NASDAQ via SerpAPI fallback)
    stocks_summary = {
        "SBIN": data_fetcher.get_stock_data("SBIN:NSE"),
        "AAPL": data_fetcher.get_stock_data("AAPL:NASDAQ")
    }
    
    # 3. Get real mutual fund data (via mfapi.in API)
    # We query SBI Bluechip and Axis Bluechip
    funds_summary = {
        "SBI Bluechip Fund": data_fetcher.get_mutual_fund_data("SBI Bluechip"),
        "Axis Bluechip Fund": data_fetcher.get_mutual_fund_data("Axis Bluechip")
    }
    
    return {
        "metals": metals_summary,
        "stocks": stocks_summary,
        "mutual_funds": funds_summary
    }

@app.route('/test-ai')
def test_ai():
    """
    Test Route "/test-ai"
    Triggers live market data fetches, consolidates current rates and trends,
    and calls the ai_advisor module to build an AI personal savings plan.
    """
    # 1. Fetch real price data
    metals_fetcher.fetch_prices_from_metalpriceapi()
    metals_summary = metals_fetcher.get_gold_silver_summary()
    
    stock_summary = data_fetcher.get_stock_data("SBIN:NSE")
    fund_summary = data_fetcher.get_mutual_fund_data("SBI Bluechip")
    
    price_data = {
        "metals": metals_summary,
        "stocks": {"SBIN": stock_summary},
        "mutual_funds": {"SBI Bluechip Fund": fund_summary}
    }
    
    # 2. Call ai_advisor
    plan = ai_advisor.generate_savings_plan(
        income=25000,
        goal="Save for a laptop",
        duration="1 year",
        selected_investments=["Gold", "Mutual Funds"],
        price_data=price_data
    )
    
    return plan

@app.route('/submit-plan', methods=['POST'])
def submit_plan():
    """
    Route handler for POST request when creating a wealth plan.
    Collects form inputs, invokes live APIs for selected asset rates,
    invokes Gemini to advisor savings splits, commits details to SQLite table,
    and redirects the client to the plan outcomes page.
    """
    # 1. Read form inputs
    income = request.form.get('income')
    goal = request.form.get('goal')
    duration = request.form.get('duration')
    interests = request.form.getlist('interests')
    stocks_funds = request.form.get('stocks_funds', '')
    telegram = request.form.get('telegram', '')
    
    # 2. Parse individual stock tickers and mutual fund names from the unified text input
    import re
    raw_symbols = re.split(r'[,&]', stocks_funds) if stocks_funds else []
    symbols = [s.strip().upper() for s in raw_symbols if s.strip()]
    
    stocks_to_fetch = []
    funds_to_fetch = []
    
    for s in symbols:
        if "Stocks" in interests and "Mutual Funds" in interests:
            # Both checked: treat as fund if it is numeric or contains a space, else stock
            if s.isdigit() or " " in s:
                funds_to_fetch.append(s)
            else:
                stocks_to_fetch.append(s if ":" in s else s + ":NSE")
        elif "Stocks" in interests:
            stocks_to_fetch.append(s if ":" in s else s + ":NSE")
        elif "Mutual Funds" in interests:
            funds_to_fetch.append(s)
            
    print(f"[SubmitPlan] Unified input: '{stocks_funds}' -> parsed symbols: {symbols}")
    print(f"[SubmitPlan] Stocks to fetch: {stocks_to_fetch} | Funds to fetch: {funds_to_fetch}")
            
    # 3. Call fetchers for each selected interest type (with graceful error fallbacks)
    price_data = {}
    
    # Gold & Silver Summary
    if "Gold" in interests or "Silver" in interests:
        try:
            metals_fetcher.fetch_prices_from_metalpriceapi()
            price_data["metals"] = metals_fetcher.get_gold_silver_summary()
        except Exception as e:
            print(f"[SubmitPlan] Metals retrieval failed: {str(e)}")
            price_data["metals"] = {"error": "Metals indices temporarily offline"}
            
    # Stocks
    if stocks_to_fetch:
        price_data["stocks"] = {}
        for s in stocks_to_fetch:
            try:
                stock_res = data_fetcher.get_stock_data(s)
                price_data["stocks"][s] = stock_res
            except Exception as e:
                print(f"[SubmitPlan] Stock fetch failed for {s}: {str(e)}")
                price_data["stocks"][s] = {"error": "Stock quote temporarily offline"}
                
    # Mutual Funds
    if funds_to_fetch:
        price_data["mutual_funds"] = {}
        for f in funds_to_fetch:
            try:
                fund_res = data_fetcher.get_mutual_fund_data(f)
                price_data["mutual_funds"][f] = fund_res
            except Exception as e:
                print(f"[SubmitPlan] Mutual fund fetch failed for {f}: {str(e)}")
                price_data["mutual_funds"][f] = {"error": "Mutual fund NAV temporarily offline"}
                
    # 4. Generate the wealth advice plan via Gemini
    try:
        parsed_plan = ai_advisor.generate_savings_plan(
            income=float(income) if income else 0.0,
            goal=goal,
            duration=duration,
            selected_investments=interests,
            price_data=price_data
        )
    except Exception as e:
        print(f"[SubmitPlan] AI generation crashed: {str(e)}")
        parsed_plan = {"error": "Advisory services temporarily unavailable."}
        
    # 5. Save the generated plan to SQLite 'plans' table
    try:
        conn = sqlite3.connect('wealthify.db')
        cursor = conn.cursor()
        
        investments_str = ", ".join(interests)
        ai_response_str = json.dumps(parsed_plan)
        price_data_str = json.dumps(price_data)
        
        # We preserve the email column in the database table but do not write to it from form data
        cursor.execute('''
            INSERT INTO plans (income, goal, duration, investments, telegram_username, ai_response, price_data)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (float(income) if income else 0.0, goal, duration, investments_str, telegram or None, ai_response_str, price_data_str))
        
        plan_id = cursor.lastrowid
        conn.commit()
        conn.close()
        print(f"[SubmitPlan] Successfully committed wealth plan ID #{plan_id} to database.")
    except Exception as db_err:
        print(f"[SubmitPlan] Database save error: {str(db_err)}")
        flash("Warning: Wealth plan could not be archived in the local database.")
        plan_id = 0
        
    # 5b. Send telegram notification if requested (Email notification removed entirely)
    if plan_id > 0 and "error" not in parsed_plan:
        weekly_savings_amount = parsed_plan.get('weekly_savings_amount', 'N/A')
        allocation = parsed_plan.get('allocation', {})
        explanation = parsed_plan.get('explanation', '')
        tip = parsed_plan.get('tip', '')
        
        allocation_lines = [f"{asset}: {percent}%" for asset, percent in allocation.items()]
        allocation_text = "\n".join(allocation_lines)
        
        # Telegram Alert
        if telegram:
            print(f"[Notifier] Telegram username '{telegram}' provided.")
            print("[TelegramAlert] Warning: Looking up chat_id from username is not supported by Telegram. Using TELEGRAM_CHAT_ID from .env as fallback placeholder.")
            
            telegram_msg = f"""<b>Your Wealthify AI Plan is Ready!</b>

<b>Goal:</b> {goal}
<b>Duration:</b> {duration}
<b>Weekly Target:</b> {weekly_savings_amount}

<b>Asset Allocations:</b>
{allocation_text}

<b>Tip:</b> {tip}"""
            try:
                tg_success = metals_fetcher.send_telegram_alert(telegram_msg)
                if tg_success:
                    print("[Notifier] Telegram notification successfully dispatched.")
                else:
                    print("[Notifier] Failed to dispatch Telegram notification.")
            except Exception as tg_err:
                print(f"[Notifier] Error sending Telegram alert: {str(tg_err)}")
        
    # 6. Redirect to outcome result page
    return redirect(url_for('plan_result', id=plan_id))

@app.route('/plan-result')
def plan_result():
    """
    Route handler to display the generated savings plan to the user.
    Retrieves the plan details and historical trends from database and APIs.
    """
    plan_id = request.args.get('id', '0')
    
    # Retrieve row from SQLite
    try:
        conn = sqlite3.connect('wealthify.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM plans WHERE id = ?', (plan_id,))
        plan_row = cursor.fetchone()
        conn.close()
    except Exception as db_err:
        print(f"[PlanResult] Database query failed: {str(db_err)}")
        plan_row = None
        
    if not plan_row:
        flash("Requested savings plan not found or database is temporarily offline.")
        return redirect(url_for('home'))
        
    # Parse generated AI advisor json
    try:
        ai_response = json.loads(plan_row['ai_response'])
    except Exception:
        ai_response = {"error": "Saved plan contains unparsable AI data."}
        
    # 3. Pull historical trend data for each selected asset
    history_data = {
        "Gold": [],
        "Silver": [],
        "stocks": {},
        "mutual_funds": {}
    }
    
    try:
        price_data = json.loads(plan_row['price_data']) if plan_row['price_data'] else {}
    except Exception:
        price_data = {}
        
    investments_list = [x.strip() for x in plan_row['investments'].split(',')]
    
    # Gold & Silver
    if "Gold" in investments_list:
        history_data["Gold"] = metals_fetcher.get_metal_history("Gold")
    if "Silver" in investments_list:
        history_data["Silver"] = metals_fetcher.get_metal_history("Silver")
        
    # Stocks
    if "stocks" in price_data:
        for symbol, details in price_data["stocks"].items():
            clean_name = details.get('name', symbol.split(':')[0]) if details else symbol.split(':')[0]
            if details and "error" not in details:
                stock_hist = data_fetcher.get_stock_history(symbol)
                history_data["stocks"][clean_name] = stock_hist
            else:
                history_data["stocks"][clean_name] = []
                
    # Mutual Funds
    if "mutual_funds" in price_data:
        for fund_name, details in price_data["mutual_funds"].items():
            clean_name = details.get('name', fund_name) if details else fund_name
            if details and "error" not in details:
                scheme_code = details.get('scheme_code')
                if scheme_code:
                    fund_hist = data_fetcher.get_mutual_fund_history(scheme_code)
                    history_data["mutual_funds"][clean_name] = fund_hist
                else:
                    history_data["mutual_funds"][clean_name] = []
            else:
                history_data["mutual_funds"][clean_name] = []
                    
    # --- Projected Growth Section Logic ---
    projections = []
    savings_breakdown = {}
    
    try:
        import re
        # Parse duration months
        duration_str = plan_row['duration'].lower()
        months = 12
        if "month" in duration_str:
            match = re.search(r'\d+', duration_str)
            if match:
                months = int(match.group())
        elif "year" in duration_str:
            match = re.search(r'\d+', duration_str)
            if match:
                months = int(match.group()) * 12

        # Parse weekly savings
        weekly_amt = 0.0
        weekly_str = ai_response.get('weekly_savings_amount', '0')
        clean_str = re.sub(r'[^\d.]', '', weekly_str)
        if clean_str:
            try:
                weekly_amt = float(clean_str)
            except ValueError:
                weekly_amt = 0.0

        monthly_amt = weekly_amt * 4.33
        yearly_amt = weekly_amt * 52

        savings_breakdown = {
            "weekly": f"₹{weekly_amt:,.2f}" if weekly_amt > 0 else weekly_str,
            "monthly": f"₹{monthly_amt:,.2f}",
            "yearly": f"₹{yearly_amt:,.2f}"
        }

        rates = {
            "Gold": 0.09,
            "Silver": 0.08,
            "Stocks": 0.12,
            "Mutual Funds": 0.11
        }

        allocation_dict = ai_response.get('allocation', {})
        for asset, percentage in allocation_dict.items():
            try:
                pct_val = float(percentage)
            except (ValueError, TypeError):
                pct_val = 0.0
            
            P = monthly_amt * (pct_val / 100.0)
            ann_rate = rates.get(asset, 0.10) # default 10%
            r = ann_rate / 12.0
            
            if r > 0:
                fv = P * ((( (1 + r)**months - 1 ) / r) * (1 + r))
            else:
                fv = P * months
                
            total_invested = P * months
            est_growth = fv - total_invested
            
            projections.append({
                "asset": asset,
                "percentage": pct_val,
                "monthly_amount": P,
                "projected_value": fv,
                "total_invested": total_invested,
                "estimated_growth": est_growth,
                "rate_percent": int(ann_rate * 100)
            })
    except Exception as proj_err:
        print(f"[SubmitPlan] Projection calculations failed: {str(proj_err)}")

    return render_template(
        'plan_result.html',
        plan=plan_row,
        ai_response=ai_response,
        history_data=history_data,
        projections=projections,
        savings_breakdown=savings_breakdown
    )

# Run the Flask app only if this script is executed directly (e.g. python app.py)
if __name__ == '__main__':
    # Determine the port to run on (defaulting to 5050 if not specified in the environment)
    port = int(os.environ.get('PORT', 5050))
    
    # Run the server. 
    # debug=True enables auto-reloading (the server restarts when you modify files)
    # and provides detailed error logs directly in the browser if something crashes.
    print(f"Starting WealthifyAI server on http://localhost:{port}...")
    app.run(host='0.0.0.0', port=port, debug=True)
