"""
Payments ETL Pipeline

Processes raw financial CSV data:
- cleans inconsistent values
- normalizes currencies and formats
- validates data quality
- loads into BigQuery via staging + MERGE

Designed for real-world messy financial inputs.
"""
import os
import re
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from google.cloud import bigquery

# ============================================================================
# CONFIGURATION
# ============================================================================

# Path to input file
INPUT_CSV = "data/payments.csv"

# BigQuery Config
PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT")
if not PROJECT_ID:
    raise ValueError("GOOGLE_CLOUD_PROJECT is not set")
DATASET_ID = "kommo_data"
TABLE_NAME = "deals_paid"
STAGE_TABLE_NAME = "deals_paid_staging"

# Validation Lists
VALID_CURRENCIES = {"RUB", "EUR", "USD", "TRY"}
VALID_PAYMENT_METHODS = {"Bank", "Cash", "Stripe", "Cryptocurrency", "Rub"}
VALID_PAYMENT_FORMS = {"Постоплата 50%", "Предоплата 50%", "100%",
    "Индивидуальные условия"}

# Logging Setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ============================================================================
# LOGIC FROM payments_1.py (CLEANING & TRANSFORMATION)
# ============================================================================

def parse_mixed_datetime(series):
    """Function to process mixed date formats."""
    # Attempt 1: dayfirst=True (for DD.MM.YYYY or DD-MM-YYYY)
    result = pd.to_datetime(series, dayfirst=True, utc=True, errors='coerce')

    # Attempt 2: for strings that failed to parse, use specific format
    mask = result.isna() & series.notna()
    if mask.any():
        result[mask] = pd.to_datetime(
            series[mask],
            format='%Y-%m-%d %H:%M:%S',
            utc=True,
            errors='coerce'
        )
    return result

