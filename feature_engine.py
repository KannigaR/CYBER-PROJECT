import pandas as pd

def extract_features(log_file):
    df = pd.read_csv(log_file)

    features = df.groupby('user').agg({
        'action': 'count',
        'status': lambda x: (x == 'failed').sum()
    }).reset_index()

    features.columns = ['user', 'total_actions', 'failed_logins']
    return features
