import os
import glob
import sqlite3
import pandas as pd
from sqlalchemy import create_engine

RAW_DIR = os.path.join("data", "raw")
PROC_DIR = os.path.join("data", "processed")
DB_PATH = "bluestock_mf.db"
os.makedirs(PROC_DIR, exist_ok=True)


def find_raw_file(keyword: str) -> str | None:
    matches = sorted(glob.glob(os.path.join(RAW_DIR, f"*{keyword}*.csv")))
    return matches[0] if matches else None


def find_col(df: pd.DataFrame, candidates: list[str]) -> str | None:
    cmap = {c.lower().strip(): c for c in df.columns}
    for cand in candidates:
        if cand.lower() in cmap:
            return cmap[cand.lower()]
    return None


def standardize_txn_type(val) -> str:
    s = str(val).strip().lower()
    if "sip" in s:
        return "SIP"
    if "lump" in s:
        return "Lumpsum"
    if "redeem" in s or "redemption" in s:
        return "Redemption"
    return str(val).strip().title()


def clean_all():
    cleaned = {}
    all_raw = sorted(glob.glob(os.path.join(RAW_DIR, "*.csv")))

    # Skip live_nav_* files when counting the 10 core provided datasets
    core_files = [f for f in all_raw if "live_nav" not in os.path.basename(f).lower() and not os.path.basename(f).lower().startswith("nav_1")]
    print(f"Found {len(core_files)} core CSV datasets in {RAW_DIR}")

    for fp in core_files:
        base = os.path.basename(fp)
        # Strip timestamp prefix if present (e.g., 1788499983024-b042c300-01_fund_master.csv -> 01_fund_master.csv)
        parts = base.split("-", 2)
        clean_name = parts[-1] if len(parts) == 3 and parts[0].isdigit() else base
        df = pd.read_csv(fp)

        # 1. Clean nav_history.csv
        if "nav_history" in clean_name.lower():
            dcol = find_col(df, ["date", "nav_date"])
            ccol = find_col(df, ["amfi_code", "scheme_code"])
            ncol = find_col(df, ["nav"])
            if dcol:
                df[dcol] = pd.to_datetime(df[dcol], errors="coerce")
            if ncol:
                df[ncol] = pd.to_numeric(df[ncol], errors="coerce")
            if ccol and dcol:
                df = df.sort_values([ccol, dcol])
                if ncol:
                    df[ncol] = df.groupby(ccol)[ncol].ffill()
                df = df.drop_duplicates(subset=[ccol, dcol])
            if ncol:
                df = df[df[ncol].notna() & (df[ncol] > 0)]
            print(f"[CLEANED] {clean_name}: shape={df.shape}, nav>0 validated, ffilled & deduplicated")

        # 2. Clean investor_transactions.csv
        elif "investor_transactions" in clean_name.lower():
            dcol = find_col(df, ["date", "transaction_date", "txn_date"])
            tcol = find_col(df, ["transaction_type", "txn_type", "type"])
            acol = find_col(df, ["amount", "txn_amount", "amount_inr"])
            kcol = find_col(df, ["kyc_status", "kyc"])
            if dcol:
                df[dcol] = pd.to_datetime(df[dcol], errors="coerce")
            if tcol:
                df[tcol] = df[tcol].apply(standardize_txn_type)
            if acol:
                df[acol] = pd.to_numeric(df[acol], errors="coerce")
                df = df[df[acol].notna() & (df[acol] > 0)]
            if kcol:
                df[kcol] = df[kcol].astype(str).str.strip().str.title()
                print(f"  KYC status values: {df[kcol].value_counts().to_dict()}")
            df = df.drop_duplicates()
            print(f"[CLEANED] {clean_name}: shape={df.shape}, types standardized, amount>0 validated")

        # 3. Clean scheme_performance.csv
        elif "scheme_performance" in clean_name.lower():
            for c in df.columns:
                if any(k in c.lower() for k in ["return", "alpha", "beta", "sharpe", "sortino", "std_dev", "drawdown", "expense", "aum"]):
                    df[c] = pd.to_numeric(df[c], errors="coerce")
            ecol = find_col(df, ["expense_ratio_pct", "expense_ratio"])
            if ecol:
                df["expense_ratio_flag"] = df[ecol].apply(
                    lambda x: "OK" if pd.notna(x) and 0.1 <= x <= 2.5 else "OUT_OF_RANGE"
                )
                out_cnt = (df["expense_ratio_flag"] == "OUT_OF_RANGE").sum()
                print(f"  expense_ratio outside [0.1%, 2.5%]: {out_cnt}")
            df = df.drop_duplicates()
            print(f"[CLEANED] {clean_name}: shape={df.shape}, numeric returns & expense ratio flagged")

        else:
            df = df.drop_duplicates()
            print(f"[CLEANED] {clean_name}: shape={df.shape}")

        out_path = os.path.join(PROC_DIR, clean_name)
        df.to_csv(out_path, index=False)
        cleaned[clean_name] = df

    return cleaned