def clean_payments_logic(df: pd.DataFrame) -> pd.DataFrame:
    """
    Cleaning and transformation logic.
    Includes renaming, cleaning currencies, amounts, and payment forms.
    """
    logger.info("Starting data processing...")

    # 1. Drop Unnamed columns
    columns_to_drop = ['Unnamed: 16', 'Unnamed: 17', 'Unnamed: 18', 'Unnamed: 19']
    df = df.drop(columns=[col for col in columns_to_drop if col in df.columns])

    # 2. Rename columns
    # NOTE: Source column names preserved (CRM export language)
    rename_mapping = {
        'Deal - Deal created on- ': 'add_time',
        'Deal - Owner': 'deal_owner',
        'Deal - Номер счета': 'invoice_number',
        'Deal - Title': 'deal_title',
        'Deal - Pipeline': 'pipeline_name',
        'Deal - Status': 'deal_status',
        'Дата оплаты': 'payment_date',
        'Deal - Deal value': 'deal_value',
        'Deal - Форма оплаты': 'payment_form',
        'Deal - Способ оплаты': 'payment_method',
        'Deal - Currency': 'currency',
        'Deal - Product name': 'product_name',
        'Deal - Product price': 'product_price',
        'Длина сделки от консультации': 'revenue_type',
        'ID': 'deal_id',
        'Оплата в евро': 'payment_amount_eur'
    }
    df = df.rename(columns=rename_mapping)

    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].astype("string").str.strip()

    # 3. Processing date columns
    df['add_time'] = df['add_time'].replace(['nan', 'NaN', 'None', ''], pd.NA)
    df['add_time'] = parse_mixed_datetime(df['add_time'])
    df['payment_date'] = pd.to_datetime(df['payment_date'], utc=True, errors='coerce')

    # Filling NaT gaps
    df['add_time'] = df['add_time'].fillna(df['payment_date'])

    # 5. Clean Currency (Complex logic from clean_payments_2024)
    # Valid currencies (for filtering)
    valid_currencies_set = {'RUB', 'EUR', 'USD', 'TRY', 'P6_'}
    url_pattern = r'https?://[^\s]+'
    # NOTE: Values remain in original language due to CRM constraints
    cash_phrases = {
        'нету - наличка', 'оплата наличными в офисе', 'оплата в офисе',
        'оплатили в офисе', 'наличными в офисе', 'оплата кэш',
        'оплата кэш в офисе', 'кэш'
    }
    service_names = {
        'Anabin', 'Chancenkarte', 'Chancekarte', 'Freelance', 'Family / only partner',
        'Career Start', 'Law consultation long', 'Tax consultation',
        'Blue Card', 'Career Center', 'Family / partner & children',
        'Migration consultation short', 'Family / Children to Chancenkarte',
        'Remote', 'Remote (bk)', 'Service', 'Service (другое)', 'Apostille', 'Апостиль',
        'Permanent Residence', 'ZAB', 'Work permit', 'ВНЖ по работе', 'Воссоединение',
        'Поиск работы', 'Внесение специальности в Анабин', 'Голубая карта большая',
        'Налоговая консультация', 'Юридическая консультация', 'Бизнес-консультация',
        'Career consultation'
    }

    # Transition date logic from payments_1
    transition_date = pd.to_datetime('2024-09-01').tz_localize('UTC')

    for idx in df.index:
        add_time = df.loc[idx, 'add_time']
        currency_value = df.loc[idx, 'currency']
        product_value = df.loc[idx, 'product_name'] if 'product_name' in df.columns else None

        if pd.isna(currency_value):
            continue

        currency_str = str(currency_value).strip()

        # STRATEGY 1: Garbage clearing
        if re.match(url_pattern, currency_str):
            df.loc[idx, 'currency'] = None
            continue

        if currency_str.lower() in cash_phrases:
            df.loc[idx, 'currency'] = None
            continue

        # STRATEGY 2: Fixing swapped columns
        is_service = any(service.lower() in currency_str.lower() for service in service_names)

        # Check if date is valid before comparing
        is_after_transition = False
        if pd.notna(add_time) and isinstance(add_time, pd.Timestamp):
             is_after_transition = add_time >= transition_date

        if is_after_transition or is_service:
            if is_service and product_value is not None:
                df.loc[idx, 'currency'] = product_value
                df.loc[idx, 'product_name'] = currency_str

                # Re-check new currency
                new_currency = str(df.loc[idx, 'currency']).strip()
                if re.match(url_pattern, new_currency) or new_currency.lower() in cash_phrases:
                    df.loc[idx, 'currency'] = None
                continue

        # STRATEGY 3: Final validation
        curr_val = str(df.loc[idx, 'currency']).strip().upper()
        if curr_val and curr_val not in valid_currencies_set:
            if not (len(curr_val) == 3 and curr_val.isalpha()):
                df.loc[idx, 'currency'] = None
            else:
                df.loc[idx, 'currency'] = curr_val

    if "currency" in df.columns:
        s = df["currency"].astype("string")
        s = s.str.strip().str.replace(r"\s+", "", regex=True).str.upper()
        s = s.replace({"P6_": "RUB", "РУБ": "RUB"})
        s = s.where(s.isin({"RUB", "EUR", "USD", "TRY"}), pd.NA)
        df["currency"] = s

    # 6. Clean payment_amount_eur
    if 'payment_amount_eur' in df.columns:
        df["payment_amount_eur"] = (
            df["payment_amount_eur"]
            .astype(str)
            .str.replace("€", "", regex=False)
            .str.replace("\xa0", "", regex=False)
            .str.replace(" ", "", regex=False)
            .str.replace(".", "", regex=False)
            .str.replace(",", ".", regex=False)
            .str.strip()
        )
        df["payment_amount_eur"] = pd.to_numeric(df["payment_amount_eur"], errors="coerce")

    # 7. Clean deal_id
    if 'deal_id' in df.columns:
        df['deal_id'] = pd.to_numeric(df['deal_id'], errors='coerce')

    # 8. Clean Payment Method
    if 'payment_method' in df.columns:
        s = df["payment_method"].astype("string").str.strip()
        s_norm = s.str.lower().str.replace(r"\s+", " ", regex=True)

        s = s.mask(s_norm.isin({"руб счет", "рубсчет", "rub счет"}), "Rub")
        s = s.mask(s_norm.eq("cash"), "Cash")
        s = s.mask(s_norm.eq("bank"), "Bank")
        s = s.mask(s_norm.eq("stripe"), "Stripe")
        s = s.mask(s_norm.eq("cryptocurrency"), "Cryptocurrency")

        df["payment_method"] = s

    # 9. Clean Payment Form
    if 'payment_form' in df.columns:
        df['payment_form'] = (
            df['payment_form']
            .astype(str)
            .str.strip()
            .str.replace(r'\s+', ' ', regex=True)
        )

        # Regex replacements
        df['payment_form'] = df['payment_form'].replace({
            r'^Индивидуальные условия.*': 'Индивидуальные условия',
            r'^Повторный платеж.*': 'Постоплата 50%',
            r'^постоплата 50%': 'Постоплата 50%',
            r'^предоплата 50%': 'Предоплата 50%',
            r'^Оплата\s*100%$': '100%',
            r'^100%$': '100%',
            r'^индивидуальные условия.*': 'Индивидуальные условия',
            r'^повтор.*платеж.*': 'Постоплата 50%',
            r'^оплата\s*100%$': '100%'
        }, regex=True)

    # 10. Rename revenue_type -> deal_source
    if 'revenue_type' in df.columns:
        df = df.rename(columns={"revenue_type": "deal_source"})

    # 11. Select Final Columns
    final_columns = [
        "add_time",
        "deal_id",
        "invoice_number",
        "deal_title",
        "currency",
        "payment_amount_eur",
        "payment_date",
        "payment_form",
        "payment_method",
        "deal_source",
        "deal_owner",
    ]

    # Ensure all columns exist
    for col in final_columns:
        if col not in df.columns:
            df[col] = None

    df = df[final_columns]

    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].astype("string").str.strip()

    logger.info("Data processing completed.")
    return df

