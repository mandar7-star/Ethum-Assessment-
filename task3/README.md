# Task 3: Messy Contact Data Pipeline

## Approach
The pipeline is built in Python using the standard `csv` module to read row-by-row. 
- **Validation:** Emails are validated using regex. Dates are validated using `datetime.strptime(..., "%Y-%m-%d")`. 
- **Normalization:** Whitespace is stripped globally. Emails are lowercased. Names are Title Cased.
- **Deduplication:** Uses a dictionary keyed by email. When a duplicate is found, it compares `updated_at` dates. The newer row wins field-by-field, but if a field in the newer row is empty, it falls back to the older row's value.
- **Error Handling:** Any malformed row is caught in a `try/except` block, logged to `rejected.csv` with a reason, and the pipeline continues without crashing.

## How the design would change for a 5 GB file
For a 5 GB file, loading all data into a dictionary for deduplication would likely exceed available RAM. The design would change to a streaming, external-merge approach:
1. **Chunking:** Read the file in chunks (e.g., 100MB) and sort each chunk by email.
2. **External Merge Sort:** Write sorted chunks to disk, then merge them using a heap, processing duplicates as they stream past.
3. **Database:** Alternatively, stream directly into an on-disk SQLite database with a `UNIQUE` index on email, using `INSERT ... ON CONFLICT DO UPDATE` to handle the merge logic natively without holding everything in memory.

## How to Run
```bash
python task3/pipeline.py contacts.csv
python -m pytest task3/test_pipeline.py