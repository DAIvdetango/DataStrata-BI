# ETL Pipelines (Extract, Transform, Load)

Data extraction and preparation are implemented using two independent Python scripts that can be scheduled (e.g., via Google Cloud Functions / Cloud Run Jobs).

## 1. CRM Pipeline (Kommo → BigQuery)

**File:** `kommo_to_bq_full_pipeline.py`

This is a deep data synchronization script that loads deals, their history, and directories (dim tables) into BigQuery.

### Flow:
1. **Extraction:**
   * Reads data from the Kommo API (`/api/v4/leads`).
   * Handles API pagination (250 records per page), circumventing rate limits via `time.sleep()`.
   * Extracts `events` to collect stage history.
2. **Transformation:**
   * Parses nested JSON `custom_fields_values`.
   * Converts `datetime` from timestamp format into a timezone-naive timestamp suitable for BigQuery.
   * Restores skipped stages (see [Transformations](04_transformations.md)).
3. **Loading (Staging & MERGE):**
   * Data is not written directly to the target table. A **Staging Table** (e.g., `_temp_deals_upsert`) is used.
   * **MERGE Logic (Upsert):** The script matches a time window of `min(created_at)` and `max(created_at)`.
     * `MATCHED`: If `updated_at` has changed, the row is updated.
     * `NOT MATCHED BY TARGET`: A new record is added.
     * `NOT MATCHED BY SOURCE`: If deals were deleted in the source (CRM) but exist in the DB (within the load time window), they are marked as deleted or removed from the DB (`DELETE`).
   * This ensures high idempotency. If the network drops, the pipeline can be restarted without data duplication.

### New `stage_history` Loading Process (Event-driven, Incremental)
* Target source — `events` API, filtered by: `lead_status_changed`.
* Incremental extraction is based on `MAX(created_at)` from the target table, with a **safe lag** of a few days to capture late events.
* Deduplication by `event_id` is performed before loading.
* Loading is executed via `MERGE` in BigQuery (staging → target), ensuring that subsequent runs do not create duplicates.

## 2. Financial Data Pipeline (Batch Input → BigQuery)

**File:** `payments_pipeline.py`

Due to the inability to maintain high-quality payment records via the CRM API (complex payment forms, various currencies), financial transactions are loaded from an external source (batch CSV ledger).

### Flow:
1. **Extraction:**
   * Loads the financial data dump (e.g., `26-03-16-payments.csv`).
2. **Transformation:**
   * Cleans "dirty" user input, normalizing date and amount formats.
   * *For a detailed description of business rules, invalid character cleansing, and classification algorithms, see the [Business Transformations](04_transformations.md) section.*
3. **Loading (Staging & MERGE):**
   * Similar to the main pipeline, pre-cleaned data is loaded into a temporary `deals_paid_staging` table.
   * A `MERGE` is executed based on the keys `deal_id` + `invoice_number` into the `deals_paid` target table.
   * If a payment is updated in the source file, it will also be updated in the database, eliminating duplicates.
4. **Validation:**
   * Warnings are logged if new, previously unconfigured methods or payment forms are detected.

**Key Pipeline Feature:**
Both pipelines are designed for streaming, idempotent updates. Utilizing a "Staging -> Merge" architecture reliably protects the data warehouse from duplication.

---

-> **Read next:** [Business Transformations (04_transformations.md)](04_transformations.md)
