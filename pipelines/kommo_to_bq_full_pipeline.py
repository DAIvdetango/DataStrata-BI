import os
import time
import uuid
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import requests
import pandas as pd
from google.cloud import bigquery
 
 
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
 
 
PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT")
if not PROJECT_ID:
    raise ValueError("GOOGLE_CLOUD_PROJECT is not set")
DATASET_ID = "kommo_data"
DOMAIN = os.getenv("KOMMO_DOMAIN")
if not DOMAIN:
    raise ValueError("KOMMO_DOMAIN is not set")
ACCESS_TOKEN = os.getenv("KOMMO_ACCESS_TOKEN")
BASE_URL = f"https://{DOMAIN}/api/v4"
 
if not ACCESS_TOKEN:
    raise ValueError("KOMMO_ACCESS_TOKEN is not set")
 
HEADERS = {
    "Authorization": f"Bearer {ACCESS_TOKEN}",
    "Content-Type": "application/json",
}
 
DEALS_TABLE_NAME = "fact_deals"
CLIENTS_TABLE_NAME = "dim_clients"
STAGE_HISTORY_TABLE_NAME = "stage_history"
TABLE_ID_DEALS = f"{PROJECT_ID}.{DATASET_ID}.{DEALS_TABLE_NAME}"
 
 
# NOTE: Source column names preserved (CRM export language)
RENAME_MAP = {
    "Профессия": "profession",
    "Образование": "education",
    "Доход": "income",
    "Страна обращения": "country_inquiry",
    "Возраст": "age",
    "Сегмент": "segment",
    "Номер счета клиента": "payment_invoice",
    "Форма оплаты": "payment_form",
    "Способ оплаты": "payment_method",
    "Дата оплаты": "payment_date",
    "Страна по ip (авто)": "country_ip_auto",
}
 
# NOTE: Source column names preserved (CRM export language)
EXCLUDE_FIELDS = {
    "Точка Б (цель клиента)",
    "Боль (почему хочет прийти к этой цели?)",
    "Срочность (когда готов переехать?/почему пришел именно сейчас?)",
    "Дата связи с клиентом:",
    "План по след звонку",
    "Обратная связь по оплате",
}
 
ALLOWED_COLUMNS = {
    "deal_id",
    "client_id",
    "deal_title",
    "pipeline_id",
    "pipeline_name",
    "stage_id",
    "stage_name",
    "price",
    "responsible_user_id",
    "responsible_user_name",
    "created_by",
    "created_at",
    "updated_at",
    "closed_at",
    "is_deleted",
    "loss_reason_id",
    "loss_reason_name",
    "profession",
    "education",
    "income",
    "country_inquiry",
    "age",
    "segment",
    "payment_invoice",
    "payment_form",
    "payment_method",
    "payment_date",
    "country_ip_auto",
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_content",
    "utm_term",
    "lead_source_group",
}
 
VALID_SOURCES = {
    "google_ads",
    "yandex",
    "meta",
    "youtube",
    "smm",
    "telegram",
    "telegram_bot",
    "partnership",
    "organic",
    "crm",
    "influence",
    "webinar",
    "offline",
    "referral_program",
    "existing",
}
 
SMM_PREFIXES = (
    "inst_",
    "instagram",
    "stories",
    "story",
    "post",
    "thread",
)
 
 
def get_all_pages(endpoint: str) -> List[Dict]:
    data: List[Dict] = []
    page = 1
    limit = 250
 
    while True:
        params = {"page": page, "limit": limit}
        resp = requests.get(f"{BASE_URL}/{endpoint}", headers=HEADERS, params=params, timeout=30)
        logger.info(f"{endpoint} | page {page} | status {resp.status_code}")
 
        if resp.status_code != 200:
            logger.error(resp.text[:200])
            break
 
        try:
            result = resp.json()
        except Exception:
            logger.error("Invalid JSON")
            break
 
        embedded = result.get("_embedded", {})
        key = next(iter(embedded), None)
        items = embedded.get(key, []) if key else []
 
        if not items:
            break
 
        data.extend(items)
 
        if len(items) < limit:
            break
 
        page += 1
        time.sleep(0.2)
 
    return data
 
 
