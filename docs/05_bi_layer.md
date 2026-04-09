# BI Layer and Visualization (Looker Studio)

The presentation layer is implemented in Looker Studio. Because the tool itself is limited when performing complex Join operations on large datasets, the core data mart preparation logic is shifted to BigQuery.

## 1. Key SQL Data Marts

### Marketing and Sales KPIs:
* `km_marketing_main.sql` — The primary data mart for evaluating traffic quality by manager and month. Aggregates new leads, qualification segments (A,B,C,D,E), "unreachable" contacts, and leads awaiting payment.
* `deals_segments_dashboard.sql` — Detailed breakdown by audience segment.
* `v_cpql_by_source.sql` — Cost Per Qualified Lead (CPQL) by acquisition source.

### Funnels and Health:
* `v_sales_funnel.sql` — Aggregation of the number of open and closed deals at each stage of the funnel.
* `v_stage_duration.sql` / `v_stage_duration_managers.sql` — Calculation of the time (in hours/days) a deal spends in each stage. Relies on `stage_history`; duration is calculated solely based on actual events (`synthetic = FALSE`).
* `v_pipeline_health.sql` — Pipeline "health" indicators, evaluating manager engagement with deals.

### Financial Data Marts:
* `v_manager_cohort_paid.sql` & `v_manager_paid_deals.sql` — Manager efficiency measured by incoming funds (deals that received at least one payment).
* `v_pnl_by_source_payment_date.sql` — A complex financial data mart that aggregates P&L and Cohort revenue.

## 2. Metric Calculation Strategy (Hybrid Approach)

The system's architecture employs a hybrid approach to data joining logic, which is a **conscious architectural decision rather than a limitation**:

**1. BigQuery (DWH) is used for:**
* Heavy transformations, application of business rules, and normalization.
* Integration of stage change events (`stage_history`) and deal facts (`fact_deals`).
* Filtering out deleted or duplicate values (`is_deleted = FALSE`, ignoring auto-funnels).

**2. Looker Studio (Blended Data sources) is used for:**
Looker Studio acts as the data blending venue **only** in three specific cases:
1. **Varying Grain (Granularity):** Joining daily marketing expenses (`ad_costs_XXX.sql`) with deal data. Marketing is aggregated by campaign/day, whereas deals are unique.
2. **Distinct Timelines:** Complex metrics require dynamic on-the-fly filtering where dates do not align: for instance, tying deals by `created_at` (creation date) with payment metrics by `payment_date` (transaction date).
3. **Cohort Analysis and P&L:** Dynamic date shifting — a cohort metric is tied to the lead's registration date, while PnL (CashFlow) is tied to the date money hits the bank account. This logic is embedded in `v_pnl_by_source_payment_date.sql`, among others.

Blended sources in Looker Studio combine these data marts primarily using composite keys such as `(Date, Source)` or `(Manager_ID, Pipeline_ID)`.

---

-> **Read next:** [Data Quality (06_data_quality.md)](06_data_quality.md)
