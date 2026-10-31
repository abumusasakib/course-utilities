# Instantiate trainer and evaluator modules
trainer = ModelTrainer(random_state=42)
evaluator = ModelEvaluator()

# Train regularised baseline model and compute training latency
base_model, base_latency, base_iters = trainer.train_classifier(X_train_scaled, y_train)
base_metrics = evaluator.evaluate(base_model, X_test_scaled, y_test)

print('=== BASELINE MODEL METRICS (30 FEATURES) ===')
print(f"Accuracy                  : {base_metrics['accuracy']*100:.2f}%")
print(f"Recall / Sensitivity      : {base_metrics['recall']*100:.2f}%")
print(f"Specificity               : {base_metrics['specificity']*100:.2f}%")
print(f"Solver Iterations         : {base_iters}")
print(f"Training Latency          : {base_latency:.4f} ms")