def load_mappings() -> Tuple[Dict, Dict[str, pd.DataFrame]]:
    mappings: Dict = {}
    dfs: Dict[str, pd.DataFrame] = {}
 
    logger.info("   Loading pipelines and statuses...")
    pipelines_raw = get_all_pages("leads/pipelines")
    pipeline_rows, status_rows = [], []
 
    for pipeline in pipelines_raw:
        pipeline_rows.append(
            {
                "pipeline_id": pipeline["id"],
                "pipeline_name": pipeline["name"],
                "sort": pipeline.get("sort"),
            }
        )
        for status in pipeline.get("_embedded", {}).get("statuses", []):
            status_rows.append(
                {
                    "status_id": status["id"],
                    "status_name": status["name"],
                    "pipeline_id": pipeline["id"],
                    "pipeline_name": pipeline["name"],
                    "sort": status.get("sort"),
                    "is_final": status.get("is_final", False),
                }
            )
 
    df_pipelines = pd.DataFrame(pipeline_rows)
    df_statuses = pd.DataFrame(status_rows)
    mappings["pipeline_id"] = dict(zip(df_pipelines.pipeline_id, df_pipelines.pipeline_name))
    mappings["status_id"] = dict(zip(df_statuses.status_id, df_statuses.status_name))
    dfs["pipelines"] = df_pipelines
    dfs["statuses"] = df_statuses
 
    logger.info("   Loading users...")
    users_raw = get_all_pages("users")
    user_rows = []
    for u in users_raw:
        name = f"{u.get('name', '')} {u.get('first_name', '')}".strip() or str(u["id"])
        user_rows.append({"user_id": u["id"], "user_name": name})
 
    df_users = pd.DataFrame(user_rows)
    mappings["responsible_user_id"] = dict(zip(df_users.user_id, df_users.user_name))
    dfs["users"] = df_users
 
    logger.info("   Loading loss_reasons...")
    loss_resp = requests.get(f"{BASE_URL}/leads/loss_reasons", headers=HEADERS, timeout=30)
    if loss_resp.status_code == 200:
        loss_reasons = loss_resp.json().get("_embedded", {}).get("loss_reasons", [])
        loss_rows = [
            {"loss_reason_id": lr["id"], "loss_reason_name": lr["name"], "sort": lr.get("sort")}
            for lr in loss_reasons
        ]
        df_loss = (
            pd.DataFrame(loss_rows)
            if loss_rows
            else pd.DataFrame(columns=["loss_reason_id", "loss_reason_name", "sort"])
        )
        mappings["loss_reason_id"] = dict(zip(df_loss["loss_reason_id"], df_loss["loss_reason_name"]))
        dfs["loss_reasons"] = df_loss
        logger.info(f"   ✅ {len(df_loss)} loss_reasons loaded")
    else:
        logger.warning("   ❌ Failed to load loss_reasons")
        dfs["loss_reasons"] = pd.DataFrame(columns=["loss_reason_id", "loss_reason_name", "sort"])
        mappings["loss_reason_id"] = {}
 
    return mappings, dfs
 
 
def normalize_deals(raw_deals: List[Dict], mappings: Dict) -> pd.DataFrame:
    logger.info("   Normalizing deals...")
    rows = []
    seen_new_fields: set = set()
 
    for idx, d in enumerate(raw_deals):
        try:
            custom_fields: Dict = {}
            for cf in (d.get("custom_fields_values") or []):
                if not cf or not isinstance(cf, dict):
                    continue
                field_name = cf.get("field_name")
                values = cf.get("values") or []
                if not (field_name and values):
                    continue
                if field_name in EXCLUDE_FIELDS:
                    continue
 
                new_name = RENAME_MAP.get(
                    field_name,
                    field_name.lower()
                    .replace(" ", "_")
                    .replace(":", "")
                    .replace("?", "")
                    .replace("(", "")
                    .replace(")", ""),
                )
 
                if new_name not in ALLOWED_COLUMNS:
                    if new_name not in seen_new_fields:
                        seen_new_fields.add(new_name)
                        logger.warning(f"   ⚠️ New field: field_name='{field_name}', column='{new_name}'")
                    continue
 
                custom_fields[new_name] = values[0].get("value") if values else None
 
            contacts = d.get("_embedded", {}).get("contacts") or []
            main_contact = next((c for c in contacts if c.get("is_main")), contacts[0] if contacts else None)
            client_id = main_contact["id"] if main_contact else None
 
            row = {
                "deal_id": d.get("id"),
                "client_id": client_id,
                "deal_title": d.get("name"),
                "pipeline_id": d.get("pipeline_id"),
                "pipeline_name": mappings["pipeline_id"].get(d.get("pipeline_id")),
                "stage_id": d.get("status_id"),
                "stage_name": mappings["status_id"].get(d.get("status_id")),
                "price": d.get("price"),
                "responsible_user_id": d.get("responsible_user_id"),
                "responsible_user_name": mappings["responsible_user_id"].get(d.get("responsible_user_id")),
                "created_by": d.get("created_by"),
                "created_at": pd.to_datetime(d["created_at"], unit="s", utc=True) if d.get("created_at") else None,
                "updated_at": pd.to_datetime(d["updated_at"], unit="s", utc=True) if d.get("updated_at") else None,
                "closed_at": pd.to_datetime(d["closed_at"], unit="s", utc=True) if d.get("closed_at") else None,
                "is_deleted": d.get("is_deleted", False),
                "loss_reason_id": d.get("loss_reason_id"),
                "loss_reason_name": mappings["loss_reason_id"].get(d.get("loss_reason_id")),
            }
            row.update(custom_fields)
            rows.append(row)
        except Exception as e:
            logger.warning(f"   Skip deal #{idx} (ID:{d.get('id')}): {e}")
 
    df = pd.DataFrame(rows)
    existing_allowed_cols = [c for c in sorted(ALLOWED_COLUMNS) if c in df.columns]
    df = df[existing_allowed_cols]
    logger.info(f"   ✅ {len(df)} deals normalized ({len(df.columns)} columns)")
    return df
 
 
