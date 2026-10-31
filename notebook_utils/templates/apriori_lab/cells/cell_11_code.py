classic_sets = set(res_classic["frequent_itemsets"].keys())
trie_sets = set(res_trie["frequent_itemsets"].keys())

is_identical = (classic_sets == trie_sets)
print(f"Are both mined frequent itemset sets identical? -> {is_identical}")
print(f"Total patterns: {len(classic_sets)}")

# Display top 10 frequent itemsets with support
top_patterns = sorted(res_trie["frequent_itemsets"].items(), key=lambda x: -x[1])[:10]
print("\nTop 10 Frequent Itemsets:")
for itemset, sup in top_patterns:
    print(f"  {itemset}: support = {sup}")