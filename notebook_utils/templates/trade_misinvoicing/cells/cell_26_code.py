import json
# A. run_metadata.json
meta = {
    'df_csv_rows': len(df),
    'df_xl_rows': 0,
    'loaded_via': 'csv',
    'model_comparison': [
        {'model': 'Robust Z-Score (MAD)', 'accuracy': float(evaluator.metrics(y_sup[test_idx], df['mad_score_norm'].values[test_idx])['accuracy'])},
        {'model': 'Custom Isolation Forest', 'accuracy': float(evaluator.metrics(y_sup[test_idx], df['iforest_score'].values[test_idx])['accuracy'])},
        {'model': 'Custom Decision Tree', 'accuracy': float(evaluator.metrics(y_sup[test_idx], df['dt_prob'].values[test_idx])['accuracy'])},
        {'model': 'Composite Ensemble', 'accuracy': float(evaluator.metrics(y_sup[test_idx], df['composite_risk_score'].values[test_idx])['accuracy'])}
    ],
    'group_thresholding': {
        'target_recall': TARGET_RECALL,
        'operational_threshold': OPERATIONAL_THRESHOLD,
        'generated_at': datetime.datetime.now(datetime.timezone.utc).isoformat()
    }
}
with open(out_dir / 'run_metadata.json', 'w') as f:
    json.dump(meta, f, indent=2)
print('Saved run_metadata.json')

# B. data_quality_report.csv, json, xml
dq_df = pd.DataFrame([{
    'dataset': 'trade_settlement',
    'duplicate_id_count': int(df['transaction_id'].duplicated().sum()),
    'invalid_date_count': 0,
    'ai_score_out_of_range_count': int(((df['anomaly_score'] < 0) | (df['anomaly_score'] > 1)).sum()),
    'missing_critical_fields_count': int(df[['transaction_id', 'trade_value_usd', 'commodity']].isnull().sum().sum())
}])
dq_df.to_csv(out_dir / 'data_quality_report.csv', index=False)
dq_df.to_json(out_dir / 'data_quality_report.json', orient='records', indent=2)
dq_df.to_xml(out_dir / 'data_quality_report.xml', index=False)
print('Saved data_quality_report in CSV, JSON, XML')

# C. model_comparison_summary.csv, json, xml
y_true = y_sup[test_idx]
m1 = evaluator.metrics(y_true, (df['mad_score_norm'].values[test_idx] >= OPERATIONAL_THRESHOLD).astype(int))
m2 = evaluator.metrics(y_true, (df['iforest_score'].values[test_idx] >= OPERATIONAL_THRESHOLD).astype(int))
m3 = evaluator.metrics(y_true, (df['dt_prob'].values[test_idx] >= OPERATIONAL_THRESHOLD).astype(int))
m4 = evaluator.metrics(y_true, (df['composite_risk_score'].values[test_idx] >= OPERATIONAL_THRESHOLD).astype(int))

model_cmp = pd.DataFrame([
    {'model': 'Robust Z-Score (MAD)', 'accuracy': m1['accuracy'], 'precision': m1['precision'], 'recall': m1['recall'], 'specificity': m1['specificity'], 'f1': m1['f1'], 'f2_score': m1['f2']},
    {'model': 'Custom Isolation Forest', 'accuracy': m2['accuracy'], 'precision': m2['precision'], 'recall': m2['recall'], 'specificity': m2['specificity'], 'f1': m2['f1'], 'f2_score': m2['f2']},
    {'model': 'Custom Decision Tree', 'accuracy': m3['accuracy'], 'precision': m3['precision'], 'recall': m3['recall'], 'specificity': m3['specificity'], 'f1': m3['f1'], 'f2_score': m3['f2']},
    {'model': 'Composite Ensemble', 'accuracy': m4['accuracy'], 'precision': m4['precision'], 'recall': m4['recall'], 'specificity': m4['specificity'], 'f1': m4['f1'], 'f2_score': m4['f2']}
])
model_cmp.to_csv(out_dir / 'model_comparison_summary.csv', index=False)
model_cmp.to_json(out_dir / 'model_comparison_summary.json', orient='records', indent=2)
model_cmp.to_xml(out_dir / 'model_comparison_summary.xml', index=False)
print('Saved model_comparison_summary in CSV, JSON, XML')

