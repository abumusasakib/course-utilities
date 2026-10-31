def run_classic_apriori(transactions, min_sup):
    """
    Executes classic Apriori algorithm with level-wise candidate generation & test.
    """
    start_time = time.perf_counter()
    num_trans = len(transactions)
    min_count = max(1, int(min_sup * num_trans)) if isinstance(min_sup, float) and min_sup <= 1.0 else min_sup

    # 1-itemset support counting
    item_counts = defaultdict(int)
    for tid, items in transactions.items():
        for item in set(items):
            item_counts[item] += 1

    current_L = {(k,): v for k, v in item_counts.items() if v >= min_count}
    all_frequent = dict(current_L)
    k = 2

    while current_L:
        prev_keys = sorted(current_L.keys())
        candidates = []
        n_prev = len(prev_keys)
        for i in range(n_prev):
            for j in range(i + 1, n_prev):
                itemset1, itemset2 = prev_keys[i], prev_keys[j]
                if itemset1[:k-2] == itemset2[:k-2]:
                    new_cand = tuple(sorted(set(itemset1).union(set(itemset2))))
                    if new_cand not in candidates:
                        candidates.append(new_cand)

        # Prune step
        pruned_candidates = []
        for cand in candidates:
            subsets = itertools.combinations(cand, k - 1)
            if all(tuple(sorted(sub)) in current_L for sub in subsets):
                pruned_candidates.append(cand)

        # Count support across all transactions
        cand_counts = defaultdict(int)
        cand_sets = [set(cand) for cand in pruned_candidates]
        for tid, items in transactions.items():
            t_set = set(items)
            for i, c_set in enumerate(cand_sets):
                if c_set.issubset(t_set):
                    cand_counts[pruned_candidates[i]] += 1

        next_L = {c: cnt for c, cnt in cand_counts.items() if cnt >= min_count}
        all_frequent.update(next_L)
        current_L = next_L
        k += 1

    elapsed_ms = (time.perf_counter() - start_time) * 1000
    return {"frequent_itemsets": all_frequent, "runtime_ms": elapsed_ms, "algorithm": "Classic Apriori"}

res_classic = run_classic_apriori(dataset, min_sup=0.02)
print(f"Classic Apriori: {len(res_classic['frequent_itemsets'])} frequent patterns mined in {res_classic['runtime_ms']:.2f} ms")