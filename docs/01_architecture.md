# BI Solution Architecture (End-to-End)

This section describes the end-to-end architecture of the analytical solution: from data generation sources to the final dashboards for end users.

The architecture is designed taking into account the need to combine data of varying levels of granularity and to compensate for historical data quality limitations in the CRM.

## 1. Data Sources

The system integrates data from three primary source types:

1. **Kommo CRM API (Primary Source):**
   * Deals, contacts (clients), users, pipelines, statuses, and stage change events.
   * The API serves as the single source of truth for sales processes.
2. **Financial Data Ingestion (Batch Input):**
   * Data on actual payments (transactions, amounts, currencies, payment methods).
   * Ingested via batch input and processed by a separate pipeline to ensure system resilience against imperfect financial data structures and the lack of a strict transaction-deal linkage in the source system.
3. **Manual Sources (Dictionaries and Targets):**
   * Google Sheets / CSV exports for marketing costs (Meta, Google Ads) by day and campaign.
   * Sales targets and budgets.

## 2. Ingestion Layer

Implemented as independent Python ETL pipelines (e.g., `kommo_to_bq_full_pipeline.py` and `payments_pipeline.py`):
* **Ingestion Method:** API request pagination (Kommo) and batch file reading (Payments).
* **Staging:** Data is extracted into memory (Pandas), undergoing primary typification and normalization.
* **`stage_history`:** Event-driven ingestion from the `events` API with incremental loading.

## 3. Transformation Layer

The core of the data cleansing business logic is implemented *prior* to data warehouse loading, on the Python side:
* **Cleansing and Normalization:** Currency conversion (e.g., P6_ -> RUB), cleaning up corrupt amounts (text instead of numbers).
* **Synthetic Data:** Identifying stage "skips" in the CRM and generating synthetic events (`synthetic = True` in `stage_history`) to correctly calculate Stage-to-Stage conversion rates.
* **Classification (UTM):** Custom logic for tagging the `lead_source_group` based on `utm_source`, `utm_medium`, and `utm_campaign`.

## 4. Storage Layer (BigQuery)

The storage layer is formed in Google BigQuery, consisting of:
* **Staging Tables:** Temporary tables (e.g., `deals_paid_staging`) used for idempotent loading.
* **Core DWH:** Normalized FACTS and DIMENSIONS tables (`fact_deals`, `dim_clients`, `deals_paid`). Loaded using an Upsert (`MERGE`) method, which updates modified records, inserts new ones, and handles source deletions.

## 5. Semantic Layer (SQL)

A portion of the business logic is implemented via SQL views. This layer abstracts the BI tool from raw data structures, encapsulating complex funnel logic, table joins, and data mart preparation.
*Read more in the [BI Layer and Visualization](05_bi_layer.md) section.*

## 6. Presentation Layer (BI)

**Looker Studio** acts as the presentation layer, directly querying SQL views from BigQuery. The tool is also responsible for consolidating metrics of varying granularity using Blended Data mechanisms.
*Read more in the [BI Layer and Visualization](05_bi_layer.md) section.*

---
**Data Flow:**
`CRM API / Batch Input → Python Scripts (Pandas) → BigQuery Staging → BigQuery (MERGE) → BQ Views (SQL) → Looker Studio Dashboards`

This architecture reflects a real-world system built under conditions of incomplete and inconsistent source data.

-> **Read next:** [Data Model (02_data_model.md)](02_data_model.md)
