import os
from flask import Flask, render_template
from dotenv import load_dotenv

# Load environment variables from the local .env file.
# This allows us to access API keys or secrets via os.environ.get()
load_dotenv()

# Create the main Flask application instance.
# By default, Flask looks for templates in the 'templates' directory and static assets in the 'static' directory.
app = Flask(__name__)

# Configure a fallback secret key for security (useful for sessions, CSRF tokens, etc.).
# We attempt to load this from the environment first, and fallback to a default developer key.
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'wealthify_dev_secret_key_98765')

@app.route('/')
def home():
    """
    Home Route "/"
    Renders the 'index.html' template. This acts as the main entry point (Coming Soon landing page)
    for WealthifyAI.
    """
    return render_template('index.html')

# Run the Flask app only if this script is executed directly (e.g. python app.py)
if __name__ == '__main__':
    # Determine the port to run on (defaulting to 5000 if not specified in the environment)
    port = int(os.environ.get('PORT', 5000))
    
    # Run the server. 
    # debug=True enables auto-reloading (the server restarts when you modify files)
    # and provides detailed error logs directly in the browser if something crashes.
    print(f"Starting WealthifyAI server on http://localhost:{port}...")
    app.run(host='0.0.0.0', port=port, debug=True)
