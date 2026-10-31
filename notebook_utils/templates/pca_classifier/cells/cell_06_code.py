# Separate features from target classes
X_raw = df.drop(columns=['target'])

# Instantiate DataCleaner to execute adequacy diagnostics
cleaner = DataCleaner()
res = cleaner.calculate_adequacy_diagnostics(df)
kmo_overall = res['kmo_score']
chi2 = res['bartlett_chi2']
df_val = res['bartlett_df']
p_val = res['bartlett_p_value']

print('=== SUITABILITY DIAGNOSTIC RESULTS ===')
print(f'Overall KMO Index       : {kmo_overall:.4f} (Meritorious > 0.8)')
print(f'Bartlett Chi-Square     : {chi2:.2f}')
print(f'Bartlett Degrees of Free: {df_val}')
print(f'Bartlett p-value        : {p_val:.4f} (Significant < 0.05)')

# Save suitability metrics for auditing and metadata generation
diagnostics = {
    'bartlett_chi2': float(chi2),
    'bartlett_df': int(df_val),
    'bartlett_p_value': float(p_val),
    'kmo_score': float(kmo_overall)
}
with open(OUTPUT_DIR / 'kmo_bartlett_results.json', 'w') as f:
    json.dump(diagnostics, f, indent=4)
