import os
import sqlite3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats

DB_PATH = "bluestock_mf.db"
REPORTS_DIR = "reports"
os.makedirs(REPORTS_DIR, exist_ok=True)
RISK_FREE_RATE = 0.065  # 6.5% annual (approx India 10Y G-Sec yield)


def load_tables():
    conn = sqlite3.connect(DB_PATH)
    perf = pd.read_sql("SELECT * FROM fact_performance", conn)
    nav = pd.read_sql("SELECT * FROM fact_nav", conn)
    fund = pd.read_sql("SELECT * FROM dim_fund", conn)
    conn.close()
    return perf, nav, fund


def compute_nav_metrics(nav: pd.DataFrame) -> pd.DataFrame:
    date_col = "date_key" if "date_key" in nav.columns else "date"
    nav[date_col] = pd.to_datetime(nav[date_col], errors="coerce")
    nav = nav.sort_values(["amfi_code", date_col])
    nav["daily_ret"] = nav.groupby("amfi_code")["nav"].pct_change()

    rows = []
    for code, grp in nav.groupby("amfi_code"):
        g = grp.dropna(subset=["nav", date_col])
        if len(g) < 30:
            continue
        start_nav, end_nav = g["nav"].iloc[0], g["nav"].iloc[-1]
        n_years = (g[date_col].iloc[-1] - g[date_col].iloc[0]).days / 365.25
        cagr = (end_nav / start_nav) ** (1 / n_years) - 1 if n_years > 0 and start_nav > 0 else np.nan

        rets = g["daily_ret"].dropna()
        ann_vol = rets.std() * np.sqrt(252)
        sharpe = (cagr - RISK_FREE_RATE) / ann_vol if ann_vol > 0 else np.nan

        downside = rets[rets < 0]
        down_vol = downside.std() * np.sqrt(252) if len(downside) > 1 else np.nan
        sortino = (cagr - RISK_FREE_RATE) / down_vol if down_vol and down_vol > 0 else np.nan

        cum_max = g["nav"].cummax()
        drawdown = (g["nav"] - cum_max) / cum_max
        max_dd = drawdown.min()

        rows.append({
            "amfi_code": code,
            "cagr_pct": round(cagr * 100, 2),
            "ann_volatility_pct": round(ann_vol * 100, 2),
            "calc_sharpe": round(sharpe, 2),
            "calc_sortino": round(sortino, 2),
            "calc_max_drawdown_pct": round(max_dd * 100, 2),
        })
    return pd.DataFrame(rows)


def generate_charts(perf: pd.DataFrame):
    sns.set_theme(style="whitegrid")

    # Chart 1: Top 10 Schemes by 3-Year Return vs Benchmark
    top10 = perf.sort_values("return_3yr_pct", ascending=False).head(10)
    plt.figure(figsize=(11, 6))
    x = np.arange(len(top10))
    w = 0.38
    plt.barh(x - w/2, top10["return_3yr_pct"], height=w, label="3Y Scheme Return (%)")
    if "benchmark_3yr_pct" in top10.columns:
        plt.barh(x + w/2, top10["benchmark_3yr_pct"], height=w, label="3Y Benchmark Return (%)")
    plt.yticks(x, top10["scheme_name"], fontsize=9)
    plt.gca().invert_yaxis()
    plt.xlabel("Return (%)")
    plt.title("Top 10 Mutual Funds: 3-Year Return vs Benchmark")
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(REPORTS_DIR, "day3_top10_3yr_vs_benchmark.png"), dpi=150)
    plt.close()

    # Chart 2: Risk vs Return Scatter (Volatility vs 3Y Return)
    plt.figure(figsize=(9, 6))
    sns.scatterplot(
        data=perf,
        x="std_dev_ann_pct",
        y="return_3yr_pct",
        hue="risk_grade" if "risk_grade" in perf.columns else None,
        size="aum_crore" if "aum_crore" in perf.columns else None,
        sizes=(60, 400),
        alpha=0.85,
    )
    plt.xlabel("Annualized Volatility / Std Dev (%)")
    plt.ylabel("3-Year Return (%)")
    plt.title("Risk vs Return Profile Across Mutual Fund Schemes")
    plt.tight_layout()
    plt.savefig(os.path.join(REPORTS_DIR, "day3_risk_vs_return.png"), dpi=150)
    plt.close()


if __name__ == "__main__":
    perf, nav, fund = load_tables()
    nav_metrics = compute_nav_metrics(nav)

    # Merge with fact_performance and save summary CSV
    merged = perf.merge(nav_metrics, on="amfi_code", how="left")
    out_csv = os.path.join(REPORTS_DIR, "day3_performance_summary.csv")
    merged.to_csv(out_csv, index=False)

    print("=" * 70)
    print("DAY 3: FUND PERFORMANCE ANALYTICS SUMMARY")
    print("=" * 70)
    print(merged[["scheme_name", "return_3yr_pct", "sharpe_ratio", "cagr_pct", "calc_max_drawdown_pct"]].head(10).to_string(index=False))

    generate_charts(perf)
    print(f"\n[DONE] Saved summary -> {out_csv}")
    print(f"[DONE] Saved charts  -> {REPORTS_DIR}/day3_top10_3yr_vs_benchmark.png & day3_risk_vs_return.png")
