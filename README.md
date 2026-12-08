# ETHUM Dev Intern Assessment - Mandar Borhade

## Global Setup (Run First)
Before running any task, clone the repository, set up the virtual environment, and install dependencies:

```bash
git clone https://github.com/mandar7-star/Ethum-Assessment-.git
cd Ethum-Assessment-

python -m venv ethum
# Windows:
.\ethum\Scripts\Activate.ps1
# Mac/Linux:
# source ethum/bin/activate

pip install -r requirements.txt
```
(Note: To run the Task 4 bonus endpoint, copy `.env.example` to `.env` and insert your Groq API key).

## Task 1: Rebuild the Word
Folder: `task1/`
How to run:

```bash
python task1/solution.py
```
Expected Output:

```text
All unit tests passed successfully!

--- Live Output Demonstration ---
Input: ["P>E", "E>R", "R>U"] -> Output: PERU
Input: ["I>N", "A>I", "P>A", "S>P"] -> Output: SPAIN
Input: ["U>N", "G>A", "R>Y", "H>U", "N>G", "A>R"] -> Output: HUNGARY
Input: ["A>B", "B>A"] -> Output: IMPOSSIBLE
```

## Task 2: API Rate Limiter
Folder: `task2/`
How to run:

```bash
python task2/rate_limiter.py
```
Expected Output:

```text
All tests passed!

--- Live Output Demonstration ---
Part A Example 1: rejected([1, 1, 1, 2, 3, 4, 5, 6], N=3, W=3) -> [3, 4]
Part A Example 2: rejected([10, 11, 12, 13, 14, 20], N=2, W=5) -> [2, 3, 4]
Part B Example:   rejected_per_client(...) -> [3]
```

## Task 3: Messy Contact Data Pipeline
Folder: `task3/`
How to run:

```bash
python task3/pipeline.py task3/contacts.csv
```
Expected Output:

```text
Pipeline completed successfully: 3 clean contacts, 4 rejected rows.
```
(This generates `task3/clean.csv` and `task3/rejected.csv`)

Run Tests:

```bash
python -m pytest task3/test_pipeline.py -v
```

## Task 4: Webhook Ingestion Service (+ Bonus)
Folder: `task4/`

### 1. Start the server
```bash
uvicorn task4.main:app --reload
```
(Leave this running and open a new terminal tab for the testing commands below).

### 2. Test the Endpoints (PowerShell Commands)
1. Send the first event (Happy Path):

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/events" -Method Post -ContentType "application/json" -Body '{"id": "evt_demo_1", "type": "lead.created", "payload": {"name": "test"}}'
```
*(Expected response: `status: "pending"`, `duplicate: False`)*

2. Send the exact same event again (Idempotency Check):

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/events" -Method Post -ContentType "application/json" -Body '{"id": "evt_demo_1", "type": "lead.created", "payload": {"name": "test"}}'
```
*(Expected response: `duplicate: True`)*

3. Check the overall stats:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/stats" -Method Get
```

4. Force a failure to test retries (temporarily set `WEBHOOK_URL` in `task4/main.py` to `"https://httpbin.org/status/500"` and save, then wait ~15 seconds after running for the 5 retries to exhaust):

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/events" -Method Post -ContentType "application/json" -Body '{"id": "evt_fail_1", "type": "critical.error", "payload": {}}'
```

5. Check the failed event details:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/events/evt_fail_1" -Method Get
```
*(Expected: `status: "failed"` after 5 attempts, last error `HTTP 500`)*

6. Generate the Groq LLM summary (Bonus Endpoint):

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/events/failed/summary" -Method Get
```
*(Change `WEBHOOK_URL` in `task4/main.py` back to `"https://httpbin.org/status/200,500,503"` and save when done.)*

### 3. Run Tests
```bash
python -m pytest task4/test_main.py -v
```

## Design Notes & Scaling (Task 2 & 3)
### Multi-Server Rate Limiting (Task 2)
To make this work across multiple servers, I would move the deque storage from local memory to a centralized Redis instance. I would use a Redis Sorted Set (ZSET) per client, where the score is the timestamp. To enforce the rate limit atomically across multiple servers, I would use a Lua script executed on Redis. The script would remove old timestamps, check the set size, and add the new timestamp in one atomic operation, preventing race conditions.

### 5GB File Processing (Task 3)
For a 5GB file, loading all data into a dictionary for deduplication would likely exceed available RAM. The design would change to a streaming, external-merge approach:

- **Chunking:** Read the file in chunks (e.g., 100MB) and sort each chunk by email.
- **External Merge Sort:** Write sorted chunks to disk, then merge them using a heap, processing duplicates as they stream past.
- **Database:** Alternatively, stream directly into an on-disk SQLite database with a `UNIQUE` index on email, using `INSERT ... ON CONFLICT DO UPDATE` to handle the merge logic natively without holding everything in memory.
