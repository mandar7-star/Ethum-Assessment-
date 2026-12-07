from collections import defaultdict, deque


def rejected(timestamps: list[int], N: int, W: int) -> list[int]:
    """Return indices of rejected requests using an O(n) sliding window (t - W, t]."""
    window: deque[int] = deque()
    rejected_indices: list[int] = []

    for idx, t in enumerate(timestamps):
        cutoff = t - W
        while window and window[0] <= cutoff:
            window.popleft()

        if len(window) < N:
            window.append(t)
        else:
            rejected_indices.append(idx)

    return rejected_indices


def rejected_per_client(
    events: list[tuple[str, int]], N: int, W: int
) -> list[int]:
    """Return indices of rejected (client_id, timestamp) events in O(n) time."""
    windows: dict[str, deque[int]] = defaultdict(deque)
    rejected_indices: list[int] = []

    for idx, (client_id, t) in enumerate(events):
        window = windows[client_id]
        cutoff = t - W
        while window and window[0] <= cutoff:
            window.popleft()

        if len(window) < N:
            window.append(t)
        else:
            rejected_indices.append(idx)

    return rejected_indices


if __name__ == "__main__":
    # 1. PDF Part A example 1
    assert rejected([1, 1, 1, 2, 3, 4, 5, 6], N=3, W=3) == [3, 4]

    # 2. PDF Part A example 2
    assert rejected([10, 11, 12, 13, 14, 20], N=2, W=5) == [2, 3, 4]

    # 3. PDF Part B example
    assert (
        rejected_per_client(
            [("a", 1), ("b", 1), ("a", 2), ("a", 3), ("b", 3), ("a", 7)], N=2, W=5
        )
        == [3]
    )

    # 4. All accepted
    assert rejected([1, 5, 10, 15], N=2, W=3) == []

    # 5. All rejected (N=0)
    assert rejected([1, 2, 3], N=0, W=5) == [0, 1, 2]

    # 6. W=0 window: (t - 0, t] is empty, so prior requests at t fall outside
    assert rejected([1, 1, 1, 2], N=1, W=0) == []

    # 7. Multiple clients: one throttled, one not throttled
    assert (
        rejected_per_client(
            [("alice", 1), ("bob", 1), ("alice", 2), ("alice", 3), ("bob", 10)],
            N=2,
            W=5,
        )
        == [3]
    )

    print("All tests passed!")

    # Live Output Demonstration
    print("\n--- Live Output Demonstration ---")
    ex1_ts = [1, 1, 1, 2, 3, 4, 5, 6]
    print(f"Part A Example 1: rejected({ex1_ts}, N=3, W=3) -> {rejected(ex1_ts, N=3, W=3)}")

    ex2_ts = [10, 11, 12, 13, 14, 20]
    print(f"Part A Example 2: rejected({ex2_ts}, N=2, W=5) -> {rejected(ex2_ts, N=2, W=5)}")

    ex3_events = [("a", 1), ("b", 1), ("a", 2), ("a", 3), ("b", 3), ("a", 7)]
    print(
        f"Part B Example:   rejected_per_client({ex3_events}, N=2, W=5) -> "
        f"{rejected_per_client(ex3_events, N=2, W=5)}"
    )

