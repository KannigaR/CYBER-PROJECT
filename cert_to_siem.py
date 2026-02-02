import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
import re

def convert_cert_to_siem(logon_file="cert_logs/logon.csv", device_file="cert_logs/device.csv", http_file="cert_logs/http.csv"):
    """
    Process real CERT insider threat dataset (r1).
    Analyzes logon patterns, device usage, and HTTP activity for anomaly detection.
    Returns: Dictionary with users, alerts, behaviors, and threat metrics.
    """
    results = {
        'users': [],
        'alerts': [],
        'behaviors': [],
        'threat_summary': {}
    }
    
    try:
        # === LOGON DATA ===
        logon_path = Path(logon_file)
        if not logon_path.exists():
            print(f"Warning: {logon_file} not found")
            return results
        
        logon_df = pd.read_csv(logon_file)
        logon_df.columns = [col.lower().strip() for col in logon_df.columns]
        
        if logon_df.empty:
            return results
        
        # Parse datetime
        if 'date' in logon_df.columns:
            logon_df['timestamp'] = pd.to_datetime(logon_df['date'], format='%m/%d/%Y %H:%M:%S', errors='coerce')
        elif 'timestamp' in logon_df.columns:
            logon_df['timestamp'] = pd.to_datetime(logon_df['timestamp'], errors='coerce')
        
        # Compute per-user logon statistics
        user_logons = logon_df.groupby('user').agg({
            'activity': 'count',
            'timestamp': ['min', 'max', 'nunique']
        }).reset_index()
        user_logons.columns = ['user', 'total_actions', 'first_seen', 'last_seen', 'unique_days']
        
        # Count failed logins (Logoff without Logon patterns)
        logoff_counts = logon_df[logon_df['activity'] == 'Logoff'].groupby('user').size().reset_index(name='logoff_count')
        logon_counts = logon_df[logon_df['activity'] == 'Logon'].groupby('user').size().reset_index(name='logon_count')
        
        user_logons = user_logons.merge(logoff_counts, on='user', how='left').fillna(0)
        user_logons = user_logons.merge(logon_counts, on='user', how='left').fillna(0)
        
        # Anomaly detection rules - optimized for CERT dataset
        user_logons['anomaly_score'] = 0
        user_logons['risk_level'] = 'Low'
        user_logons['anomaly'] = 0
        
        # Calculate statistics for rule thresholds
        total_actions_mean = user_logons['total_actions'].mean()
        total_actions_std = user_logons['total_actions'].std()
        logoff_count_mean = user_logons['logoff_count'].mean()
        logoff_count_std = user_logons['logoff_count'].std()
        
        # Rule 1: Unusual logoff without logon (potential intrusion)
        # If logoff_count is significantly higher than logon_count
        mask_unusual = user_logons['logoff_count'] > (user_logons['logon_count'] * 1.3)
        user_logons.loc[mask_unusual, 'anomaly_score'] += 3
        user_logons.loc[mask_unusual, 'risk_level'] = 'High'
        
        # Rule 2: Unusually HIGH login activity (statistical outlier)
        threshold_high = total_actions_mean + (2 * total_actions_std)
        mask_excessive = user_logons['total_actions'] > threshold_high
        user_logons.loc[mask_excessive, 'anomaly_score'] += 2
        user_logons.loc[mask_excessive, 'risk_level'] = 'High'
        
        # Rule 3: Unusually LOW login activity (statistical anomaly)
        threshold_low = total_actions_mean - (2 * total_actions_std)
        mask_low = (user_logons['total_actions'] > 0) & (user_logons['total_actions'] < threshold_low)
        user_logons.loc[mask_low, 'anomaly_score'] += 1
        
        # Rule 4: Excessive logoffs relative to logins
        mask_logoff_spike = user_logons['logoff_count'] > (logoff_count_mean + (1.5 * logoff_count_std))
        user_logons.loc[mask_logoff_spike, 'anomaly_score'] += 2
        user_logons.loc[mask_logoff_spike, 'risk_level'] = 'High'
        
        user_logons['anomaly'] = (user_logons['anomaly_score'] > 0).astype(int)
        
        # Mark high-risk users
        user_logons.loc[user_logons['anomaly_score'] >= 3, 'risk_level'] = 'High'
        user_logons.loc[(user_logons['anomaly_score'] >= 2) & (user_logons['risk_level'] == 'Low'), 'risk_level'] = 'Medium'
        
        # === DEVICE DATA ===
        device_path = Path(device_file)
        device_data = {}
        if device_path.exists():
            device_df = pd.read_csv(device_file)
            device_df.columns = [col.lower().strip() for col in device_df.columns]
            
            if not device_df.empty and 'user' in device_df.columns:
                device_stats = device_df.groupby('user').agg({
                    'activity': 'count',
                    'pc': 'nunique'
                }).reset_index()
                device_stats.columns = ['user', 'device_actions', 'unique_devices']
                device_data = dict(zip(device_stats['user'], device_stats[['device_actions', 'unique_devices']].values))
                
                # Flag users with unusual device patterns
                for user in device_stats[device_stats['unique_devices'] > 5]['user']:
                    mask = user_logons['user'] == user
                    if mask.any():
                        user_logons.loc[mask, 'anomaly_score'] += 1
                        user_logons.loc[mask, 'risk_level'] = 'Medium' if user_logons.loc[mask, 'risk_level'].values[0] == 'Low' else 'High'
        
        # === HTTP DATA ===
        http_path = Path(http_file)
        http_data = {}
        if http_path.exists():
            http_df = pd.read_csv(http_file, nrows=100000)  # Limit rows for performance
            http_df.columns = [col.lower().strip() for col in http_df.columns]
            
            if not http_df.empty and 'user' in http_df.columns:
                http_stats = http_df.groupby('user').agg({
                    'activity': 'count'
                }).reset_index()
                http_stats.columns = ['user', 'http_requests']
                http_data = dict(zip(http_stats['user'], http_stats['http_requests']))
                
                # Flag unusual HTTP activity
                avg_http = http_stats['http_requests'].mean()
                for user in http_stats[http_stats['http_requests'] > avg_http * 3]['user']:
                    mask = user_logons['user'] == user
                    if mask.any():
                        user_logons.loc[mask, 'anomaly_score'] += 2
                        user_logons.loc[mask, 'risk_level'] = 'High'
        
        # Build results
        results['users'] = []
        for _, row in user_logons.iterrows():
            user_record = {
                'user': row['user'],
                'total_actions': int(row['total_actions']),
                'logon_count': int(row['logon_count']),
                'logoff_count': int(row['logoff_count']),
                'unique_days': int(row['unique_days']),
                'device_actions': int(device_data.get(row['user'], (0, 0))[0]),
                'unique_devices': int(device_data.get(row['user'], (0, 0))[1]),
                'http_requests': int(http_data.get(row['user'], 0)),
                'anomaly_score': int(row['anomaly_score']),
                'risk_level': row['risk_level'],
                'anomaly': int(row['anomaly']),
                'first_seen': str(row['first_seen']),
                'last_seen': str(row['last_seen'])
            }
            results['users'].append(user_record)
            
            # Generate alerts for high-risk users
            if row['anomaly'] == 1:
                alert = {
                    'user': row['user'],
                    'severity': 'Critical' if row['risk_level'] == 'High' else 'Warning',
                    'message': f"User {row['user']} shows anomalous behavior: {row['anomaly_score']} risk factors detected",
                    'risk_level': row['risk_level'],
                    'timestamp': datetime.now().isoformat()
                }
                results['alerts'].append(alert)
        
        # Threat summary
        high_risk_users = len([u for u in results['users'] if u['risk_level'] == 'High'])
        anomaly_users = len([u for u in results['users'] if u['anomaly'] == 1])
        results['threat_summary'] = {
            'total_users_monitored': len(results['users']),
            'high_risk_users': high_risk_users,
            'anomalous_users': anomaly_users,
            'critical_alerts': len([a for a in results['alerts'] if a['severity'] == 'Critical']),
            'warning_alerts': len([a for a in results['alerts'] if a['severity'] == 'Warning'])
        }
        
        return results
        
    except Exception as e:
        print(f"Error processing CERT data: {e}")
        import traceback
        traceback.print_exc()
        return results
