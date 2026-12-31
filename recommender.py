import sqlite3
import pandas as pd

DB_PATH = "bluestock_mf.db"


def recommend_funds(risk_appetite: str = "Moderate", top_n: int = 3) -> pd.DataFrame:
    '''Input: Low / Moderate / High. Output: top 3 funds by Sharpe ratio within matching risk_grade.'''
    conn = sqlite3.connect(DB_PATH)
    perf = pd.read_sql("SELECT * FROM fact_performance", conn)
    conn.close()

    risk_map = {
        "low": ["low", "low to moderate", "moderately low"],
        "moderate": ["moderate", "moderately high"],
        "high": ["high", "very high"],
    }
    key = risk_appetite.strip().lower()
    allowed = risk_map.get(key, [key])

    if "risk_grade" in perf.columns:
        matched = perf[perf["risk_grade"].astype(str).str.strip().str.lower().isin(allowed)].copy()
        if matched.empty:
            matched = perf.copy()
    else:
        matched = perf.copy()

    cols = [c for c in [
        "amfi_code", "scheme_name", "fund_house", "category",
        "risk_grade", "sharpe_ratio", "return_3yr_pct", "expense_ratio_pct"
    ] if c in matched.columns]

    return matched.sort_values("sharpe_ratio", ascending=False)[cols].head(top_n).reset_index(drop=True)


if __name__ == "__main__":
    print("=" * 80)
    print("MUTUAL FUND RECOMMENDER (TOP 3 BY SHARPE RATIO)")
    print("=" * 80)
    for appetite in ["Low", "Moderate", "High"]:
        print(f"\n--- Risk Appetite: {appetite} ---")
        recs = recommend_funds(appetite, top_n=3)
        print(recs.to_string(index=False))
