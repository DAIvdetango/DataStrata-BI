# Data Model

The logical structure of Google BigQuery is based on a Star Schema DWH design, enhanced with Behavioral tables. This structure is optimized for OLAP computations and analytics generation.

## 1. FACT Tables

The fact layer contains the key measurable business events:

### `fact_deals`
The primary table of the transactional warehouse. Contains aggregated data on deals.
* **Grain:** 1 row = 1 unique deal (`deal_id`).
* **Key Components:**
  * System Identifiers: `deal_id`, `client_id`, `pipeline_id`, `stage_id`, `loss_reason_id`.
  * Timestamps: `created_at`, `updated_at`, `closed_at`.
  * Marketing: `utm_source`, `utm_medium`, `utm_campaign`, `lead_source_group` (calculated field).
  * Finances & Qualification: price, employment type, payment method, quality segment.

### `deals_paid`
Table of actual payments, loaded via the financial data ingestion pipeline.
* **Grain:** 1 row = 1 payment (transaction) with a unique combination of `deal_id` + `invoice_number`.
* Reflects the cash flow. A single deal can have multiple payments (e.g., prepayment and post-payment).

## 2. DIM Tables (Dimensions)

Dictionaries used to extend fact tables with textual and categorical values.

### `dim_clients`
Client Master Data Management.
* **Grain:** 1 row = 1 unique client (`client_id`).
* **SCD Type 1 (Slowly Changing Dimensions) Paradigm**: The table is aggregated from data within deals, storing only the latest (most recent) values. Profile change history is not retained. Includes: language level, citizenship, residence permit, education.

### `dim_users`
Employee (manager) directory.
* **Relation:** `fact_deals.responsible_user_id = dim_users.user_id`.

### `dim_pipelines` & `dim_statuses`
The structure of sales pipelines and stages in the CRM. Includes a `sort` field to determine the linear order of a stage within a pipeline.

## 3. BEHAVIORAL Tables

### `stage_history` (or `fact_stage_history`)
The most detailed table in the warehouse, tracking the lifecycle of a deal.
* **Grain:** 1 row = 1 instance of a deal transitioning to a new stage (`event_id`).
* **Characteristics:** An event-based table, incrementally populated from the event stream (partitioned by `created_at`).
* **Relations:** `deal_id -> fact_deals.deal_id`.
* **Distinctive Feature:** Contains both real events (manager button clicks) and **synthetic events**. A field `synthetic = TRUE` indicates that a stage was skipped by the manager in the CRM, but the ETL system programmatically restored it to ensure accurate duration calculations for all intermediate pipeline stages.

---

## Relationship Diagram (Simplified)

```text
               dim_users                 dim_clients
                   |                          |
                   V                          V
             fact_deals <--------------- deals_paid
             /        \
            /          \
           V            V
     dim_pipelines   stage_history ---> dim_statuses
```

The binding (`JOIN`) of core metrics in SQL data marts occurs by leveraging `fact_deals` as the central hub (master table).

---

-> **Read next:** [ETL Pipelines (03_etl.md)](03_etl.md)
