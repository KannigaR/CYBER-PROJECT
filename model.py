from sklearn.ensemble import IsolationForest

def train_and_detect(features):
    model = IsolationForest(contamination=0.2, random_state=42)
    predictions = model.fit_predict(features[['total_actions', 'failed_logins']])

    features['anomaly'] = predictions
    return features
