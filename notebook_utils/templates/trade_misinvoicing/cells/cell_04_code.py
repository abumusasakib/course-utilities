# Specify path to primary CSV file
dataset_path = 'data/trade_settlement_dataset.csv'
if not os.path.exists(dataset_path):
    dataset_path = '../data/trade_settlement_dataset.csv'
if not os.path.exists(dataset_path):
    dataset_path = 'trade_settlement_dataset.csv' # fallback

# Load raw dataset via our custom DataLoader
loader = DataLoader(dataset_path)
df = loader.load()
print(f'Dataset loaded successfully! Total records: {len(df)}, Features: {len(df.columns)}')
df.head()
