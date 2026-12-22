# High-Dimensional Diagnostic Classification of Breast Cancer Using PCA & Regularized Logistic Regression
**Student:** Abu Musa Sakib | **Course:** CSE 903 | **Roll No:** 10034

---

### Pipeline Overview
This Jupyter Notebook implements a complete, end-to-end Machine Learning pipeline to analyze high-dimensional clinical pathology features extracted from fine-needle aspirates (FNA) of breast masses. The goal is to perform binary diagnosis classification (Malignant vs. Benign).

Pathology datasets often present significant feature redundancy (multicollinearity) due to the physical dependencies among geometric attributes (e.g. area, perimeter, and radius of cell nuclei). To mitigate this challenge, this pipeline executes unsupervised dimensionality reduction using **Principal Component Analysis (PCA)** and trains L2-regularized **Logistic Regression** classifiers to investigate the mathematical and computational trade-offs in classification accuracy and training latencies.

The code follows a clean, modular Object-Oriented Programming (OOP) design, where key processing steps are encapsulated in the `src` package to guarantee reusability and transparency.

### Concepts used in the Notebook:
- **Dimensionality Reduction & Eigendecomposition:** SVD-aligned Principal Component Analysis, focusing on covariance matrix eigendecomposition and SVD relations.
- **Data Standardization & Distributions:** Continuous Probability Distributions, detailing normal distributions and Z-score standardizations.
- **Regularization & Estimation Landscapes:** Maximum Likelihood Estimation / Hypothesis Testing, explaining regularized classifier estimation landscapes.