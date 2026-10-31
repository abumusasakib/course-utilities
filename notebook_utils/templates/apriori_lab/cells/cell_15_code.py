thresholds = [0.03, 0.025, 0.02, 0.015]
classic_times = []
trie_times = []
pattern_counts = []

print(f"{'min_sup':<10} | {'Patterns':<10} | {'Classic (ms)':<15} | {'Trie (ms)':<15} | {'Speedup':<10}")
print("-" * 68)

for sup in thresholds:
    c_res = run_classic_apriori(dataset, min_sup=sup)
    t_res = run_trie_apriori(dataset, min_sup=sup)
    
    c_time = c_res["runtime_ms"]
    t_time = t_res["runtime_ms"]
    speedup = c_time / t_time if t_time > 0 else 1.0
    n_pats = len(t_res["frequent_itemsets"])
    
    classic_times.append(c_time)
    trie_times.append(t_time)
    pattern_counts.append(n_pats)
    
    print(f"{sup:<10.3f} | {n_pats:<10} | {c_time:<15.2f} | {t_time:<15.2f} | {speedup:<9.2f}x")