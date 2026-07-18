# Tickers and AMC names to domain names lookup mapping
DOMAINS = {
    # Indian Tickers
    "RELIANCE": "ril.com", 
    "SBIN": "sbi.co.in", 
    "TCS": "tcs.com", 
    "INFY": "infosys.com", 
    "HDFCBANK": "hdfcbank.com", 
    "ICICIBANK": "icicibank.com", 
    "TATAMOTORS": "tatamotors.com", 
    "WIPRO": "wipro.com", 
    "ITC": "itcportal.com", 
    "BHARTIARTL": "airtel.in",
    "INFIBEAM": "infibeam.ooo",
    
    # Global Tickers
    "AAPL": "apple.com", 
    "TSLA": "tesla.com",
    "MSFT": "microsoft.com",
    "AMZN": "amazon.com",
    "GOOGL": "google.com",
    "GOOG": "google.com",
    "META": "meta.com",
    "NVDA": "nvidia.com",
    
    # Mutual Fund AMCs
    "SBI": "sbi.co.in",
    "AXIS": "axisbank.com",
    "HDFC": "hdfcbank.com",
    "ICICI": "icicibank.com",
    "NIPPON": "nipponindiaim.com",
    "KOTAK": "kotakmf.com",
    "DSP": "dspim.com",
    "UTI": "utimf.com",
    "PARAG": "amc.ppfas.com",
    "PPFAS": "amc.ppfas.com",
    "TATA": "tatamutualfund.com",
    "QUANT": "quantmutual.com"
}

def resolve_logo(name):
    """
    Resolves the logo for a given asset name.
    Returns:
      - None (if Gold or Silver - no company involved)
      - {'type': 'logo', 'url': '...'}
      - {'type': 'fallback', 'text': '...'}
    """
    uname = name.upper().strip()
    
    # Gold & Silver have no company logos
    if "GOLD" in uname or "SILVER" in uname:
        return None
        
    # Check if exact name/ticker exists in DOMAINS
    # e.g., if s is "SBIN:NSE", extract "SBIN"
    clean_ticker = uname.split(':')[0].split('-')[0].strip()
    if clean_ticker in DOMAINS:
        return {
            "type": "logo",
            "url": f"https://logos.hunter.io/{DOMAINS[clean_ticker]}"
        }
        
    # Check individual words for mutual fund houses (e.g. "SBI Large Cap" -> "SBI")
    words = [w.strip("(),.[]{}") for w in uname.split(" ")]
    for w in words:
        if w in DOMAINS:
            return {
                "type": "logo",
                "url": f"https://logos.hunter.io/{DOMAINS[w]}"
            }
            
    # Fallback to first 2 letters if no domain is mapped
    fallback_text = clean_ticker[:2]
    return {
        "type": "fallback",
        "text": fallback_text
    }
