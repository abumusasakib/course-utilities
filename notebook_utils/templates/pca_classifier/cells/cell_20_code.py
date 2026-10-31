# Upscale training set 100x by tiling
X_train_large = np.tile(X_train_scaled, (100, 1))
y_train_large = np.tile(y_train, 100)

print(f'Upscaled training dataset shape: {X_train_large.shape}')

# Train baseline model on upscaled dataset
_, large_base_latency, large_base_iters = trainer.train_classifier(X_train_large, y_train_large)
print(f'Upscaled Baseline Training Latency (30 features): {large_base_latency:.4f} ms (Iterations: {large_base_iters})')

# Train PCA model on upscaled dataset (using 6 components projection)
X_train_large_pca = trainer.pca_reduced.transform(X_train_large)
_, large_pca_latency, large_pca_iters = trainer.train_classifier(X_train_large_pca, y_train_large)
print(f'Upscaled PCA-reduced Training Latency (6 components): {large_pca_latency:.4f} ms (Iterations: {large_pca_iters})')
print(f'Upscaled Speedup Ratio: {large_base_latency / large_pca_latency:.2f}x Speedup')

# Save results for verification in report
bench_results = {
    'large_base_latency': float(large_base_latency),
    'large_pca_latency': float(large_pca_latency),
    'large_speedup': float(large_base_latency / large_pca_latency),
    'base_iters': int(base_iters),
    'pca_iters': int(pca_iters),
    'large_base_iters': int(large_base_iters),
    'large_pca_iters': int(large_pca_iters)
}
with open(OUTPUT_DIR / 'scalability_benchmark_results.json', 'w') as f:
    json.dump(bench_results, f, indent=4)

# Plot and save Scalability Benchmark comparison
fig, axes = plt.subplots(1, 2, figsize=(12, 5))

# Subplot 1: Solver Iteration Comparison
labels = ['Normal (455 samples)', 'Upscaled (45,500 samples)']
base_iters_list = [base_iters, large_base_iters]
pca_iters_list = [pca_iters, large_pca_iters]
x = np.arange(len(labels))
width = 0.35

axes[0].bar(x - width/2, base_iters_list, width, label='Baseline (30 features)', color='#ff7f0e')
axes[0].bar(x + width/2, pca_iters_list, width, label='PCA-reduced (6 components)', color='#1f77b4')
axes[0].set_ylabel('Solver Iterations to Converge')
axes[0].set_title('Optimization Convergence (Solver Iterations)')
axes[0].set_xticks(x)
axes[0].set_xticklabels(labels)
axes[0].legend()
axes[0].grid(True, linestyle=':', alpha=0.6)

# Subplot 2: Training Latency Comparison (Log Scale)
base_latency_list = [base_latency, large_base_latency]
pca_latency_list = [pca_latency, large_pca_latency]

axes[1].bar(x - width/2, base_latency_list, width, label='Baseline (30 features)', color='#ff7f0e')
axes[1].bar(x + width/2, pca_latency_list, width, label='PCA-reduced (6 components)', color='#1f77b4')
axes[1].set_yscale('log')
axes[1].set_ylabel('Training Latency (ms) [Log Scale]')
axes[1].set_title('Computational Latency (Training Speed)')
axes[1].set_xticks(x)
axes[1].set_xticklabels(labels)
axes[1].legend()
axes[1].grid(True, linestyle=':', alpha=0.6)

plt.suptitle('Optimization Efficiency & Computational Latency Scaling Comparison')
plt.tight_layout()
plt.savefig(OUTPUT_DIR / 'scalability_benchmark.png', dpi=300)
plt.close()
