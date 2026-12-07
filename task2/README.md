# Task 2: API Rate Limiter

## Approach
I implemented a sliding window rate limiter using `collections.deque`.
- **Time Complexity:** O(n) for both functions. Each request is added to the deque at most once and removed at most once, ensuring strictly O(n) time.
- **Space Complexity:** O(N) per client, where N is the limit.

## Multi-Server Strategy (PDF Requirement)
To make this work across multiple servers, I would move the `deque` storage from local memory to a centralized **Redis** instance. I would use a **Redis Sorted Set** (ZSET) per client, where the score is the timestamp. To enforce the rate limit atomically across multiple servers, I would use a **Lua script** executed on Redis. The script would remove old timestamps, check the set size, and add the new timestamp all in one atomic operation, preventing race conditions.

## How to Run
From the root of the repository, run:
```bash
python task2/rate_limiter.py