# ============================================================================
# VALIDATION LOGIC (NEW REQUIREMENT)
# ============================================================================

def validate_data(df: pd.DataFrame):
    """
    Checking value normalization.
    Outputs warnings to the log for values outside whitelists.
    """
    logger.info("Starting data validation...")

    # Currency
    invalid_currencies = df[~df['currency'].isin(VALID_CURRENCIES) & df['currency'].notna()]['currency'].unique()
    if len(invalid_currencies) > 0:
        logger.warning(f"⚠️ Found invalid currency values: {invalid_currencies}")

    # Payment Method
    invalid_methods = df[~df['payment_method'].isin(VALID_PAYMENT_METHODS) & df['payment_method'].notna()]['payment_method'].unique()
    if len(invalid_methods) > 0:
        logger.warning(f"⚠️ Found invalid payment_method values: {invalid_methods}")

    # Payment Form
    invalid_forms = df[~df['payment_form'].isin(VALID_PAYMENT_FORMS) & df['payment_form'].notna()]['payment_form'].unique()
    if len(invalid_forms) > 0:
        logger.warning(f"⚠️ Found invalid payment_form values: {invalid_forms}")

    logger.info("Validation completed.")

# ============================================================================
# LOGIC FROM kommo_tobq_0_ipynb___.py (BIGQUERY LOADING)
# ============================================================================

def prepare_types_for_bq(df: pd.DataFrame) -> pd.DataFrame:
    """Type casting before loading to BQ."""
    df = df.copy()

    # INT64
    if "deal_id" in df.columns:
        df["deal_id"] = pd.to_numeric(df["deal_id"], errors="coerce").astype("Int64")

    # STRING
    if "invoice_number" in df.columns:
        df["invoice_number"] = df["invoice_number"].astype(str)
        # replace 'nan' string with None if needed, but BQ handles string

    # FLOAT
    if "payment_amount_eur" in df.columns:
        df["payment_amount_eur"] = pd.to_numeric(df["payment_amount_eur"], errors="coerce")

    # TIMESTAMP
    for col in ["add_time", "payment_date"]:
        if col in df.columns:
            df[col] = (
                pd.to_datetime(df[col], errors="coerce", utc=True)
                .dt.floor("us")
                .dt.tz_localize(None)
            )

    # Object -> String for others
    for col in df.select_dtypes(include=["object"]).columns:
        df[col] = df[col].where(df[col].notnull(), None)

    return df

