# Process Improvement Recommendations

Based on a deep analysis of the ETL pipeline code, BigQuery data mart structure, and data blending logic, the following systemic recommendations are presented.

**Important:** These recommendations are not abstract consulting advice but practical conclusions aimed at addressing weaknesses in the IT architecture that are currently being "patched" with complex codebase workarounds.

---

## 1. Observations on the Current System

Analysis of the code (`payments_pipeline.py`, `kommo_to_bq_full_pipeline.py`) reveals that **half of the scripts' logic** is dedicated to treating the symptoms of manual data entry:
* A heavy reliance on external batch files (e.g., `26-03-16-payments.csv`), which are highly prone to human error.
* Marketing data and financials are not integrated into a unified generation system, forcing the BI system (Looker) or the ETL to perform complex mapping.
* CRM structure limitations: fields that should act as system entities (currencies, products) are plain text fields and are routinely mixed up.

---

## 2. Recommendations for CRM and Operational Processes

### 2.1. Integrating Marketing into a Unified Circuit (Critical)
Currently, marketing is calculated on top of raw leads, while campaign costs are pulled separately (Meta, Google).
**Problem:** Manual cost exports by marketers frequently result in mismatched dates and campaign names, complicating CPQL/CPL calculations.

**Solution:**
1. **Create a dedicated system pipeline (or project) for marketing** within the corporate infrastructure (or use an existing standardized Google Sheets export template connected directly to BQ).
2. Mandatory requirement: All marketers (Google, Meta, SMM) must log actual expenses (Daily Spend) and Targets (KPIs) into this standardized template.
**Goal:** Eliminate manual loading and CSV file shuffling, making marketing a systemic, auto-updating part of the Data-flow.

### 2.2 Payment Management
In the current implementation, there is a high probability of manual entry errors in financial data ingestion files (e.g., confusing "currency" and "product" fields), which is currently compensated for by complex regex cleansing logic in the ETL pipeline. The constant need to enrich the pipeline with new error patterns creates fragility.

**Solution:**
1. Payments must become strict transactional entities, logged either by the **sales team** (upon closing a deal) or by **accounting** directly through an integration (or a strict CRM form).
2. **Absolute Rule:** Every payment must have a valid, system-generated `deal_id` (Deal ID), extracted automatically rather than typed manually.
**Goal:** Eliminate the gap between payments and deals (remove orphan payments), and phase out the use of "raw" batch files.

### 2.3. Linkage Between Sales Funnels (Highly Important)
**Problem:**
Linkage between multiple deals (e.g., "Consultation" → "Residence Permit Application") currently occurs indirectly via the client entity (`client_id`).
The codebase indicates this leads to a loss of precision: a single client may have multiple parallel deals, making it extremely difficult for the BI system (and ETL) to determine which advertising click (UTM) spawned the final successful secondary deal. **Consequently, this leads to LTV loss and distorted ROI for acquisition channels as the client progresses through the product line.**

**Proposed Solutions:**
* **Option A:** Introduce an `end-to-end deal_id`. A unified entity (e.g., a "Contract/Case") to which all smaller deal stages across different pipelines are tied.
* **Option B:** Upon creating a "secondary" deal in a follow-up pipeline, the system (CRM / automation) should programmatically copy the primary deal's ID from the first pipeline and paste it into a hidden field.
**Goal:** Correctly link stages of the client lifecycle into a unified Data pipeline, avoid duplicating ROI, and preserve original UTM tags.

### 2.4. Data Unification
* All crucial directories (Product, Service Type, Currency) in the CRM must transition from text fields (`text`) to dropdowns (`select`/`enum`). This will instantly eliminate the need for 30% of the `clean_payments_logic()` code.
* The CRM must act as the **Single Source of Truth**.

---

## 3. Architectural Evolution (IT/Data Engineering)

1. **Transition to Automated Pipelines (Airflow / Cloud Run Scheduler):**
   Currently, pipelines are structured as scripts/Colab notebooks. They should be encapsulated into isolated containers, scheduled (Cron), and connected to Google Cloud Storage (GCS) to automatically intercept financial data dumps instead of manually feeding file paths.
2. **Reducing Reliance on Blends in Looker Studio:**
   Currently, Looker Studio blends marketing and P&L data. Looker Studio has limited performance when blending large datasets. In the future, we recommend creating a final, wide `One Big Table` (OBT) directly in BigQuery (e.g., a daily aggregate table `fact_daily_business_metrics`), allowing Looker to query it without JOIN operations. This will massively accelerate dashboards.
3. **Evolving the Semantic Layer (dbt):**
   Many `.sql` files (`v_sales_funnel`, `v_pnl...`) would be best transitioned into the **dbt (data build tool)** framework. This will provide automated data quality testing (e.g., verifying deal ID uniqueness), dependency graphs, and version control for SQL logic.

---

-> **Read next:** [Analytical Observations (Insights) (08_insights.md)](08_insights.md)
