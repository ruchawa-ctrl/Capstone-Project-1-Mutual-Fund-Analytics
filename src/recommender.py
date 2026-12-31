import sqlite3
import pandas as pd

DB_PATH = "bluestock_mf.db"


def recommend_funds(risk_grade: str = "Moderate", top_n: int = 5) -> pd.DataFrame:
    """Return top N funds matching risk_grade ranked by composite risk-adjusted score."""
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT * FROM fact_performance", conn)
    conn.close()

    if "risk_grade" in df.columns:
        subset = df[df["risk_grade"].str.lower() == risk_grade.strip().lower()].copy()
        if subset.empty:
            subset = df.copy()
    else:
        subset = df.copy()

    # Composite score: 40% Sharpe + 35% 3Y Return + 25% Alpha (min-max normalized)
    def norm(s):
        return (s - s.min()) / (s.max() - s.min()) if s.max() > s.min() else 0.5

    subset["score"] = (
        0.40 * norm(subset["sharpe_ratio"].fillna(0))
        + 0.35 * norm(subset["return_3yr_pct"].fillna(0))
        + 0.25 * norm(subset["alpha"].fillna(0))
    )
    cols = [c for c in ["amfi_code", "scheme_name", "fund_house", "category", "risk_grade", "return_3yr_pct", "sharpe_ratio", "expense_ratio_pct", "score"] if c in subset.columns]
    return subset.sort_values("score", ascending=False)[cols].head(top_n)


if __name__ == "__main__":
    for grade in ["Low", "Moderate", "High", "Very High"]:
        print(f"\n=== Top 3 Recommended Funds ({grade} Risk) ===")
        print(recommend_funds(grade, top_n=3).to_string(index=False))
