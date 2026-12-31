import os
import sqlite3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

DB_PATH = "bluestock_mf.db"
REPORTS_DIR = "reports"
os.makedirs(REPORTS_DIR, exist_ok=True)
sns.set_theme(style="whitegrid")


def load_table(conn, name: str):
    try:
        return pd.read_sql(f'SELECT * FROM "{name}"', conn)
    except Exception:
        return None


def compute_var_cvar(nav: pd.DataFrame) -> pd.DataFrame:
    date_col = "date_key" if "date_key" in nav.columns else "date"
    nav[date_col] = pd.to_datetime(nav[date_col], errors="coerce")
    nav = nav.sort_values(["amfi_code", date_col])
    nav["daily_ret"] = nav.groupby("amfi_code")["nav"].pct_change()

    rows = []
    for code, grp in nav.groupby("amfi_code"):
        rets = grp["daily_ret"].dropna()
        if len(rets) < 30:
            continue
        var_95 = np.percentile(rets, 5)
        cvar_95 = rets[rets <= var_95].mean()
        rows.append({
            "amfi_code": code,
            "var_95_daily_pct": round(var_95 * 100, 3),
            "cvar_95_daily_pct": round(cvar_95 * 100, 3),
            "worst_day_pct": round(rets.min() * 100, 3),
            "best_day_pct": round(rets.max() * 100, 3),
        })
    return pd.DataFrame(rows)


def compute_sector_hhi(holdings: pd.DataFrame) -> pd.DataFrame | None:
    if holdings is None or holdings.empty:
        return None
    cols = {c.lower(): c for c in holdings.columns}
    code_col = cols.get("amfi_code") or cols.get("scheme_code")
    sec_col = cols.get("sector") or cols.get("industry")
    wt_col = next((cols[k] for k in cols if "weight" in k or "alloc" in k or "pct" in k or "holding" in k), None)
    if not (code_col and sec_col and wt_col):
        return None

    df = holdings.copy()
    df[wt_col] = pd.to_numeric(df[wt_col], errors="coerce").fillna(0)
    sec_wts = df.groupby([code_col, sec_col])[wt_col].sum().reset_index()
    # HHI on 0-10000 scale (sum of squared percentage weights)
    sec_wts["wt_sq"] = sec_wts[wt_col] ** 2
    hhi = sec_wts.groupby(code_col)["wt_sq"].sum().reset_index()
    hhi.columns = ["amfi_code", "sector_hhi"]
    hhi["sector_hhi"] = hhi["sector_hhi"].round(1)
    hhi["concentration_flag"] = hhi["sector_hhi"].apply(
        lambda x: "High" if x > 2500 else ("Moderate" if x >= 1500 else "Diversified")
    )
    return hhi


def main():
    conn = sqlite3.connect(DB_PATH)
    nav = load_table(conn, "fact_nav")
    perf = load_table(conn, "fact_performance")
    holdings = load_table(conn, "portfolio_holdings")
    conn.close()

    var_df = compute_var_cvar(nav)
    out_df = perf.merge(var_df, on="amfi_code", how="left") if perf is not None else var_df

    hhi_df = compute_sector_hhi(holdings)
    if hhi_df is not None:
        out_df = out_df.merge(hhi_df, on="amfi_code", how="left")

    out_csv = os.path.join(REPORTS_DIR, "day5_advanced_risk_metrics.csv")
    out_df.to_csv(out_csv, index=False)
    print(f"[OK] Saved {out_csv} | Shape: {out_df.shape}")

    # Chart: 95% Daily VaR vs CVaR (Top 10 Most Volatile Schemes)
    if "var_95_daily_pct" in out_df.columns and "scheme_name" in out_df.columns:
        plot_df = out_df.dropna(subset=["var_95_daily_pct"]).sort_values("var_95_daily_pct").head(10)
        plt.figure(figsize=(10, 6))
        y = np.arange(len(plot_df))
        h = 0.38
        plt.barh(y - h/2, plot_df["var_95_daily_pct"], height=h, label="95% Daily VaR (%)", color="#ff7f0e")
        plt.barh(y + h/2, plot_df["cvar_95_daily_pct"], height=h, label="95% Daily CVaR (%)", color="#d62728")
        plt.yticks(y, plot_df["scheme_name"], fontsize=9)
        plt.gca().invert_yaxis()
        plt.xlabel("Tail Loss (%)")
        plt.title("Top 10 Schemes by Downside Tail Risk (95% Historical VaR vs CVaR)")
        plt.legend()
        plt.tight_layout()
        plt.savefig(os.path.join(REPORTS_DIR, "day5_var_cvar_tail_risk.png"), dpi=150)
        plt.close()
        print("[OK] Saved reports/day5_var_cvar_tail_risk.png")

    print("[DONE] Day 5 Advanced Risk Analytics complete.")


if __name__ == "__main__":
    main()
