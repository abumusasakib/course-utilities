# Fit full PCA to retrieve variance spectrum
exp_var, cum_var = trainer.fit_pca(X_train_scaled)

# Plot Scree Plot and Cumulative Variance Curve
plt.figure(figsize=(10, 5))
plt.bar(range(1, len(exp_var) + 1), exp_var * 100, alpha=0.7, align='center', label='Individual Explained Variance', color='#1f77b4')
plt.step(range(1, len(cum_var) + 1), cum_var * 100, where='mid', label='Cumulative Explained Variance', color='#d62728', lw=2)
plt.ylabel('Percentage of Explained Variance (%)')
plt.xlabel('Principal Component Index')
plt.title('Scree Plot & Cumulative Explained Variance')
plt.axvline(x=6, color='grey', linestyle='--', label='k=6 Components (Threshold)')
plt.grid(True, linestyle=':', alpha=0.6)
plt.legend(loc='best')
plt.tight_layout()
plt.savefig(OUTPUT_DIR / 'scree_plot.png', dpi=300)
plt.close()

# Print variance statistics for the top 10 components
for i in range(10):
    print(f"PC{i+1}: Marginal = {exp_var[i]*100:.2f}% | Cumulative = {cum_var[i]*100:.2f}%")
