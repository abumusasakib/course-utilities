**Student:** Abu Musa Sakib | **Course:** CSE 904
---
### Pipeline Overview
This notebook implements a complete end-to-end Machine Learning pipeline to detect **Trade-Based Money Laundering (TBML)**, specifically focusing on **Over-Invoicing, Under-Invoicing, Phantom Shipping**, and **Smart Contract Settlement Failures**.

The code is modularized into the `src` package, using an Object-Oriented Programming (OOP) design. In compliance with financial regulations and auditability standards, all models (Robust Z-Score/MAD, Custom Isolation Forest, and Custom Decision Trees) are **implemented from scratch** to guarantee complete transparency and interpretability.

### Syllabus & Slide References:
- **Performance Evaluation:** Grounded in formulas and concepts from **Lecture Slide 3: Performance Metrics** (Accuracy, Precision, Recall, Specificity, F1-Score, F2-Score, and ROC/AUC curves).
- **Decision Tree splits:** Trained utilizing the **Gini Impurity** index defined in **Lecture Slide 7: KNN & Decision Trees**.
