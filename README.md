# Wealthify AI - Smart Wealth, Powered by AI

Consolidate gold spot rates, NSE equity quotes, and mutual schemes into one mathematically optimized savings strategy.

---

## 📌 Problem Statement
First-time retail investors often face decision paralysis when trying to allocate their monthly savings across diverse asset classes like gold, silver, equities, and mutual funds. Without real-time market data or a unified advisory tool, they struggle to make informed decisions that align their income, timeframe, and goals with current macroeconomic trends. Wealthify AI solves this by integrating live financial APIs with a Gemini-powered advisory system to generate customized, data-backed savings plans instantly.

---

## 🚀 Features
- **Real-time gold/silver price tracking**: Integrates India-adjusted bullion rates to calculate precise spot valuations.
- **Live NSE stock price data**: Queries real-time equity coordinates for custom stocks via Google Finance.
- **Live mutual fund NAV tracking**: Monitors historical Net Asset Value data loaded directly from `mfapi.in`.
- **AI-powered savings plan generation**: Utilizes Google Gemini to analyze trends, recommend weekly/monthly savings targets, and propose asset allocation splits.
- **Projected growth estimates**: Projects compound interest metrics per asset over selected durations based on fixed historical annual returns (9% Gold, 8% Silver, 12% Stocks, 11% Mutual Funds).
- **Interactive price trend charts**: Renders sleek, light-themed Chart.js line charts detailing historical movements.
- **Telegram notifications**: Dispatches instantaneous bot alerts containing allocation splits and saving milestones upon plan creation.
- **Multi-step guided input form**: Offers a clean client-side wizard interface with steps validation and instant review summaries.

---

## 🛠️ Tech Stack
- **Backend**: Flask (Python), SQLite
- **AI Engine**: Google Gemini API (`gemini-3.1-flash-lite`)
- **Financial APIs (Data Sources)**: 
  - MetalpriceAPI (Gold/Silver bullion indexes)
  - SerpAPI Google Finance (NSE equities quotes)
  - mfapi.in (Indian Mutual Funds NAV directory)
- **Notifications**: Telegram Bot API
- **Frontend**: HTML5, Vanilla CSS3 (Zerodha-inspired Light Dashboard Theme), Vanilla JS, Chart.js
- **Deployment**: Render

---

## 🎨 Design System & Aesthetics
Wealthify AI utilizes a modern, clean, light-themed fintech console layout inspired by **Zerodha Kite & Coin**:

- **Typography**: The primary typeface is **Inter** (via Google Fonts), replacing generic system sans-serif fonts to provide a geometric structure.
- **Card Layouts**: Focuses on solid white containers (`#FFFFFF`) overlaying a light-grey canvas (`#F8F9FB`) with soft shadows (`box-shadow: 0 1px 3px rgba(0,0,0,0.08)`) instead of harsh borders.
- **Color Palette**:
  - **Background**: `#F8F9FB` (Light grey-white)
  - **Primary Text**: `#1A1A2E` (Near-black)
  - **Secondary/Muted Text**: `#6B7280` (Medium grey)
  - **Primary Accent**: `#FF6B35` (Warm orange - brand primary for buttons, active navigation, and key values)
  - **Secondary Accent**: `#2563EB` (Electric blue - informational elements and secondary links)
  - **Positive Indicators**: `#00A86B` (Clean green - gains and positive growth values)
  - **Negative Indicators**: `#E5484D` (Clean red - losses and negative movements)

---

## ⚙️ Setup Instructions

### 1. Clone the repository
```bash
git clone [repo URL]
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Setup your environment variables
Create a `.env` file in the root directory of the project and populate it with the following placeholder keys:
```env
GEMINI_API_KEY=your_gemini_key_here
METALPRICEAPI_KEY=your_metalprice_key_here
SERPAPI_KEY=your_serpapi_key_here
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here
TELEGRAM_CHAT_ID=your_telegram_chat_id_here
```

### 4. Run the application locally
```bash
python app.py
```
After starting the dev server, visit the application in your browser at:
`http://127.0.0.1:5050`

---

## ⚠️ Known Limitations
- **Email Notifications**: Removed from the production system due to modern Gmail DMARC policies blocking unauthenticated third-party SMTP relays from free `@gmail.com` addresses.
- **Telegram Dispatches**: Notifications currently target a single system-wide `TELEGRAM_CHAT_ID` rather than individual users. Resolving custom usernames to unique chat IDs requires users to trigger a `/start` command directly with the bot beforehand.
- **Stock Price Trends**: Equities display intraday (same-day) movements because the free data tier does not provide multi-year historical graphs for individual equities.
- **Growth Projections**: Employs static historical compound averages (SIP formula) rather than live, predictive algorithmic modeling.

---

## 🔗 Live Demo
Live Demo Link - https://wealthify-ai.onrender.com

---

## 👤 Author
- **Venkat**
- Developed for the **Idea2Impact 2026 Online Hackathon**
