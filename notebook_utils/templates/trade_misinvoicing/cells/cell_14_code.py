# Compute correlation between Import and Export Values
corr = df[['trade_value_usd', 'export_value_usd']].corr().iloc[0, 1]
print(f'Bivariate Correlation (Import vs Export): {corr:.4f}')

# Save corresponding plotting data in CSV
df[['transaction_id', 'export_value_usd', 'trade_value_usd', 'fraud_flag']].to_csv(out_dir / 'mirror_analysis_data.csv', index=False)

# Scatter plot demonstrating Mirror Analysis values gap
plt.figure(figsize=(8, 5))
sns.scatterplot(data=df, x='export_value_usd', y='trade_value_usd', hue='fraud_flag', alpha=0.7)
plt.title('Mirror Analysis: Import vs Export Values (Global Value Gap)')
plt.xlabel('Export Value (USD)')
plt.ylabel('Import Value (USD)')
plt.savefig(out_dir / 'mirror_analysis.png', dpi=150)
plt.savefig(out_dir / 'mirror_analysis.svg')
plt.show()
