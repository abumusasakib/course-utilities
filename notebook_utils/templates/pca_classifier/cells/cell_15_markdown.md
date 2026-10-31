## 8. PCA 2D Clustering Visualizer
We plot the first two principal components (PC1 and PC2) on a scatter plot, coloring points by target labels (Malignant vs. Benign) to visualize cluster separation in the reduced 2D space.
- **PC1 (x-axis):** Captures nuclear size, density, and thickness characteristics (e.g. radius, area, perimeter, and concavity). Malignant samples (orange) are concentrated on the positive side, and benign samples (blue) on the negative side.
- **PC2 (y-axis):** Captures contour irregularity and texture smoothness (e.g. symmetry, fractal dimension).
The scatter plot displays a clear decision boundary, proving that the reduced 2D subspace retains enough diagnostic signal to render the classes linearly separable.