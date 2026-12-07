def solution(rules: list[str]) -> str:
    """Reconstruct a hidden word from immediate-successor rules in O(n) time.

    Each rule has the form 'X>Y', meaning X is immediately followed by Y.
    Returns the unique hidden word if one exists, or 'IMPOSSIBLE' otherwise.
    """
    if not rules:
        return "IMPOSSIBLE"

    next_char: dict[str, str] = {}
    prev_char: dict[str, str] = {}
    nodes: set[str] = set()

    for rule in rules:
        # Safely handle malformed rules (though PDF guarantees valid format)
        if ">" not in rule:
            return "IMPOSSIBLE"
            
        u, v = rule.split(">")
        
        if u == v:
            return "IMPOSSIBLE"

        if u in next_char:
            if next_char[u] != v:
                return "IMPOSSIBLE"
        else:
            next_char[u] = v

        if v in prev_char:
            if prev_char[v] != u:
                return "IMPOSSIBLE"
        else:
            prev_char[v] = u

        nodes.add(u)
        nodes.add(v)

    # A valid chain must have exactly one start (a node with no predecessor)
    starts = [ch for ch in nodes if ch not in prev_char]
    if len(starts) != 1:
        return "IMPOSSIBLE"

    # Walk the chain from the start
    word: list[str] = []
    curr: str | None = starts[0]
    while curr is not None:
        word.append(curr)
        curr = next_char.get(curr)

    # If the word length doesn't match the number of unique nodes, 
    # there is a disjoint cycle or disconnected component.
    if len(word) != len(nodes):
        return "IMPOSSIBLE"

    return "".join(word)


if __name__ == "__main__":
    # ---------------------------------------------------------
    # 1. Simple chain (including out-of-order rules)
    # ---------------------------------------------------------
    assert solution(["P>E", "E>R", "R>U"]) == "PERU"
    assert solution(["R>U", "P>E", "E>R"]) == "PERU"

    # ---------------------------------------------------------
    # 2. Cycle (pure cycle and disjoint cycle alongside a valid chain)
    # ---------------------------------------------------------
    assert solution(["A>B", "B>A"]) == "IMPOSSIBLE"
    assert solution(["A>B", "C>D", "D>C"]) == "IMPOSSIBLE"

    # ---------------------------------------------------------
    # 3. One letter with two successors (and two predecessors)
    # ---------------------------------------------------------
    assert solution(["A>B", "A>C"]) == "IMPOSSIBLE"
    assert solution(["A>C", "B>C"]) == "IMPOSSIBLE"

    # ---------------------------------------------------------
    # 4. Two separate components
    # ---------------------------------------------------------
    assert solution(["A>B", "C>D"]) == "IMPOSSIBLE"

    # ---------------------------------------------------------
    # 5. Duplicate rules
    # ---------------------------------------------------------
    assert solution(["A>B", "A>B"]) == "AB"

    # ---------------------------------------------------------
    # 6. Empty input
    # ---------------------------------------------------------
    assert solution([]) == "IMPOSSIBLE"

    # ---------------------------------------------------------
    # 7. Single letter self-loop rule
    # ---------------------------------------------------------
    assert solution(["A>A"]) == "IMPOSSIBLE"

    # ---------------------------------------------------------
    # 8. Full 26-letter chain
    # ---------------------------------------------------------
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    full_chain_rules = [f"{alphabet[i]}>{alphabet[i + 1]}" for i in range(25)]
    assert solution(full_chain_rules) == alphabet

    # ---------------------------------------------------------
    # 9. Max-scale duplicate rules (10,000 rules)
    # ---------------------------------------------------------
    large_rules = full_chain_rules * 400
    assert len(large_rules) == 10_000
    assert solution(large_rules) == alphabet

    print("All unit tests passed successfully!\n")

    # ---------------------------------------------------------
    # Live Output Demonstration (For Recording / Terminal Output)
    # ---------------------------------------------------------
    print("--- Live Output Demonstration ---")
    print(f'Input: ["P>E", "E>R", "R>U"] -> Output: {solution(["P>E", "E>R", "R>U"])}')
    print(f'Input: ["I>N", "A>I", "P>A", "S>P"] -> Output: {solution(["I>N", "A>I", "P>A", "S>P"])}')
    print(f'Input: ["U>N", "G>A", "R>Y", "H>U", "N>G", "A>R"] -> Output: {solution(["U>N", "G>A", "R>Y", "H>U", "N>G", "A>R"])}')
    print(f'Input: ["A>B", "B>A"] -> Output: {solution(["A>B", "B>A"])}')
    print(f'Input: ["A>B", "A>C"] -> Output: {solution(["A>B", "A>C"])}')
    print(f'Input: ["A>B", "C>D"] -> Output: {solution(["A>B", "C>D"])}')
    print(f'Input: ["A>B", "A>B"] -> Output: {solution(["A>B", "A>B"])}')