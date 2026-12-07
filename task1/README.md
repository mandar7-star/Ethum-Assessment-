# Task 1: Rebuild the Word

## Approach
The problem asks us to reconstruct a word from immediate-successor rules. 
I solved this using graph traversal with two hash maps:
1. `next_char`: Maps a letter to its immediate successor.
2. `prev_char`: Maps a letter to its immediate predecessor.

### Complexity
- **Time Complexity:** O(n), where `n` is the number of rules. We iterate over the rules exactly once to build the maps, and then walk the chain. The walk takes at most 26 steps (O(1)). Total: **O(n)**.
- **Space Complexity:** O(1), as the dictionaries will hold at most 26 distinct uppercase letters.

### Edge Cases Handled
- **Contradictions:** If a letter has two different successors or predecessors, it returns `IMPOSSIBLE`.
- **Cycles:** If a cycle exists, there will be no unique start letter, returning `IMPOSSIBLE`.
- **Disjoint words:** If the chain length does not equal the total number of unique letters, it returns `IMPOSSIBLE`.
- **Duplicates:** Duplicate rules (e.g., `A>B` and `A>B`) are ignored seamlessly.
- **Self-loops:** A rule like `A>A` is rejected immediately.

## How to Run
From the root of the repository, run:
```bash
python task1/solution.py