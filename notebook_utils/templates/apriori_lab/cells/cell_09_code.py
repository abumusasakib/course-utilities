def run_trie_apriori(transactions, min_sup):
    """
    Executes Bodon's Trie-based Apriori algorithm.
    """
    start_time = time.perf_counter()
    num_trans = len(transactions)
    min_count = max(1, int(min_sup * num_trans)) if isinstance(min_sup, float) and min_sup <= 1.0 else min_sup

    # Pre-sort unique items per transaction for simultaneous traversal
    sorted_db = [sorted(set(items)) for items in transactions.values()]

    # Step 1: Count frequent 1-itemsets
    item_counts = defaultdict(int)
    for items in sorted_db:
        for item in items:
            item_counts[item] += 1

    frequent_1 = {item: cnt for item, cnt in item_counts.items() if cnt >= min_count}
    if not frequent_1:
        return {"frequent_itemsets": {}, "runtime_ms": 0.0, "algorithm": "Trie-Apriori", "root": AprioriTrieNode()}

    all_frequent = {(item,): cnt for item, cnt in frequent_1.items()}

    # Build root node with 1-itemset children
    root = AprioriTrieNode()
    for item in sorted(frequent_1.keys()):
        root.add_child(item, count=frequent_1[item])

    k = 2
    current_L = set(all_frequent.keys())

    while True:
        # Generate candidates at depth k by joining sibling pairs under common (k-2) prefixes
        candidate_leaves = []

        def generate_candidates(node, current_prefix, depth):
            if depth == k - 2:
                child_items = sorted(node.children.keys())
                n_children = len(child_items)
                for i in range(n_children):
                    item1 = child_items[i]
                    child1 = node.children[item1]
                    for j in range(i + 1, n_children):
                        item2 = child_items[j]
                        cand_tuple = current_prefix + (item1, item2)
                        # Subset check directly using current_L
                        subsets = itertools.combinations(cand_tuple, k - 1)
                        if all(sub in current_L for sub in subsets):
                            cand_leaf = child1.add_child(item2, count=0)
                            candidate_leaves.append((cand_tuple, cand_leaf))
            else:
                for item, child in node.children.items():
                    generate_candidates(child, current_prefix + (item,), depth + 1)

        generate_candidates(root, (), 0)

        if not candidate_leaves:
            break

        # Simultaneous support counting
        for t_items in sorted_db:
            root.count_transaction(t_items, start_idx=0, depth=0, target_depth=k)

        # Check support and keep frequent candidates
        next_L = {}
        for cand_tuple, cand_leaf in candidate_leaves:
            if cand_leaf.count >= min_count:
                next_L[cand_tuple] = cand_leaf.count
                all_frequent[cand_tuple] = cand_leaf.count

        # Dead-end branch pruning at depth k
        def prune_infrequent(node, depth):
            if depth == k - 1:
                to_del = [item for item, child in node.children.items() if child.count < min_count]
                for item in to_del:
                    del node.children[item]
            else:
                for child in node.children.values():
                    prune_infrequent(child, depth + 1)

        prune_infrequent(root, 0)

        if not next_L:
            break

        current_L = set(next_L.keys())
        k += 1

    elapsed_ms = (time.perf_counter() - start_time) * 1000
    return {"frequent_itemsets": all_frequent, "runtime_ms": elapsed_ms, "algorithm": "Trie-Apriori", "root": root}

res_trie = run_trie_apriori(dataset, min_sup=0.02)
print(f"Trie-Apriori:    {len(res_trie['frequent_itemsets'])} frequent patterns mined in {res_trie['runtime_ms']:.2f} ms")