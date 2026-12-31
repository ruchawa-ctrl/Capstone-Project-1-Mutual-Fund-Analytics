import os
import requests
import pandas as pd

RAW_DATA_DIR = os.path.join("data", "raw")
os.makedirs(RAW_DATA_DIR, exist_ok=True)

SCHEMES = {
    125497: "HDFC_Top_100_Direct",
    119551: "SBI_Bluechip",
    120503: "ICICI_Bluechip",
    118632: "Nippon_Large_Cap",
    119092: "Axis_Bluechip",
    120841: "Kotak_Bluechip",
}

def fetch_scheme_nav(scheme_code: int, short_name: str):
    url = f"https://api.mfapi.in/mf/{scheme_code}"
    print(f"Fetching {short_name} ({scheme_code})...")
    try:
        r = requests.get(url, timeout=15)
        r.raise_for_status()
        payload = r.json()
        meta = payload.get("meta", {})
        data = payload.get("data", [])
        if not data:
            return None
        df = pd.DataFrame(data)
        df["scheme_code"] = scheme_code
        df["scheme_name"] = meta.get("scheme_name", short_name)
        df["fund_house"] = meta.get("fund_house", "")
        df["scheme_category"] = meta.get("scheme_category", "")
        df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
        df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
        df = df.sort_values("date").reset_index(drop=True)
        out = os.path.join(RAW_DATA_DIR, f"nav_{scheme_code}_{short_name.lower()}.csv")
        df.to_csv(out, index=False)
        print(f"  [OK] Saved {len(df)} rows -> {out}")
        return df
    except Exception as e:
        print(f"  [ERROR] {scheme_code}: {e}")
        return None

if __name__ == "__main__":
    frames = [f for code, name in SCHEMES.items() if (f := fetch_scheme_nav(code, name)) is not None]
    if frames:
        combined = pd.concat(frames, ignore_index=True)
        out_all = os.path.join(RAW_DATA_DIR, "live_nav_combined.csv")
        combined.to_csv(out_all, index=False)
        print(f"[DONE] Combined -> {out_all} | Shape: {combined.shape}")
