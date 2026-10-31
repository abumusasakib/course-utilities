# Lab 1: A Trie-based APRIORI Implementation for Mining Frequent Itemsets & Sequences
**Course:** CSE 906: Advanced Data Mining / Pattern Mining  
**Reference Paper:** *Ferenc Bodon (2005), "A Trie-based APRIORI Implementation for Mining Frequent Item sequences", OSDM'05 / FIMI'03*  
**Dataset:** FIMI / SPMF Retail Benchmark Transaction Database  

---

## Objectives 🏆
In this lab session, you will:
1. Understand the theoretical bottleneck of **Classic Apriori** (combinatorial candidate generation and repeated database scans).
2. Implement and explore **Trie-based Apriori** using Bodon's prefix trie data structure.
3. Understand **dead-end branch pruning** and **simultaneous recursive traversal** on sorted transactions.
4. Benchmark and compare Classic Apriori vs. Trie-based Apriori on standard FIMI benchmark datasets (e.g. Retail market basket data).
