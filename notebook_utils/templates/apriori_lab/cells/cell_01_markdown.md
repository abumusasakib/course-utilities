## 1. Background & Algorithmic Foundations 📚

### Classic Apriori Bottlenecks [Agrawal & Srikant 1994]
- **Candidate Generation:** To find frequent $k$-itemsets $L_k$, pairs from $L_{k-1}$ sharing a $(k-2)$-prefix are joined to form $C_k$.
- **Subset Testing:** Each candidate must verify that all $\binom{k}{k-1}$ subsets are frequent.
- **Counting Overhead:** For every transaction $t$ in the database, candidate itemsets are tested for subset containment: `cand.issubset(t)`. This results in $O(|D| \cdot |C_k|)$ subset operations per level.

### Trie-based Optimization [Bodon 2003, 2005]
Bodon's implementation stores all candidates and frequent patterns inside a **Prefix Trie**:
1. **Single Trie Architecture:** Instead of reallocating memory each level, candidates are inserted as leaves at depth $k$.
2. **Simultaneous Recursive Traversal:** Transactions are pre-sorted ($t = \langle i_1, i_2, \dots, i_m \rangle$). During support counting, traversal follows matching edges recursively, advancing pointers simultaneously in $O(|t| + n)$ without testing candidates that cannot appear.
3. **Dead-End Pruning:** Infrequent leaves at level $k$ and branches leading to no valid candidates are pruned immediately, keeping the trie compact in CPU cache lines.