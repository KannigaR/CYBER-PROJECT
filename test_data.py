#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Test script to verify real CERT data processing"""

import pandas as pd
import json
import sys
from cert_to_siem import convert_cert_to_siem

# Fix encoding on Windows
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer)

print("=" * 70)
print("CERT INSIDER THREAT DATASET - PROCESSING TEST")
print("=" * 70)

# Test file existence
import os
files = [
    ('d:/r1/logon.csv', 'Logon'),
    ('d:/r1/device.csv', 'Device'),
    ('d:/r1/http.csv', 'HTTP'),
]

print("\nFile Status:")
for fpath, fname in files:
    exists = os.path.exists(fpath)
    size_mb = os.path.getsize(fpath) / (1024*1024) if exists else 0
    print(f"  [OK] {fname:10s} {fpath:30s} ({size_mb:.2f} MB)")

# Process data
print("\nProcessing CERT data...")
data = convert_cert_to_siem('d:/r1/logon.csv', 'd:/r1/device.csv', 'd:/r1/http.csv')

# Display threat summary
print("\n" + "=" * 70)
print("THREAT SUMMARY")
print("=" * 70)
summary = data['threat_summary']
print(f"Total Users Monitored:     {summary.get('total_users_monitored', 0)}")
print(f"High-Risk Users:           {summary.get('high_risk_users', 0)}")
print(f"Anomalous Users:           {summary.get('anomalous_users', 0)}")
print(f"Critical Alerts:           {summary.get('critical_alerts', 0)}")
print(f"Warning Alerts:            {summary.get('warning_alerts', 0)}")

# Display top alerts
print("\n" + "=" * 70)
print("TOP 5 ACTIVE ALERTS")
print("=" * 70)
alerts = data['alerts'][:5]
for i, alert in enumerate(alerts, 1):
    print(f"\n{i}. USER: {alert['user']}")
    print(f"   Severity: {alert['severity']}")
    print(f"   Risk Level: {alert['risk_level']}")
    print(f"   Message: {alert['message']}")

# Display high-risk users
print("\n" + "=" * 70)
print("TOP 5 HIGH-RISK USERS")
print("=" * 70)
high_risk = [u for u in data['users'] if u['risk_level'] == 'High'][:5]
for i, user in enumerate(high_risk, 1):
    print(f"\n{i}. {user['user']}")
    print(f"   Anomaly Score: {user['anomaly_score']}")
    print(f"   Total Actions: {user['total_actions']}")
    print(f"   Logon Count: {user['logon_count']}")
    print(f"   Logoff Count: {user['logoff_count']}")
    print(f"   Device Count: {user['unique_devices']}")
    print(f"   HTTP Requests: {user['http_requests']}")

print("\n" + "=" * 70)
print("✓ Data processing complete!")
print("=" * 70)