def cast_deals_types(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("   Casting data types...")
    df = df.copy()
 
    for col in ["created_at", "updated_at", "closed_at", "payment_date"]:
        if col in df.columns:
            if col == "payment_date":
                df[col] = pd.to_datetime(pd.to_numeric(df[col], errors="coerce"), unit="s", utc=True)
            else:
                df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")
 
    for col in ["price", "income", "age"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
 
    for col in [
        "deal_id",
        "client_id",
        "pipeline_id",
        "stage_id",
        "responsible_user_id",
        "created_by",
        "loss_reason_id",
    ]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
 
    if "is_deleted" in df.columns:
        df["is_deleted"] = df["is_deleted"].astype("boolean")
 
    logger.info("   ✅ Types casted")
    return df
 
 
def is_smm_campaign(camp: str) -> bool:
    return any(camp.startswith(p) for p in SMM_PREFIXES)
 
 
def classify_lead_source(row: pd.Series) -> str:
    src = row.get("utm_source") or ""
    med = row.get("utm_medium") or ""
    camp = row.get("utm_campaign") or ""
 
    if src in VALID_SOURCES:
        return src
 
    if camp == "site":
        return "organic"
    if camp == "telegram":
        return "smm"
    if camp == "seeding":
        return "telegram"
    if is_smm_campaign(camp):
        return "smm"
    if "google" in camp:
        return "google_ads"
    if "yandex" in camp or "direct" in camp:
        return "yandex"
    if "webinar" in camp:
        return "webinar"
    if "offline" in camp:
        return "offline"
 
    if med in {"email", "crm", "newsletter", "sms", "messenger"}:
        return "crm"
 
    return "undefined"
 
 
def normalize_utm_fields(df: pd.DataFrame) -> pd.DataFrame:
    utm_fields = ["utm_source", "utm_medium", "utm_campaign", "utm_content"]
 
    for field in utm_fields:
        if field in df.columns:
            s = df[field].where(df[field].notna(), None)
 
            def _norm(v):
                if v is None:
                    return None
                v = str(v).strip().lower()
                return v if v else None
 
            df[field] = s.map(_norm)
    return df
 
 
def add_lead_source_group(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("   Classifying lead_source_group...")
    df = normalize_utm_fields(df)
    df["lead_source_group"] = df.apply(classify_lead_source, axis=1)
    logger.info("   ✅ Lead sources classified")
    return df
 
 
def transform_deals(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("   Transforming payment_form...")
    if "payment_form" in df.columns:
        df["payment_form"] = df["payment_form"].replace("Оплата 100%", "100%")
    logger.info("   ✅ Transformation completed")
    return df
 
 
def get_deals_schema() -> List:
    return [
        bigquery.SchemaField("deal_id", "INT64"),
        bigquery.SchemaField("deal_title", "STRING"),
        bigquery.SchemaField("client_id", "INT64"),
        bigquery.SchemaField("pipeline_id", "INT64"),
        bigquery.SchemaField("pipeline_name", "STRING"),
        bigquery.SchemaField("stage_id", "INT64"),
        bigquery.SchemaField("stage_name", "STRING"),
        bigquery.SchemaField("price", "INT64"),
        bigquery.SchemaField("responsible_user_id", "INT64"),
        bigquery.SchemaField("responsible_user_name", "STRING"),
        bigquery.SchemaField("created_by", "INT64"),
        bigquery.SchemaField("created_at", "TIMESTAMP"),
        bigquery.SchemaField("updated_at", "TIMESTAMP"),
        bigquery.SchemaField("closed_at", "TIMESTAMP"),
        bigquery.SchemaField("is_deleted", "BOOL"),
        bigquery.SchemaField("loss_reason_id", "INT64"),
        bigquery.SchemaField("loss_reason_name", "STRING"),
        bigquery.SchemaField("profession", "STRING"),
        bigquery.SchemaField("education", "STRING"),
        bigquery.SchemaField("country_inquiry", "STRING"),
        bigquery.SchemaField("age", "INT64"),
        bigquery.SchemaField("segment", "STRING"),
        bigquery.SchemaField("lead_source_group", "STRING"),
        bigquery.SchemaField("utm_source", "STRING"),
        bigquery.SchemaField("utm_medium", "STRING"),
        bigquery.SchemaField("utm_campaign", "STRING"),
        bigquery.SchemaField("utm_content", "STRING"),
        bigquery.SchemaField("utm_term", "STRING"),
        bigquery.SchemaField("payment_invoice", "STRING"),
        bigquery.SchemaField("payment_form", "STRING"),
        bigquery.SchemaField("payment_method", "STRING"),
        bigquery.SchemaField("payment_date", "TIMESTAMP"),
        bigquery.SchemaField("country_ip_auto", "STRING"),
        bigquery.SchemaField("loaded_at", "TIMESTAMP"),
    ]
 
 
def prepare_deals_for_bq(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("   Preparing for BigQuery...")
    df = df.copy()
 
    ts_cols = ["created_at", "updated_at", "closed_at", "payment_date"]
    for col in ts_cols:
        if col in df.columns:
            s = df[col].where(df[col].notna(), None)
            s = s.map(lambda v: None if isinstance(v, str) and not v.strip() else v)
            df[col] = pd.to_datetime(s, utc=True, errors="coerce")
 
    int_cols = [
        "deal_id",
        "pipeline_id",
        "client_id",
        "stage_id",
        "price",
        "responsible_user_id",
        "created_by",
        "age",
        "loss_reason_id",
    ]
    for col in int_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
 
    if "is_deleted" in df.columns:
        df["is_deleted"] = df["is_deleted"].fillna(False)
 
    str_cols = [
        "deal_title",
        "pipeline_name",
        "stage_name",
        "responsible_user_name",
        "loss_reason_name",
        "profession",
        "education",
        "country_inquiry",
        "segment",
        "lead_source_group",
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_content",
        "utm_term",
        "payment_invoice",
        "payment_form",
        "payment_method",
        "country_ip_auto",
    ]
    for col in str_cols:
        if col in df.columns:
            s = df[col].where(df[col].notna(), None)
 
            def _to_str_or_none(v):
                if v is None:
                    return None
                v = str(v).strip()
                return v if v else None
 
            df[col] = s.map(_to_str_or_none)
 
    logger.info("   ✅ Preparation completed")
    return df
 
 
def upsert_deals_to_bq(df: pd.DataFrame, prepared: bool = False):
    logger.info("   Loading into BigQuery...")
    client = bigquery.Client(project=PROJECT_ID)
 
    df_prepared = df if prepared else prepare_deals_for_bq(df)
 
    uid = uuid.uuid4().hex[:8]
    temp_table_id = f"{PROJECT_ID}.{DATASET_ID}._temp_deals_upsert_{uid}"
 
    temp_schema = [f for f in get_deals_schema() if f.name != "loaded_at"]
 
    job_config = bigquery.LoadJobConfig(schema=temp_schema, write_disposition="WRITE_TRUNCATE")
    job = client.load_table_from_dataframe(df_prepared, temp_table_id, job_config=job_config)
    job.result()
    logger.info(f"   ✓ Temp table loaded: {len(df_prepared)} rows → {temp_table_id}")
 
    schema_fields = [f.name for f in get_deals_schema()]
 
    update_parts = []
    for col in schema_fields:
        if col == "deal_id":
            continue
        if col == "created_at":
            update_parts.append("T.created_at = COALESCE(T.created_at, S.created_at)")
            continue
        if col == "loaded_at":
            update_parts.append("T.loaded_at = CURRENT_TIMESTAMP()")
            continue
        update_parts.append(f"T.{col} = S.{col}")
    update_set = ",\n        ".join(update_parts)
 
    insert_cols = ", ".join(schema_fields)
    insert_vals = ", ".join([f"S.{col}" if col != "loaded_at" else "CURRENT_TIMESTAMP()" for col in schema_fields])
 
    using_query = f"""
    SELECT * EXCEPT(rn)
    FROM (
        SELECT
            S.*,
            ROW_NUMBER() OVER (
                PARTITION BY deal_id
                ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
            ) AS rn
        FROM `{temp_table_id}` S
    )
    WHERE rn = 1
    """
 
    merge_query = f"""
    MERGE `{TABLE_ID_DEALS}` AS T
    USING ({using_query}) AS S
    ON T.deal_id = S.deal_id
 
    WHEN MATCHED AND (
        S.updated_at IS NOT NULL
        AND (T.updated_at IS NULL OR S.updated_at >= T.updated_at)
    ) THEN
        UPDATE SET
        {update_set}
 
    WHEN NOT MATCHED BY TARGET THEN
        INSERT ({insert_cols})
        VALUES ({insert_vals})
    """
 
    merge_job = client.query(merge_query)
    merge_job.result()
 
    stats = merge_job.dml_stats
    if stats:
        logger.info(f"   ✓ MERGE complete: inserted={stats.inserted_row_count}, updated={stats.updated_row_count}")
    else:
        logger.info("   ✓ MERGE complete")
 
    detect_missing_sql = f"""
    SELECT deal_id, deal_title, created_at, updated_at, loaded_at
    FROM `{TABLE_ID_DEALS}`
    WHERE loaded_at < TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
    """
    logger.info("   ℹ️ To analyze 'missing' deals (not updated >30 days) use the query in BQ:")
    logger.info(f"\n{detect_missing_sql}\n")
 
    client.delete_table(temp_table_id, not_found_ok=True)
    logger.info("   ✓ Temp table deleted")
 
 
def load_dim_to_bq(df: pd.DataFrame, table_name: str):
    if df.empty:
        logger.warning(f"   ⚠️ Table {table_name} is empty, skipping load.")
        return
 
    logger.info(f"   Loading dimension {table_name} into BigQuery...")
    client = bigquery.Client(project=PROJECT_ID)
    table_id = f"{PROJECT_ID}.{DATASET_ID}.{table_name}"
 
    df_prepared = df.copy()
    schema = []
 
    for col in df_prepared.columns:
        if col.endswith("_id") or col == "sort":
            df_prepared[col] = pd.to_numeric(df_prepared[col], errors="coerce").astype("Int64")
            schema.append(bigquery.SchemaField(col, "INT64"))
        elif col == "is_final":
            df_prepared[col] = df_prepared[col].fillna(False).astype(bool)
            schema.append(bigquery.SchemaField(col, "BOOL"))
        else:
            s = df_prepared[col].where(df_prepared[col].notna(), None)
 
            def _to_str_or_none(v):
                if v is None:
                    return None
                v = str(v).strip()
                return v if v else None
 
            df_prepared[col] = s.map(_to_str_or_none)
            schema.append(bigquery.SchemaField(col, "STRING"))
 
    table = bigquery.Table(table_id, schema=schema)
    client.create_table(table, exists_ok=True)
 
    job_config = bigquery.LoadJobConfig(schema=schema, write_disposition="WRITE_TRUNCATE")
    job = client.load_table_from_dataframe(df_prepared, table_id, job_config=job_config)
    job.result()
    logger.info(f"   ✓ {table_name} loaded: {len(df_prepared)} rows")
 
 
def extract_clients(raw_deals: List[Dict]) -> pd.DataFrame:
    logger.info("   Extracting clients (dim_clients)...")
 
    # NOTE: Source column names preserved (CRM export language)
    CLIENTS_RENAME_MAP = {
        "Гражданство": "citizenship",
        "ВНЖ др. страны": "residence_permit",
        "Английский уровень": "english_level",
        "Немецкий уровень": "german_level",
        "Профессия": "profession",
        "Образование": "education",
    }
 
    rows = []
 
    for d in raw_deals:
        try:
            contacts = d.get("_embedded", {}).get("contacts") or []
            main_contact = next((c for c in contacts if c.get("is_main")), contacts[0] if contacts else None)
 
            if not main_contact:
                continue
 
            client_id = main_contact.get("id")
            if not client_id:
                continue
 
            client_name = main_contact.get("name")
            created_at = pd.to_datetime(d["created_at"], unit="s", utc=True) if d.get("created_at") else None
            updated_at = pd.to_datetime(d["updated_at"], unit="s", utc=True) if d.get("updated_at") else None
 
            custom_fields = {}
            for cf in (d.get("custom_fields_values") or []):
                if not cf or not isinstance(cf, dict):
                    continue
                field_name = cf.get("field_name")
                if field_name not in CLIENTS_RENAME_MAP:
                    continue
 
                values = cf.get("values") or []
                if values:
                    custom_fields[CLIENTS_RENAME_MAP[field_name]] = values[0].get("value")
 
            row = {"client_id": client_id, "name": client_name, "created_at": created_at, "updated_at": updated_at}
            row.update(custom_fields)
            rows.append(row)
        except Exception as e:
            logger.warning(f"     Skip deal client extraction (ID:{d.get('id')}): {e}")
 
    df = pd.DataFrame(rows)
 
    if df.empty:
        logger.warning("   ⚠️ No data for clients")
        return df
 
    df["created_at"] = pd.to_datetime(df["created_at"], utc=True, errors="coerce")
    df["updated_at"] = pd.to_datetime(df["updated_at"], utc=True, errors="coerce")
    df = df.sort_values("updated_at", na_position="first")
 
    df_grouped = df.groupby("client_id", as_index=False).last()
 
    min_max_df = df.groupby("client_id", as_index=False).agg({"created_at": "min", "updated_at": "max"})
    df_grouped = df_grouped.drop(["created_at", "updated_at"], axis=1).merge(min_max_df, on="client_id", how="left")
 
    assert df_grouped["client_id"].is_unique, "dim_clients extraction failed: client_id is not unique"
    logger.info(f"   ✅ Collected {len(df_grouped)} unique clients")
    return df_grouped
 
 
def upsert_clients_to_bq(df_new: pd.DataFrame):
    logger.info("   Loading clients into BigQuery (SCD Type 1)...")
    if df_new.empty:
        logger.warning("   ⚠️ No data to load (clients are empty).")
        return
 
    client = bigquery.Client(project=PROJECT_ID)
    table_id_clients = f"{PROJECT_ID}.{DATASET_ID}.{CLIENTS_TABLE_NAME}"
 
    df_prepared = df_new.copy()
    schema = [
        bigquery.SchemaField("client_id", "INT64"),
        bigquery.SchemaField("name", "STRING"),
        bigquery.SchemaField("created_at", "TIMESTAMP"),
        bigquery.SchemaField("updated_at", "TIMESTAMP"),
    ]
 
    optional_cols = ["citizenship", "residence_permit", "english_level", "german_level", "profession", "education"]
 
    for col in optional_cols:
        schema.append(bigquery.SchemaField(col, "STRING"))
        if col not in df_prepared.columns:
            df_prepared[col] = None
 
    df_prepared["client_id"] = pd.to_numeric(df_prepared["client_id"], errors="coerce").astype("Int64")
 
    for col in ["created_at", "updated_at"]:
        if col in df_prepared.columns:
            df_prepared[col] = pd.to_datetime(df_prepared[col], utc=True, errors="coerce")
 
    for col in ["name"] + optional_cols:
        s = df_prepared[col].where(df_prepared[col].notna(), None)
 
        def _to_str_or_none(v):
            if v is None:
                return None
            v = str(v).strip()
            return v if v else None
 
        df_prepared[col] = s.map(_to_str_or_none)
 
    table = bigquery.Table(table_id_clients, schema=schema)
    client.create_table(table, exists_ok=True)
 
    uid = uuid.uuid4().hex[:8]
    temp_table_id = f"{PROJECT_ID}.{DATASET_ID}._temp_clients_upsert_{uid}"
 
    job_config = bigquery.LoadJobConfig(schema=schema, write_disposition="WRITE_TRUNCATE")
    job = client.load_table_from_dataframe(df_prepared, temp_table_id, job_config=job_config)
    job.result()
    logger.info(f"   ✓ Temp table (clients) loaded: {len(df_prepared)} rows → {temp_table_id}")
 
    schema_fields = [f.name for f in schema]
    update_set = ",\n        ".join([f"T.{col} = S.{col}" for col in schema_fields if col != "client_id"])
    insert_cols = ", ".join(schema_fields)
    insert_vals = ", ".join([f"S.{col}" for col in schema_fields])
 
    merge_query = f"""
    MERGE `{table_id_clients}` AS T
    USING `{temp_table_id}` AS S
    ON T.client_id = S.client_id
 
    WHEN MATCHED THEN
        UPDATE SET
        {update_set}
 
    WHEN NOT MATCHED BY TARGET THEN
        INSERT ({insert_cols})
        VALUES ({insert_vals})
    """
 
    merge_job = client.query(merge_query)
    merge_job.result()
 
    stats = merge_job.dml_stats
    if stats:
        logger.info(f"   ✓ MERGE clients complete: inserted={stats.inserted_row_count}, updated={stats.updated_row_count}")
    else:
        logger.info("   ✓ MERGE clients complete")
 
    client.delete_table(temp_table_id, not_found_ok=True)
    logger.info("   ✓ Temp table (clients) deleted")
 
 
def load_stage_events(since_timestamp: datetime) -> List[Dict]:
    events = []
    page = 1
    limit = 250
 
    while True:
        params = {
            "page": page,
            "limit": limit,
            "filter[entity]": "lead",
            "filter[created_at][from]": int(since_timestamp.timestamp()),
        }
 
        resp = requests.get(f"{BASE_URL}/events", headers=HEADERS, params=params, timeout=30)
        logger.info(f"events | page {page} | status {resp.status_code}")
 
        if resp.status_code != 200:
            logger.error(resp.text[:200])
            break
 
        result = resp.json()
        items = result.get("_embedded", {}).get("events", [])
 
        if not items:
            break
 
        events.extend(items)
 
        if len(items) < limit:
            break
 
        page += 1
        time.sleep(0.2)
 
    logger.info(f"   Received events: {len(events)}")
    return events
 
 
def parse_stage_history(events: List[Dict], mappings: Dict) -> pd.DataFrame:
    rows = []
    for e in events:
        if e.get("type") != "lead_status_changed":
            continue
 
        before_list = e.get("value_before") or []
        after_list = e.get("value_after") or []
 
        before = before_list[0].get("lead_status", {}) if before_list else {}
        after = after_list[0].get("lead_status", {}) if after_list else {}
 
        rows.append(
            {
                "event_id": str(e.get("id")),
                "deal_id": e.get("entity_id"),
                "created_at": pd.to_datetime(e["created_at"], unit="s", utc=True) if e.get("created_at") else None,
                "created_by": e.get("created_by"),
                "pipeline_before_id": before.get("pipeline_id"),
                "pipeline_after_id": after.get("pipeline_id"),
                "stage_before_id": before.get("id"),
                "stage_after_id": after.get("id"),
            }
        )
 
    df = pd.DataFrame(rows)
    if df.empty:
        logger.warning("   ⚠️ No stage change events")
        return df
 
    df["pipeline_before_name"] = df["pipeline_before_id"].map(mappings["pipeline_id"])
    df["pipeline_after_name"] = df["pipeline_after_id"].map(mappings["pipeline_id"])
    df["stage_before_name"] = df["stage_before_id"].map(mappings["status_id"])
    df["stage_after_name"] = df["stage_after_id"].map(mappings["status_id"])
    logger.info(f"   ✅ Stage history: {len(df)} events")
    return df
 
 
def find_stage_skips(df_stage_history: pd.DataFrame, df_statuses: pd.DataFrame) -> pd.DataFrame:
    df = df_stage_history.copy()
    stage_sort_map = dict(zip(df_statuses["status_id"], df_statuses["sort"]))
    df["before_sort"] = df["stage_before_id"].map(stage_sort_map)
    df["after_sort"] = df["stage_after_id"].map(stage_sort_map)
 
    FINAL_SORTS = {10000, 11000}
    df["diff"] = df["after_sort"] - df["before_sort"]
    skips = df[(df["diff"] > 10) & (~df["after_sort"].isin(FINAL_SORTS))]
 
    logger.info("===== CHECKING STAGE SKIPS =====")
    logger.info(f"Total events: {len(df)}")
    logger.info(f"Stage skips: {len(skips)}")
    return skips
 
 
def fill_missing_stages(df_stage_history: pd.DataFrame, df_statuses: pd.DataFrame) -> pd.DataFrame:
    df = df_stage_history.copy()
    df["created_at"] = pd.to_datetime(df["created_at"], utc=True)
 
    stage_sort_map = dict(zip(df_statuses["status_id"], df_statuses["sort"]))
    sort_stage_map = dict(zip(df_statuses["sort"], df_statuses["status_id"]))
    stage_name_map = dict(zip(df_statuses["status_id"], df_statuses["status_name"]))
 
    skips = find_stage_skips(df, df_statuses)
    new_rows = []
 
    for _, row in skips.iterrows():
        before_sort = stage_sort_map.get(row["stage_before_id"])
        after_sort = stage_sort_map.get(row["stage_after_id"])
        missing_sorts = list(range(int(before_sort + 10), int(after_sort), 10))
 
        for i, s in enumerate(missing_sorts, start=1):
            stage_id = sort_stage_map.get(s)
            if stage_id is None:
                continue
 
            new_rows.append(
                {
                    "event_id": f"synthetic_{row['event_id']}_{i}",
                    "deal_id": row["deal_id"],
                    "created_at": row["created_at"] - pd.Timedelta(seconds=i),
                    "created_by": None,
                    "pipeline_before_id": row["pipeline_before_id"],
                    "pipeline_after_id": row["pipeline_before_id"],
                    "stage_before_id": row["stage_before_id"],
                    "stage_after_id": stage_id,
                    "pipeline_before_name": row["pipeline_before_name"],
                    "pipeline_after_name": row["pipeline_before_name"],
                    "stage_before_name": row["stage_before_name"],
                    "stage_after_name": stage_name_map.get(stage_id),
                    "synthetic": True,
                }
            )
 
    df["synthetic"] = False
    df_filled = pd.concat([df, pd.DataFrame(new_rows)], ignore_index=True)
    df_filled = df_filled.sort_values(["deal_id", "created_at"])
    logger.info(f"Synthetic stages added: {len(new_rows)}")
    return df_filled
 
 
def get_last_loaded_timestamp(
    client: bigquery.Client, project_id: str, dataset_id: str, table_name: str
) -> Optional[pd.Timestamp]:
    table_id = f"{project_id}.{dataset_id}.{table_name}"
    query = f"SELECT MAX(created_at) as max_date FROM `{table_id}`"
    try:
        df = client.query(query).to_dataframe()
        if not df.empty and pd.notnull(df.iloc[0]["max_date"]):
            return pd.to_datetime(df.iloc[0]["max_date"])
    except Exception as e:
        logger.warning(f"Failed to get last_timestamp: {e}")
    return None
 
 
def load_to_bigquery_merge(
    df: pd.DataFrame, client: bigquery.Client, project_id: str, dataset_id: str, table_name: str
):
    table_id = f"{project_id}.{dataset_id}.{table_name}"
    temp_table_id = f"{project_id}.{dataset_id}.{table_name}_temp_{int(time.time())}"
 
    logger.info(f"   Уникальных events: {df['event_id'].nunique()}")
    logger.info(f"   Loading {len(df)} rows to temporary table {temp_table_id}...")
 
    df["created_at"] = pd.to_datetime(df["created_at"], utc=True)
    df["deal_id"] = pd.to_numeric(df["deal_id"], errors="coerce").astype("Int64")
    for c in ["created_by", "pipeline_before_id", "pipeline_after_id", "stage_before_id", "stage_after_id"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")
 
    if "synthetic" in df.columns:
        df["synthetic"] = df["synthetic"].astype(bool)
    else:
        df["synthetic"] = False
 
    job_config = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE")
    job = client.load_table_from_dataframe(df, temp_table_id, job_config=job_config)
    job.result()
 
    logger.info(f"   Executing MERGE to main table {table_id}...")
    merge_query = f"""
    MERGE `{table_id}` T
    USING `{temp_table_id}` S
    ON T.event_id = S.event_id
    WHEN MATCHED THEN UPDATE SET
        deal_id = S.deal_id,
        created_at = S.created_at,
        created_by = S.created_by,
        pipeline_before_id = S.pipeline_before_id,
        pipeline_after_id = S.pipeline_after_id,
        stage_before_id = S.stage_before_id,
        stage_after_id = S.stage_after_id,
        pipeline_before_name = S.pipeline_before_name,
        pipeline_after_name = S.pipeline_after_name,
        stage_before_name = S.stage_before_name,
        stage_after_name = S.stage_after_name,
        synthetic = S.synthetic
    WHEN NOT MATCHED THEN INSERT (
        event_id, deal_id, created_at, created_by,
        pipeline_before_id, pipeline_after_id, stage_before_id, stage_after_id,
        pipeline_before_name, pipeline_after_name, stage_before_name, stage_after_name,
        synthetic
    ) VALUES (
        S.event_id, S.deal_id, S.created_at, S.created_by,
        S.pipeline_before_id, S.pipeline_after_id, S.stage_before_id, S.stage_after_id,
        S.pipeline_before_name, S.pipeline_after_name, S.stage_before_name, S.stage_after_name,
        S.synthetic
    )
    """
    client.query(merge_query).result()
    client.delete_table(temp_table_id, not_found_ok=True)
    logger.info("   ✅ MERGE successfully completed")
 
 
def run_stage_history_incremental(mappings: Dict, mapping_dfs: Dict[str, pd.DataFrame], client: bigquery.Client) -> int:
    last_timestamp = get_last_loaded_timestamp(client, PROJECT_ID, DATASET_ID, STAGE_HISTORY_TABLE_NAME)
    SAFE_LAG_DAYS = 3
    if last_timestamp is not None:
        since_timestamp = last_timestamp - timedelta(days=SAFE_LAG_DAYS)
        logger.info(f"   Found timestamp: {last_timestamp}. Loading с: {since_timestamp}")
    else:
        since_timestamp = pd.Timestamp.now(tz="UTC") - timedelta(days=30)
        logger.info(f"   Timestamp не найден. Loading за 30 дней, с: {since_timestamp}")
 
    events = load_stage_events(since_timestamp)
    if not events:
        logger.info("   Нет новых events. Пропуск.")
        return 0
 
    df_stage_history = parse_stage_history(events, mappings)
    if df_stage_history.empty:
        logger.info("   После парсинга events не найдено. Пропуск.")
        return 0
 
    df_statuses = mapping_dfs["statuses"]
    df_stage_history = fill_missing_stages(df_stage_history, df_statuses)
 
    initial_len = len(df_stage_history)
    df_stage_history = df_stage_history.drop_duplicates(subset=["event_id"])
    logger.info(f"   After dedup: {len(df_stage_history)} events (duplicates removed: {initial_len - len(df_stage_history)})")
 
    load_to_bigquery_merge(df_stage_history, client, PROJECT_ID, DATASET_ID, STAGE_HISTORY_TABLE_NAME)
    logger.info(f"   ✅ Successfully written to BQ: {len(df_stage_history)} rows")
    return len(df_stage_history)
 
 
def run_full_pipeline():
    start = time.time()
    current_step = "[init]"
 
    try:
        current_step = "[1/6] EXTRACT"
        logger.info(current_step)
        mappings, mapping_dfs = load_mappings()
        raw_deals = get_all_pages("leads?with=contacts")
        logger.info(f"   ✅ Received: {len(raw_deals)} deals")
 
        current_step = "[2/6] DIMENSIONS"
        logger.info(current_step)
        load_dim_to_bq(mapping_dfs["pipelines"], "dim_pipelines")
        load_dim_to_bq(mapping_dfs["statuses"], "dim_statuses")
        load_dim_to_bq(mapping_dfs["users"], "dim_users")
        load_dim_to_bq(mapping_dfs["loss_reasons"], "dim_loss_reasons")
 
        current_step = "[3/6] CLIENTS"
        logger.info(current_step)
        df_clients = extract_clients(raw_deals)
        upsert_clients_to_bq(df_clients)
 
        current_step = "[4/6] DEALS"
        logger.info(current_step)
        df_deals = normalize_deals(raw_deals, mappings)
        df_deals = cast_deals_types(df_deals)
        df_deals = add_lead_source_group(df_deals)
        df_deals = transform_deals(df_deals)
        df_prepared = prepare_deals_for_bq(df_deals)
        upsert_deals_to_bq(df_prepared, prepared=True)
 
        current_step = "[5/6] STAGE HISTORY"
        logger.info(current_step)
        bq_client = bigquery.Client(project=PROJECT_ID)
        stage_rows = run_stage_history_incremental(mappings, mapping_dfs, bq_client)
 
        current_step = "[6/6] DONE"
        elapsed = time.time() - start
        logger.info(current_step)
        logger.info(f"   deals: {len(df_deals)}")
        logger.info(f"   clients: {len(df_clients) if isinstance(df_clients, pd.DataFrame) else 0}")
        logger.info(f"   stage_history: {stage_rows}")
        logger.info(f"   elapsed_sec: {elapsed:.1f}")
 
        return {"deals": len(df_deals), "clients": len(df_clients), "stage_history": stage_rows, "elapsed_sec": elapsed}
 
    except Exception as e:
        logger.error(f"❌ Error at step {current_step}: {e}", exc_info=True)
        raise
 
 
if __name__ == "__main__":
    run_full_pipeline()
