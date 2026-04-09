# Data Quality

During the analysis of the current codebase and project structure, several systemic data quality issues were identified. These issues affect the architecture (forcing more complex ETL code) and can lead to analytical distortions.

## 1. CRM Structure Issues (Client Linkage)

Linkage between deals within the CRM occurs through a shared entity (the client / `client_id`).
* **Description:** A client can have a deal in "Initial Consultation" and simultaneously another deal in "Residence Permit".
* **Problem:** Lacking a clear End-to-end deal ID across pipelines (different products for the same client), it becomes difficult to track the full Life-Time Value (LTV), from the first click attribution (UTM) down to cross-sells.

## 2. Skipped Stages and the Human Factor

Managers frequently deviate from linear pipeline deal progression.
* **Description:** Pipelines assume a flow of: Stage A → Stage B → Stage C. In reality, deals "jump" from A to C.
* **Problem:** This breaks conversion metrics.
* **Workaround:** The system successfully resolves this issue by generating `synthetic` events (see [Transformations](04_transformations.md)). However, this treats the symptom, not the root cause in the business process.

## 3. Dirty Textual Data (Payments)

The largest volume of "dirty" data is generated during financial transaction entry (batch input / Custom Fields in the CRM).

Identified issues based on the `clean_payments_logic` script analysis:
1. **Junk in Currencies:** Managers enter URL links and comments ("cash payment in office", "none - cash") into numeric/currency fields.
2. **Swapped Columns:** Frequent errors occur where the operator enters a service name ("Business Consultation", "Blue Card") into the "Currency" column, and either omits the currency entirely or puts it in the "Product" column.
3. **Inconsistent Decimal Numbers:** Amount fields contain commas, dots, non-breaking spaces (`\xa0`), and Euro symbols.

*Workaround: The current ETL handles 90% of these errors through strict regex logic.*

## 4. The Gap Between Payments and Deals (Orphan Payments)

Linkage between the financial data dump and actual KommoCRM deals is established via a strict `deal_id` matching.
* **Problem:** There is a risk of "orphan" (lost) payments when managers incorrectly specify a deal's `ID` in the batch file, or if they record a payment for a deal that is later deleted from the CRM (e.g., during duplicate merging).
* **Consequence:** Financial discrepancies arise between the actual bank balance and the total aggregated `payment_amount` in the dashboard.

---

-> **Read next:** [Process Improvement Recommendations (07_recommendations.md)](07_recommendations.md)
