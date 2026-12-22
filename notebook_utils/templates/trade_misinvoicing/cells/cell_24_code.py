fprs, tprs, auc_score = evaluator.compute_roc_auc(y_sup[test_idx], df['composite_risk_score'].values[test_idx])
print(f'Scratch Area Under the Curve (AUC): {auc_score:.4f}')

# Save corresponding plotting data in CSV
pd.DataFrame({'fpr': fprs, 'tpr': tprs}).to_csv(out_dir / 'roc_curve_data.csv', index=False)

plt.figure(figsize=(8, 6))
plt.plot(fprs, tprs, color='darkorange', lw=2, label=f'ROC curve (AUC = {auc_score:.4f})')
plt.plot([0, 1], [0, 1], color='navy', lw=2, linestyle='--')
plt.xlim([0.0, 1.0])
plt.ylim([0.0, 1.05])
plt.xlabel('False Positive Rate (FPR)')
plt.ylabel('True Positive Rate (TPR)')
plt.title('Receiver Operating Characteristic (ROC) Curve from Scratch')
plt.legend(loc='lower right')
plt.savefig(out_dir / 'roc_curve.png', dpi=150)
plt.savefig(out_dir / 'roc_curve.svg')
plt.show()
