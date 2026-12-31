import os
import glob
import pandas as pd

RAW_DATA_DIR = os.path.join("data", "raw")
os.makedirs(os.path.join("data", "processed"), exist_ok=True)

def load_and_inspect_csvs(data_dir: str) -> dict:
    csv_files = sorted(glob.glob(os.path.join(data_dir, "*.csv")))
    datasets = {}
    for filepath in csv_files:
        name = os.path.basename(filepath)
        df = pd.read_csv(filepath)
        datasets[name] = df
        print(f"\n--- {name} | Shape: {df.shape} ---")
        print(df.dtypes)
        print(df.head(3))
        nulls = df.isnull().sum()
        print("Nulls:", nulls[nulls > 0].to_dict() if (nulls > 0).any() else "None")
        print("Duplicates:", df.duplicated().sum())
    return datasets

def find_col(df, candidates):
    m = {c.lower().strip(): c for c in df.columns}
    for cand in candidates:
        if cand.lower() in m:
            return m[cand.lower()]
    return None

if __name__ == "__main__":
    datasets = load_and_inspect_csvs(RAW_DATA_DIR)
    master_key = next((k for k in datasets if "fund_master" in k.lower()), None)
    nav_key = next((k for k in datasets if "nav_history" in k.lower()), None)

    if master_key:
        df_m = datasets[master_key]
        print("\n=== FUND MASTER EXPLORATION ===")
        for label, cands in [("Fund Houses", ["fund_house", "amc"]), ("Categories", ["category"]), ("Sub-Categories", ["sub_category"]), ("Risk Grades", ["risk_grade", "risk_category"])]:
            col = find_col(df_m, cands)
            if col:
                print(f"{label} ({df_m[col].nunique()}):", sorted(df_m[col].dropna().astype(str).unique().tolist()))

    if master_key and nav_key:
        mc = find_col(datasets[master_key], ["amfi_code", "scheme_code"])
        nc = find_col(datasets[nav_key], ["amfi_code", "scheme_code"])
        if mc and nc:
            m_codes = set(datasets[master_key][mc].dropna().astype(str).str.strip())
            n_codes = set(datasets[nav_key][nc].dropna().astype(str).str.strip())
            print("\n=== AMFI VALIDATION ===")
            print(f"fund_master: {len(m_codes)} | nav_history: {len(n_codes)} | Missing: {len(m_codes - n_codes)}")
