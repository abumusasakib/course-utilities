# Project data onto 6 components and train model
X_train_pca, X_test_pca = trainer.project_data(X_train_scaled, X_test_scaled, n_components=6)
pca_model, pca_latency, pca_iters = trainer.train_classifier(X_train_pca, y_train)
pca_metrics = evaluator.evaluate(pca_model, X_test_pca, y_test)

print('=== PCA-REDUCED MODEL METRICS (6 COMPONENTS) ===')
print(f"Accuracy                  : {pca_metrics['accuracy']*100:.2f}%")
print(f"Recall / Sensitivity      : {pca_metrics['recall']*100:.2f}%")
print(f"Specificity               : {pca_metrics['specificity']*100:.2f}%")
print(f"Solver Iterations         : {pca_iters}")
print(f"Training Latency          : {pca_latency:.4f} ms")
