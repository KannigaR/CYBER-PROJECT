from flask import Flask, jsonify, render_template, request
from cert_to_siem import convert_cert_to_siem
import os
import pandas as pd
from datetime import datetime

app = Flask(__name__, template_folder='templates', static_folder='static')

# Cache processed data to avoid re-reading large files
_data_cache = None
_cache_timestamp = None

def get_processed_data():
    """Get cached processed data or load fresh from CERT files."""
    global _data_cache, _cache_timestamp
    
    now = datetime.now().timestamp()
    # Refresh cache every 5 minutes
    if _data_cache is None or (now - _cache_timestamp) > 300:
        _data_cache = convert_cert_to_siem(
            "d:/r1/logon.csv",
            "d:/r1/device.csv",
            "d:/r1/http.csv"
        )
        _cache_timestamp = now
    
    return _data_cache

# ============================================
# Routes
# ============================================

# Home / Overview Dashboard
@app.route("/")
def home():
    return render_template("index.html")

# Alerts Page
@app.route("/alerts")
def alerts():
    return render_template("alerts.html")

# User Profiles Page
@app.route("/users")
def users():
    return render_template("users.html")

# Behavior Analytics Page
@app.route("/analytics")
def analytics():
    return render_template("analytics_page.html")

# Logs Explorer Page
@app.route("/logs")
def logs():
    return render_template("logs.html")

# Settings Page
@app.route("/settings")
def settings():
    return render_template("settings.html")

# ============================================
# API Endpoints
# ============================================

# API → SIEM Analysis (used by all pages)
@app.route("/analyze")
def analyze_logs():
    """
    Returns analyzed log data with anomaly detection results from real CERT dataset.
    Processes: logon.csv, device.csv, http.csv, and LDAP logs.
    """
    try:
        data = get_processed_data()
        
        return jsonify({
            "results": data.get('users', []),
            "alerts": data.get('alerts', []),
            "threat_summary": data.get('threat_summary', {}),
            "timestamp": pd.Timestamp.now().isoformat()
        })
    except Exception as e:
        print(f"Error in /analyze: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            "results": [],
            "alerts": [],
            "threat_summary": {},
            "error": str(e)
        }), 500

@app.route("/api/logs")
def api_logs():
    """
    API endpoint for raw log data with filtering.
    Query params: user, activity, limit
    """
    try:
        logon_df = pd.read_csv("d:/r1/logon.csv")
        logon_df.columns = [col.lower().strip() for col in logon_df.columns]
        
        # Apply filters
        user_filter = request.args.get('user', '').strip()
        activity_filter = request.args.get('activity', '').strip()
        limit = int(request.args.get('limit', 1000))
        
        if user_filter:
            logon_df = logon_df[logon_df['user'].str.contains(user_filter, case=False, na=False)]
        
        if activity_filter:
            logon_df = logon_df[logon_df['activity'].str.lower() == activity_filter.lower()]
        
        # Sort by date descending
        logon_df['date'] = pd.to_datetime(logon_df['date'], format='%m/%d/%Y %H:%M:%S', errors='coerce')
        logon_df = logon_df.sort_values('date', ascending=False).head(limit)
        
        logs = []
        for _, row in logon_df.iterrows():
            logs.append({
                'timestamp': str(row['date']),
                'user': row['user'],
                'pc': row.get('pc', 'N/A'),
                'activity': row['activity'],
                'event_id': row.get('id', 'N/A')
            })
        
        return jsonify({
            'logs': logs,
            'count': len(logs),
            'total_available': len(logon_df)
        })
    except Exception as e:
        print(f"Error in /api/logs: {e}")
        return jsonify({'logs': [], 'error': str(e)}), 500

@app.route("/api/users/summary")
def api_users_summary():
    """Get summary of all monitored users."""
    try:
        data = get_processed_data()
        return jsonify({
            'users': data.get('users', []),
            'threat_summary': data.get('threat_summary', {})
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route("/api/alerts")
def api_alerts():
    """Get all active alerts."""
    try:
        data = get_processed_data()
        alerts = data.get('alerts', [])
        
        # Sort by severity
        severity_order = {'Critical': 0, 'Warning': 1}
        alerts = sorted(alerts, key=lambda x: severity_order.get(x.get('severity', 'Warning'), 2))
        
        return jsonify({'alerts': alerts})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
