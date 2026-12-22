df['composite_risk_score'] = 0.3 * df['mad_score_norm'] + 0.3 * df['iforest_score'] + 0.4 * df['dt_prob']

# Save corresponding plotting data in CSV
df[['transaction_id', 'composite_risk_score', 'fraud_flag']].to_csv(out_dir / 'composite_risk_distribution_data.csv', index=False)

plt.figure(figsize=(8, 5))
sns.histplot(data=df, x='composite_risk_score', hue='fraud_flag', bins=30, kde=True, multiple='stack')
plt.title('Distribution of Composite Risk Scores by Class')
plt.xlabel('Composite Risk Score')
plt.ylabel('Count')
plt.savefig(out_dir / 'composite_risk_distribution.png', dpi=150)
plt.savefig(out_dir / 'composite_risk_distribution.svg')
plt.show()
