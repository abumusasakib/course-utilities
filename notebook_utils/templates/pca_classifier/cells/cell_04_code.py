import os
import pandas as pd
from sklearn.datasets import load_breast_cancer

# Determine data directory relative to notebooks path
data_dir = '../data'
os.makedirs(data_dir, exist_ok=True)

# Load diagnostic dataset from scikit-learn packages
cancer = load_breast_cancer()
df = pd.DataFrame(cancer.data, columns=cancer.feature_names)
df['target'] = cancer.target

# Save to CSV file for subsequent pipeline compatibility
csv_path = os.path.join(data_dir, "breast_cancer.csv")
df.to_csv(csv_path, index=False)
print("Dataset fetched and saved successfully to:", csv_path)

# Load raw dataset via our custom DataLoader
loader = DataLoader(csv_path)
df = loader.load()

# Profile structural characteristics of the raw dataset
print(f'Dataset loaded successfully!')
print(f'Total observations (rows): {df.shape[0]}')
print(f'Total features (columns): {df.shape[1]}')
print(f'Target distribution: Malignant (0) = {np.sum(df["target"]==0)}, Benign (1) = {np.sum(df["target"]==1)}')

# Verify completeness by checking null counts
null_counts = df.isnull().sum().sum()
print(f'Total missing values in dataset: {null_counts}')
df.head()
