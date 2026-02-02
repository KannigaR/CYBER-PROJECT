def generate_alerts(results):
    alerts = []
    for _, row in results.iterrows():
        if row['anomaly'] == -1:
            alerts.append(f"⚠️ Anomalous behavior detected for user: {row['user']}")
    return alerts

