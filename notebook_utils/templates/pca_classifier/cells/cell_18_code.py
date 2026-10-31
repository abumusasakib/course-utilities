# Construct comparative metrics summary
comparison = pd.DataFrame([
    {
        "model": "Base Regularised Logistic Regression",
        "features_count": 30,
        "accuracy": base_metrics['accuracy'],
        "precision": base_metrics['precision'],
        "recall": base_metrics['recall'],
        "specificity": base_metrics['specificity'],
        "f1_score": base_metrics['f1_score'],
        "auc_roc": base_metrics['auc_roc'],
        "training_latency_ms": base_latency
    },
    {
        "model": "PCA-Reduced Logistic Regression",
        "features_count": 6,
        "accuracy": pca_metrics['accuracy'],
        "precision": pca_metrics['precision'],
        "recall": pca_metrics['recall'],
        "specificity": pca_metrics['specificity'],
        "f1_score": pca_metrics['f1_score'],
        "auc_roc": pca_metrics['auc_roc'],
        "training_latency_ms": pca_latency
    }
])

# Export comparison report to CSV
comparison.to_csv(OUTPUT_DIR / 'model_comparison_summary.csv', index=False)
print(comparison)
