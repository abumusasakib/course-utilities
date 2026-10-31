# Scatter plot of first two components
plt.figure(figsize=(8, 6))
for target, color, label in zip([0, 1], ['#ff7f0e', '#1f77b4'], ['Malignant (0)', 'Benign (1)']):
    idx = y_train == target
    plt.scatter(X_train_pca[idx, 0], X_train_pca[idx, 1], c=color, label=label, alpha=0.7, edgecolors='none')
plt.xlabel('First Principal Component (PC1)')
plt.ylabel('Second Principal Component (PC2)')
plt.title('PCA 2D Projection of Breast Cancer Feature Space')
plt.legend()
plt.grid(True, linestyle=':', alpha=0.6)
plt.tight_layout()
plt.savefig(OUTPUT_DIR / 'pca_projection_2d.png', dpi=300)
plt.close()
