evaluator = ModelEvaluator()
jaccard_fraud_settlement = evaluator.jaccard_similarity(df['fraud_flag'].values, df['settlement_failure'].values)
print(f'Jaccard Similarity (Fraud Flag vs Settlement Failure): {jaccard_fraud_settlement:.4f}')