# D. group_thresholds_target_recall.csv, json, xml
group_thresholds_map = {}
group_records = []
for comm in df['commodity'].unique():
    group_df = df[df['commodity'] == comm]
    pos_scores = group_df[group_df['fraud_flag'] == 1]['composite_risk_score'].values
    if len(pos_scores) > 0:
        pos_scores.sort()
        target_tp = int(np.ceil(TARGET_RECALL * len(pos_scores)))
        threshold_idx = max(0, len(pos_scores) - target_tp)
        rec_thr = float(pos_scores[threshold_idx])
    else:
        rec_thr = OPERATIONAL_THRESHOLD
    group_thresholds_map[comm] = rec_thr
    # Calculate achievements at this recommended threshold
    group_pred_series = (group_df['composite_risk_score'] >= rec_thr).astype(int)
    m = evaluator.metrics(group_df['fraud_flag'].values, group_pred_series.values)
    group_records.append({
        'group_col': 'commodity',
        'group': comm,
        'n_transactions': len(group_df),
        'n_positive': len(pos_scores),
        'group_TP': int(np.sum((group_df['fraud_flag'] == 1) & (group_df['composite_risk_score'] >= rec_thr))),
        'recommended_threshold': rec_thr,
        'achieved_recall': m['recall'],
        'note': 'OK' if len(pos_scores) > 0 else 'no_positive_examples'
    })
group_thr_df = pd.DataFrame(group_records)
group_thr_df.to_csv(out_dir / 'group_thresholds_target_recall.csv', index=False)
group_thr_df.to_json(out_dir / 'group_thresholds_target_recall.json', orient='records', indent=2)
group_thr_df.to_xml(out_dir / 'group_thresholds_target_recall.xml', index=False)
print('Saved group_thresholds_target_recall in CSV, JSON, XML')

# E. scored_with_group_thresholds.csv, json, xml
df['group_threshold'] = df['commodity'].map(group_thresholds_map)
df['global_pred'] = (df['composite_risk_score'] >= OPERATIONAL_THRESHOLD).astype(int)
df['group_pred'] = (df['composite_risk_score'] >= df['group_threshold']).astype(int)
df['changed_by_group_threshold'] = df['global_pred'] != df['group_pred']

scored_df = pd.DataFrame({
    '_score_used': df['composite_risk_score'],
    'global_pred': df['global_pred'],
    'group_threshold': df['group_threshold'],
    'threshold_source': 'commodity',
    'group_pred': df['group_pred'],
    'changed_by_group_threshold': df['changed_by_group_threshold']
})
scored_df.to_csv(out_dir / 'scored_with_group_thresholds.csv', index=False)
scored_df.to_json(out_dir / 'scored_with_group_thresholds.json', orient='records', indent=2)
scored_df.to_xml(out_dir / 'scored_with_group_thresholds.xml', index=False)
print('Saved scored_with_group_thresholds in CSV, JSON, XML')

# F. dashboard_group_impacts.csv, json, xml
dash_group_records = []
for comm in df['commodity'].unique():
    mask = df['commodity'] == comm
    n_c = len(df[mask])
    affected = int(df[mask]['changed_by_group_threshold'].sum())
    rec_thr = group_thresholds_map[comm]
    additional = int(((df[mask]['composite_risk_score'] >= rec_thr) & (df[mask]['composite_risk_score'] < OPERATIONAL_THRESHOLD)).sum())
    removed = int(((df[mask]['composite_risk_score'] < rec_thr) & (df[mask]['composite_risk_score'] >= OPERATIONAL_THRESHOLD)).sum())
    dash_group_records.append({
        'group_col': 'commodity',
        'group': comm,
        'n_transactions': n_c,
        'affected_transactions': affected,
        'additional_shortlisted': additional,
        'removed_shortlisted': removed,
        'fp_change': float(additional - removed),
        'recommended_action': 'apply_group_threshold',
        'alert': ''
    })
dash_group_df = pd.DataFrame(dash_group_records)
dash_group_df.to_csv(out_dir / 'dashboard_group_impacts.csv', index=False)
dash_group_df.to_json(out_dir / 'dashboard_group_impacts.json', orient='records', indent=2)
dash_group_df.to_xml(out_dir / 'dashboard_group_impacts.xml', index=False)
print('Saved dashboard_group_impacts in CSV, JSON, XML')

# G. dashboard_one_page.csv, json, xml
dash_one = pd.DataFrame([{
    'run_utc': datetime.datetime.now(datetime.timezone.utc).isoformat() + 'Z',
    'target_recall': TARGET_RECALL,
    'operational_threshold': OPERATIONAL_THRESHOLD,
    'n_total_transactions': len(df),
    'n_transactions_affected': int(df['changed_by_group_threshold'].sum())
}])
dash_one.to_csv(out_dir / 'dashboard_one_page.csv', index=False)
dash_one.to_json(out_dir / 'dashboard_one_page.json', orient='records', indent=2)
dash_one.to_xml(out_dir / 'dashboard_one_page.xml', index=False)
print('Saved dashboard_one_page in CSV, JSON, XML')