def load_to_bigquery(df: pd.DataFrame):
    """
    Loading to BigQuery using a staging table and MERGE.
    """
    logger.info("Preparing for BigQuery loading...")

    client = bigquery.Client(project=PROJECT_ID)
    stage_ref = f"{PROJECT_ID}.{DATASET_ID}.{STAGE_TABLE_NAME}"
    target_ref = f"{PROJECT_ID}.{DATASET_ID}.{TABLE_NAME}"

    # 1. Type casting
    df_bq = prepare_types_for_bq(df)

    # 2. Schema
    schema = [
        bigquery.SchemaField("add_time", "TIMESTAMP"),
        bigquery.SchemaField("deal_id", "INT64"),
        bigquery.SchemaField("invoice_number", "STRING"),
        bigquery.SchemaField("deal_title", "STRING"),
        bigquery.SchemaField("currency", "STRING"),
        bigquery.SchemaField("payment_amount_eur", "FLOAT64"),
        bigquery.SchemaField("payment_date", "TIMESTAMP"),
        bigquery.SchemaField("payment_form", "STRING"),
        bigquery.SchemaField("payment_method", "STRING"),
        bigquery.SchemaField("deal_source", "STRING"),
        bigquery.SchemaField("deal_owner", "STRING"),
    ]

    # 3. Loading into Staging
    logger.info(f"Loading into staging table: {stage_ref}")
    job_cfg = bigquery.LoadJobConfig(
        write_disposition="WRITE_TRUNCATE",
        schema=schema
    )

    client.load_table_from_dataframe(
        df_bq,
        stage_ref,
        job_config=job_cfg
    ).result()

    logger.info("✅ deals_paid_staging loaded")

    # 4. MERGE
    logger.info(f"Executing MERGE into table: {target_ref}")
    merge_sql = f"""
    MERGE `{target_ref}` T
    USING `{stage_ref}` S
    ON T.deal_id = S.deal_id
       AND T.invoice_number = S.invoice_number

    WHEN MATCHED THEN UPDATE SET
        deal_title = S.deal_title,
        currency = S.currency,
        payment_amount_eur = S.payment_amount_eur,
        payment_date = S.payment_date,
        payment_form = S.payment_form,
        payment_method = S.payment_method,
        deal_source = S.deal_source,
        deal_owner = S.deal_owner,
        add_time = S.add_time

    WHEN NOT MATCHED THEN
    INSERT (
        add_time,
        deal_id,
        invoice_number,
        deal_title,
        currency,
        payment_amount_eur,
        payment_date,
        payment_form,
        payment_method,
        deal_source,
        deal_owner
    )
    VALUES (
        S.add_time,
        S.deal_id,
        S.invoice_number,
        S.deal_title,
        S.currency,
        S.payment_amount_eur,
        S.payment_date,
        S.payment_form,
        S.payment_method,
        S.deal_source,
        S.deal_owner
    )
    """

    client.query(merge_sql).result()
    logger.info("✅ MERGE into deals_paid completed")

    # 5. Removing Staging
    client.delete_table(stage_ref, not_found_ok=True)
    logger.info("♻️ deals_paid_staging removed")


# ============================================================================
# MAIN PIPELINE
# ============================================================================

def run_pipeline():
    logger.info("=" * 50)
    logger.info("STARTING PAYMENTS PIPELINE")
    logger.info("=" * 50)

    # 1. Loading data
    logger.info(f"Reading file: {INPUT_CSV}")
    if not os.path.exists(INPUT_CSV):
        logger.error(f"File {INPUT_CSV} not found!")
        return

    df = pd.read_csv(INPUT_CSV)
    logger.info(f"Loaded rows: {len(df)}")

    # 2. Data Processing
    df_clean = clean_payments_logic(df)
    df_clean = df_clean.drop_duplicates(subset=["deal_id", "invoice_number"])

    # 3. Logs
    logger.info("\n=== STATS BEFORE LOAD ===")
    logger.info(f"Payment Methods:\n{df_clean['payment_method'].value_counts().to_string()}")
    logger.info(f"Payment Forms:\n{df_clean['payment_form'].value_counts().to_string()}")
    logger.info(f"Currencies:\n{df_clean['currency'].value_counts().to_string()}")
    logger.info("=========================\n")

    # 4. Validation control
    validate_data(df_clean)

    # 5. Loading to BigQuery
    try:
        load_to_bigquery(df_clean)
        logger.info("PIPELINE COMPLETED SUCCESSFULLY")
    except Exception as e:
        logger.error(f"Error during BigQuery load: {e}")
        raise

if __name__ == "__main__":
    run_pipeline()