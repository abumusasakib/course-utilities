class AprioriTrieNode:
    """
    Candidate & frequent pattern Trie node based on Bodon (OSDM'05 / FIMI'03).
    Stores item edges, support counts, and supports simultaneous traversal and pruning.
    """
    def __init__(self, item=None, count=0):
        self.item = item
        self.count = count
        self.children = {}  # edge label (item) -> AprioriTrieNode

    def add_child(self, item, count=0):
        if item not in self.children:
            self.children[item] = AprioriTrieNode(item, count)
        return self.children[item]

    def count_transaction(self, sorted_trans_items, start_idx=0, depth=0, target_depth=None):
        """
        Simultaneous recursive traversal:
        Recursively navigates the trie using sorted transaction items.
        """
        if target_depth is not None and depth == target_depth:
            self.count += 1
            return

        if not self.children:
            self.count += 1
            return

        n_items = len(sorted_trans_items)
        for i in range(start_idx, n_items):
            item = sorted_trans_items[i]
            if item in self.children:
                self.children[item].count_transaction(sorted_trans_items, i + 1, depth + 1, target_depth)

    def print_trie(self, depth=0, max_depth=3):
        if depth > max_depth:
            return
        prefix = "  " * depth
        name = self.item if self.item is not None else "ROOT"
        print(f"{prefix}{name} (count={self.count})")
        for child in self.children.values():
            child.print_trie(depth + 1, max_depth)