def load_to_sqlite(cleaned: dict):
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    engine = create_engine(f"sqlite:///{DB_PATH}")
    print("\n" + "=" * 70)
    print(f"LOADING CLEANED DATASETS INTO {DB_PATH}")
    print("=" * 70)

    # Create star schema tables from sql/schema.sql
    with open(os.path.join("sql", "schema.sql"), "r", encoding="utf-8") as f:
        schema_sql = f.read()
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(schema_sql)

    # Build dim_date from nav_history dates
    all_dates = set()
    for name, df in cleaned.items():
        dcol = find_col(df, ["date", "transaction_date", "nav_date"])
        if dcol:
            parsed = pd.to_datetime(df[dcol], errors="coerce").dropna()
            all_dates.update(parsed.dt.strftime("%Y-%m-%d").unique().tolist())

    if all_dates:
        dt_series = pd.to_datetime(sorted(all_dates))
        dim_date = pd.DataFrame({
            "date_key": dt_series.strftime("%Y-%m-%d"),
            "year": dt_series.year,
            "quarter": dt_series.quarter,
            "month": dt_series.month,
            "month_name": dt_series.strftime("%B"),
            "day": dt_series.day,
            "day_of_week": dt_series.strftime("%A"),
            "is_weekend": (dt_series.dayofweek >= 5).astype(int),
        })
        dim_date.to_sql("dim_date", engine, if_exists="replace", index=False)
        print(f"  dim_date loaded: {len(dim_date)} rows")

    # Save every cleaned CSV as a table + mapped star schema tables
    table_map = {
        "fund_master": "dim_fund",
        "nav_history": "fact_nav",
        "investor_transactions": "fact_transactions",
        "scheme_performance": "fact_performance",
        "aum_by_fund_house": "fact_aum",
    }

    for fname, df in cleaned.items():
        base_tbl = os.path.splitext(fname)[0]
        # Remove leading numeric prefix e.g. 04_monthly_sip_inflows -> monthly_sip_inflows
        short_tbl = base_tbl.split("_", 1)[1] if len(base_tbl.split("_", 1)[0]) == 2 and base_tbl[:2].isdigit() else base_tbl
        df_out = df.copy()
        dcol = find_col(df_out, ["date", "transaction_date", "nav_date"])
        if dcol:
            df_out["date_key"] = pd.to_datetime(df_out[dcol], errors="coerce").dt.strftime("%Y-%m-%d")

        # Load under both star-schema name (if applicable) and descriptive table name
        target = next((v for k, v in table_map.items() if k in fname.lower()), short_tbl)
        df_out.to_sql(target, engine, if_exists="replace", index=False)

        # Verify row count
        with sqlite3.connect(DB_PATH) as conn:
            cnt = conn.execute(f'SELECT COUNT(*) FROM "{target}"').fetchone()[0]
        status = "MATCH" if cnt == len(df) else "MISMATCH"
        print(f"  [{status}] Table '{target}': DB={cnt} rows | CSV={len(df)} rows")

    print("\n[DONE] SQLite database created and verified:", DB_PATH)


if __name__ == "__main__":
    cleaned_data = clean_all()
    load_to_sqlite(cleaned_data)
