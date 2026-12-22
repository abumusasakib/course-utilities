trainer = ModelTrainer(seed=42)

# A. Robust Z-score (MAD)
df['mad_score'] = trainer.train_mad_score(df['price_dev_median'])
df['mad_score_norm'] = (df['mad_score'] - df['mad_score'].min()) / (df['mad_score'].max() - df['mad_score'].min() + 1e-9)

# B. Custom Isolation Forest
if_features = ['price_dev_median', 'global_value_gap', 'corridor_risk_score']
X_if = df[if_features].values
iforest = trainer.train_iforest(X_if, n_estimators=50, max_samples=256, max_depth=8)
df['iforest_score'] = iforest.compute_anomaly_score(X_if)

# C. Custom Decision Tree
supervised_features = ['trade_value_usd', 'price_dev_median', 'weight_value_ratio', 'corridor_risk_score', 'settlement_failure']
X_sup = df[supervised_features].values
y_sup = df['fraud_flag'].values

# Split dataset manually into train (80%) and test (20%) sets
split_idx = int(len(df) * 0.8)
indices = np.arange(len(df))
np.random.shuffle(indices)
train_idx, test_idx = indices[:split_idx], indices[split_idx:]

# Train decision tree classifier
dt_model = trainer.train_dt(X_sup[train_idx], y_sup[train_idx], max_depth=5, min_samples_split=20)
df['dt_prob'] = dt_model.predict_proba(X_sup)

print('All custom models trained successfully!')
