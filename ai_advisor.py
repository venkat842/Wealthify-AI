import os
import requests
import json
from dotenv import load_dotenv

# Ensure environment variables are loaded
load_dotenv()

def generate_savings_plan(income, goal, duration, selected_investments, price_data):
    """
    Calls the Gemini API to generate a structured personal wealth plan.
    Tries multiple active flash-lite models to avoid daily free tier quotas.
    Returns the parsed JSON dictionary.
    """
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        err_msg = "GEMINI_API_KEY is not configured in .env."
        print(f"[AIAdvisor] Error: {err_msg}")
        return {"error": err_msg}
        
    prompt = f"""
You are Wealthify AI, a premium editorial financial advisor. Your job is to create a structured savings plan for a user.

User Profile:
- Monthly Income: ₹{income}
- Saving Goal: "{goal}"
- Target Duration: {duration}
- Selected Asset Channels: {selected_investments}

Current Market Reference Data:
{price_data}

Instructions:
Generate a savings plan that details:
1. Recommended weekly/monthly savings amount.
2. Allocation split percentages across the selected asset channels (must sum to exactly 100%).
3. A short, jargon-free explanation based on the current market price trends.
4. One actionable practical saving tip.

You MUST respond in JSON format with these exact keys:
- "weekly_savings_amount": (recommended weekly savings amount as a string with currency symbol, e.g. "₹2,500")
- "allocation": (a dictionary showing percentage splits for selected assets, e.g. {{"Gold": 40, "Mutual Funds": 60}})
- "explanation": (2-3 sentences explaining the strategy in plain simple language, no jargon, referencing the trend data provided)
- "tip": (1 sentence of practical actionable saving advice)
"""
    
    # Try models in order of availability/free quota success
    models = ['gemini-3.1-flash-lite', 'gemini-flash-lite-latest', 'gemini-2.0-flash']
    last_error = ""
    
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "contents": [{
                "parts": [{"text": prompt}]
            }],
            "generationConfig": {
                "responseMimeType": "application/json"
            }
        }
        
        try:
            print(f"[AIAdvisor] Querying Gemini model '{model}'...")
            res = requests.post(url, json=payload, timeout=20)
            if res.status_code == 200:
                response_data = res.json()
                candidates = response_data.get('candidates', [])
                if candidates:
                    content = candidates[0].get('content', {})
                    parts = content.get('parts', [])
                    if parts:
                        raw_text = parts[0].get('text', '')
                        
                        # Safe json parsing - extract only the JSON parts in case markdown wraps exist
                        clean_text = raw_text.strip()
                        if clean_text.startswith("```json"):
                            clean_text = clean_text[7:]
                        elif clean_text.startswith("```"):
                            clean_text = clean_text[3:]
                        if clean_text.endswith("```"):
                            clean_text = clean_text[:-3]
                        clean_text = clean_text.strip()
                        
                        parsed_plan = json.loads(clean_text)
                        print(f"[AIAdvisor] Successfully generated plan with model '{model}'.")
                        return parsed_plan
                
                print(f"[AIAdvisor] Model '{model}' succeeded but returned empty content.")
            else:
                err_text = res.text[:200]
                print(f"[AIAdvisor] Model '{model}' returned status code {res.status_code}: {err_text}")
                last_error = f"API returned status {res.status_code} ({err_text})"
        except Exception as e:
            print(f"[AIAdvisor] Model '{model}' failed: {str(e)}")
            last_error = str(e)
            
    return {"error": f"Failed to generate plan from Gemini API: {last_error}"}
