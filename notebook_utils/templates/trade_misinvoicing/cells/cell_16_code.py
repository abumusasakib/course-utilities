# 1. Unit Price calculation
df['unit_price'] = df['trade_value_usd'] / df['quantity']

# 2. Price Deviation from peer commodity median
medians = df.groupby('commodity')['unit_price'].transform('median')
df['price_dev_median'] = df['unit_price'] - medians

# 3. Weight to Value Ratio
df['weight_value_ratio'] = df['net_weight'] / df['trade_value_usd']

# 4. Corridor Risk (historic fraud rate per country pair)
corridor_stats = df.groupby(['origin_country', 'destination_country'])['fraud_flag'].mean().reset_index()
corridor_stats.rename(columns={'fraud_flag': 'corridor_risk_score'}, inplace=True)
df = df.merge(corridor_stats, on=['origin_country', 'destination_country'], how='left')

# 5. Settlement Failure Flag (Smart Contract or MQTT receipt latencies)
df['settlement_failure'] = ((df['smart_contract_status'] == False) | (df['mqtt_confirmation_received'] == False)).astype(int)

df.head()
