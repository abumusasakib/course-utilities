def load_transaction_dataset(filepath, max_transactions=None):
    """
    Loads space-separated transaction dataset (.dat or .txt format).
    """
    transactions = {}
    with open(filepath, 'r', encoding='utf-8') as f:
        for idx, line in enumerate(f):
            if max_transactions is not None and idx >= max_transactions:
                break
            stripped = line.strip()
            if not stripped or stripped.startswith('#') or stripped.startswith('@'):
                continue
            items = stripped.split()
            transactions[f"T{idx+1}"] = items
    return transactions

dataset_path = 'retail_sample.dat'
dataset = load_transaction_dataset(dataset_path)
print(f"✓ Loaded {len(dataset)} transactions from {dataset_path}")
sample_keys = list(dataset.keys())[:5]
for k in sample_keys:
    print(f"  {k}: {dataset[k][:10]}... ({len(dataset[k])} items)")