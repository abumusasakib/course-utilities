# Separate features (X) and label (y)
X = df.drop(columns=['target'])
y = df['target'].values

# Partition using stratified split to preserve class proportions
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y
)

# Scale the train and test partitions
X_train_scaled, X_test_scaled = cleaner.scale_features(X_train, X_test)
print(f'Scaled training dataset features shape: {X_train_scaled.shape}')
print(f'Scaled test dataset features shape    : {X_test_scaled.shape}')
