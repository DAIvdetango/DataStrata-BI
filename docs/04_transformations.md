# Business Transformations

This section describes the business logic for cleansing, enriching, and transforming raw data from source systems prior to analysis.

## 1. Cleansing and Normalizing Financial Data

Primary issue: payments are exported to batch files manually or semi-automatically, leading to frequent data entry errors by managers.
The `payments_pipeline.py` script resolves the following issues:

* **Currency Cleansing (`currency`):**
  * The script filters out junk values: URL links, phrases like "none - cash", "payment in office".
  * Standardizes non-conformant currency codes: `P6_` or `RUB` (Cyrillic) is converted to the standard `RUB`.
  * Validates values against a permitted list (RUB, EUR, USD, TRY).
* **Fixing Swapped Columns:**
  * If `currency` contains text with a service name (e.g., "Blue Card", "Apostille"), the script algorithmically "swaps" the values: it shifts the text to the `product_name` column and attempts to find the actual amount in `currency` or clears the field.
* **Amounts (`payment_amount_eur`):**
  * Removes "€" symbols and non-breaking spaces; standardizes decimal points (replacing commas with dots) to allow conversion to the `FLOAT64` numeric data type.
* **Payment Forms (`payment_form`):**
  * Regular expressions (Regex) are used to unify spelling variations (e.g., "Payment 100%" → "100%", "repeat payment" → "Post-payment 50%", "ind. conditions" → "Individual conditions").

## 2. Traffic Source Classification (Lead Source)

The `kommo_to_bq_full_pipeline.py` pipeline includes complex custom logic to determine the true source of a lead based on `utm` tags. This is handled by the `classify_lead_source()` function:

1. **A-Level (UTM Source):** If `utm_source` is populated and matches a whitelist (google_ads, yandex, meta, telegram), this value is used.
2. **B-Level (Campaign Fallback):** If `utm_source` is empty or uninformative, the source is determined by keyword occurrences in the campaign name (`utm_campaign`):
   * "site" → organic
   * "telegram" → smm
   * "google" → google_ads
   * "direct" → yandex
3. **C-Level (Medium Fallback):** Determines CRM traffic (mailings, messengers).
4. **SMM Prefixes:** Tags like `inst_`, `stories`, `post`, `thread` unambiguously classify the source as `smm`.

## 3. Reconstructing Skipped Stages (Synthetic Events)

`stage_history` is constructed from the Kommo event stream: actual stage change events are processed, and synthetic events are added on top of them to fill gaps.

**Key Business Problem:**
Managers using the CRM can drag deals forward through multiple stages at once (e.g., from "New Request" straight to "Contract Signed"), skipping "In Progress", "Qualified", "Offer Sent". For funnel analysis, this means intermediate stage conversions will be skewed, and Stage Duration calculations will break.

**Solution: Generating Synthetic Events**
A "skip" detection mechanism is implemented within the stage events generation module (`stage_history`):
1. The script maps stage IDs to their physical order (`sort` value) in the CRM.
2. If the difference between the "before stage" and "after stage" is more than one pipeline step, the script calculates the missed window stages.
3. These skipped stages are artificially inserted into the `events` array with timestamps decremented by milliseconds.
4. These records are flagged with `synthetic = TRUE`.

**Result:**
SQL queries that calculate lead progression through the funnel observe a continuous deal journey without gaps. This is critical for accurately calculating Funnel Drop-off.

---

-> **Read next:** [BI Layer and Visualization (05_bi_layer.md)](05_bi_layer.md)
