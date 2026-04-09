# Additional Analytical Observations (Insights)

During the analysis of the ETL pipeline codebase and SQL data marts, several non-obvious architectural decisions and analytical artifacts were identified that deserve special mention. These observations do not require immediate remediation but will help an analytics team better understand the system's value.

## 1. Strength: Algorithmic "Healing" of Funnels
The system leverages a powerful workaround to compensate for the human factor: the **Synthetic Events** function.
* In most typical CRM analytics setups, analysts accept that if a manager skips "Stage 2" and drags a card straight to "Stage 3", the Stage Duration for "Stage 2" will be 0, and conversion rates will be distorted.
* The current system implements an elegant algorithm that calculates intermediate (skipped) steps based on their sequence number (sort parameter) and populates the database with synthetic data: `event_id = synthetic_<base>_<step>`.
* **Why this is great:** The business does not need to force managers (via CRM UI blocks) to click through every single stage sequentially—which often provokes sales department sabotage. The system "hallucinates" these steps to ensure smooth analytics.

## 2. P&L vs Cohort: Intelligent Financial Separation
The `v_pnl_by_source_payment_date.sql` script merits special attention, as it applies a dual accounting approach within a single query:
* **Cash Flow (P&L):** Calculates cash receipts (payment date) for deals created *in the past*. This is the classic CFO approach (understanding liquidity flow).
* **Cohort Revenue:** Calculates cash receipts *in the month the lead was generated*. This is the classic marketing approach (marketing spent 1000 EUR in January to acquire a lead; the lead paid 5000 EUR in March — this money is credited to the January cohort budget).
* **Analytical Depth:** The system architect clearly understands that "Money by Marketing Cohorts" and "Cash in Bank" are completely different metrics. Combining them in a single data mart utilizing flags like `DATE(created_at) < DATE(payment_date)` demonstrates Senior BI Engineering capabilities.

## 3. High-Quality SMM Classification
The `kommo_to_bq_full_pipeline.py` script implements a robust block for parsing SMM traffic:
`"inst_", "instagram", "stories", "story", "post", "thread"`.
This allows precise identification of organic and paid social media traffic even amidst dirty UTM tagging, which is especially critical when bloggers or influencers provide broken links.

## 4. Potential Growth Areas

### Evolution of the Client DIM Table (SCD)
Currently, the `dim_clients` table operates on a **Slowly Changing Dimension (SCD) Type 1** principle.
* This means that if a client changes their citizenship, the current system will *overwrite* the old citizenship with the new one. The history of them once being a citizen of Country A before becoming a citizen of Country B is lost.
* A potential growth area for future project iterations is migrating to **SCD Type 2**, where each change in a client profile generates a new row tagged with `valid_from` and `valid_to` markers. This will enhance retrospective analysis (e.g., what was the client's status at the moment of payment).

### Hidden Potential: "Time to First Payment"
Because the system is already capable of perfectly mapping `add_time / created_at` (deal creation) with `payment_date` (date of first payment), a new KPI metric can easily be introduced: **Sales Cycle Length**.
Adding the delta in days between these two dates to Looker Studio will allow the business to forecast cash flow gaps and pinpoint exactly how many weeks it takes, on average, for a lead to "warm up" across various UTM sources.

---

## Summary of the Architectural Approach
This BI project demonstrates a deep understanding not only of data extraction and processing technologies (Python, BigQuery, SQL), but also of real-world business constraints (human factors in CRM usage, dirty data, complex financial models). Solutions like generating synthetic events, compensating for manual data entry errors, and employing a hybrid metric blending strategy (Data Blending + SQL Views) successfully transform poorly-structured sources into a reliable tool for managerial decision-making.
