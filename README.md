# BI Analytics

Production-grade BI & Data Engineering project focused on building a full analytical platform — from raw CRM data ingestion to executive dashboards.

**Tech stack:** Python (ETL), BigQuery (DWH), SQL (semantic layer), Looker Studio (BI)

---

## About the Project

This project implements a production-grade end-to-end BI system designed to consolidate fragmented business data into a unified analytical platform.

It integrates CRM data, financial transactions, and marketing inputs into a centralized data warehouse, enabling consistent, reliable, and scalable analytics.

The system is built with a strong focus on:

* handling imperfect real-world data
* ensuring data consistency and idempotency
* enabling flexible analytical use cases

---

## Business Objectives

The system is designed to provide full transparency across marketing, sales, and financial performance.

Key analytical questions addressed:

* Does current marketing generate qualified leads, and what is the true Cost Per Lead (CPL)?
* Where do the largest drop-offs occur in the sales funnel?
* What is the real cash flow and cohort-based revenue?
* How effective are sales managers based on measurable KPIs?

---

## Key Features

* End-to-end ETL pipelines (API + batch ingestion)
* Idempotent data loading using Staging → MERGE pattern
* Advanced data cleaning for noisy and inconsistent inputs
* Synthetic event generation to reconstruct skipped funnel stages
* Hybrid BI architecture (BigQuery + Looker Studio blending)
* Separation of Cash Flow vs Cohort Revenue logic

---

## Architecture Overview

The system is designed to merge data of varying granularity and compensate for historical data inconsistencies in CRM systems.

1. **Ingestion Layer**
   Python ETL pipelines extract data from:

   * Kommo CRM API (event-driven ingestion)
   * Financial batch files (CSV)

2. **Transformation Layer**
   Data is cleaned, normalized, and enriched using Pandas, including:

   * currency normalization
   * classification logic (UTM sources)
   * synthetic event generation

3. **Storage Layer (BigQuery)**
   Data is stored using an idempotent Staging → MERGE approach to prevent duplication.

4. **Semantic Layer (SQL)**
   SQL views define analytical data marts and abstract business logic.

5. **Presentation Layer (Looker Studio)**
   Dashboards are built using blended data sources to handle:

   * varying granularity
   * different timelines (cohort vs payment)

---

## Data Flow

CRM API / Batch Input
→ Python ETL (Pandas)
→ BigQuery Staging
→ BigQuery (MERGE)
→ SQL Views
→ Looker Studio Dashboards

---

## Project Structure

* `docs/` — Architecture and technical documentation
* `pipelines/` — Python ETL pipelines
* `sql/` — SQL data marts and views
* `assets/` — Dashboard screenshots and static assets

---

## How to Run

### 1. Setup environment

Copy `.env.example` to `.env` and fill in:

```
GOOGLE_CLOUD_PROJECT=your_project_id
KOMMO_DOMAIN=your_company.kommo.com
KOMMO_ACCESS_TOKEN=your_token
```

---

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

---

### 3. Run pipelines

#### CRM → BigQuery:

```bash
python kommo_to_bq_full_pipeline.py
```

#### Payments pipeline:

```bash
python payments_pipeline.py
```

---

## Environment Variables

* `GOOGLE_CLOUD_PROJECT` — Google Cloud project ID
* `KOMMO_DOMAIN` — Kommo CRM account address, e.g. `your_company.kommo.com`
* `KOMMO_ACCESS_TOKEN` — API token for Kommo CRM

---

## Dashboards Preview

Absolute numbers, amounts and lead sources are hidden for confidentiality.

### Sales Funnel & Conversions

![Sales funnel, lead qualification and loss reasons](assets/dashboards/sales_funnel.png)

### Cohort Conversion by Month

![Cumulative cohort conversion and cohort size by month](assets/dashboards/cohort_conversion.png)

### Lead Quality by Source

![Lead quality by source](assets/dashboards/lead_quality.png)

---

## Documentation

Detailed technical documentation is available in the `docs/` folder:

1. Architecture
2. Data Model
3. ETL Pipelines
4. Transformations
5. BI Layer
6. Data Quality
7. Recommendations
8. Insights

---

## Summary

This project demonstrates the ability to design and implement a full BI system under real-world constraints:

* imperfect and inconsistent source data
* complex business logic
* need for scalable and maintainable architecture

It reflects strong practical skills in:

* Data Engineering
* BI system design
* analytical thinking
* handling messy real-world data

This project reflects the ability to design production-grade data systems that directly support business decision-making.
