top_anomalies = df.sort_values(by='composite_risk_score', ascending=False).head(5)
print('================ TOP 5 RISK SCORING TRANSITION AUDIT TRAIL ================')
for idx, row in top_anomalies.iterrows():
    rationale = f"Transaction {row['transaction_id']} from {row['origin_country']} to {row['destination_country']} [Commodity: {row['commodity']}] " \
                f"has a high Composite Risk Score of {row['composite_risk_score']:.4f}. "
    
    indicators = []
    if row['mad_score_norm'] > 0.6:
        indicators.append(f"Significant Price Deviation (MAD Z-Score: {row['mad_score']:.2f})")
    if row['iforest_score'] > 0.6:
        indicators.append(f"Nominal corridor configuration isolated by Isolation Forest (Score: {row['iforest_score']:.2f})")
    if row['settlement_failure'] == 1:
        indicators.append("IoT or Blockchain Smart Contract Validation Failure observed")
    if row['weight_value_ratio'] < 0.01:
        indicators.append("Illogical weight-to-value ratio matching Phantom Shipping profiles")
        
    if indicators:
        rationale += "Risk indicators: " + "; ".join(indicators) + "."
    else:
        rationale += "Risk driven by generalized features."
    print(rationale)
    print('-' * 80)
