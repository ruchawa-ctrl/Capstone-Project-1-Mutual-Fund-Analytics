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
sns.set_theme(style="whitegrid")

RF_ANNUAL = 0.065            # 6.5% RBI repo rate proxy
RF_DAILY = RF_ANNUAL / 252.0 # Daily risk-free rate


def load_data():
    conn = sqlite3.connect(DB_PATH)
    nav = pd.read_sql("SELECT * FROM fact_nav", conn)
    fund = pd.read_sql("SELECT * FROM dim_fund", conn)
    perf = pd.read_sql("SELECT * FROM fact_performance", conn)
    bench = pd.read_sql("SELECT * FROM benchmark_indices", conn)
    conn.close()
    return nav, fund, perf, bench


def find_col(df, candidates):
    cmap = {c.lower().strip(): c for c in df.columns}
    for cand in candidates:
        if cand.lower() in cmap:
            return cmap[cand.lower()]
    return None


def main():
    nav, fund, perf, bench = load_data()

    # Standardize NAV dates & compute daily returns for all 40 schemes
    ndate = find_col(nav, ["date_key", "date", "nav_date"])
    nav["date"] = pd.to_datetime(nav[ndate], errors="coerce")
    nav["nav"] = pd.to_numeric(nav["nav"], errors="coerce")
    nav = nav.sort_values(["amfi_code", "date"]).reset_index(drop=True)
    nav["daily_return"] = nav.groupby("amfi_code")["nav"].pct_change()

    # 1. Validate daily return distribution
    valid_rets = nav["daily_return"].dropna()
    print("=== 1. DAILY RETURN DISTRIBUTION CHECK ===")
    print(f"Total return obs: {len(valid_rets)} | Schemes: {nav['amfi_code'].nunique()}")
    print(f"Mean: {valid_rets.mean():.6f} | Std: {valid_rets.std():.6f} | Min: {valid_rets.min():.4f} | Max: {valid_rets.max():.4f}")

    # Standardize benchmark returns (Nifty 100 & Nifty 50)
    bdate = find_col(bench, ["date_key", "date"])
    bench["date"] = pd.to_datetime(bench[bdate], errors="coerce")
    bench = bench.sort_values("date").reset_index(drop=True)

    nifty100_col = next((c for c in bench.columns if "100" in c.lower()), None)
    nifty50_col = next((c for c in bench.columns if "50" in c.lower() and "100" not in c.lower() and "500" not in c.lower()), None)

    if nifty100_col:
        bench["nifty100_ret"] = pd.to_numeric(bench[nifty100_col], errors="coerce").pct_change()
    if nifty50_col:
        bench["nifty50_ret"] = pd.to_numeric(bench[nifty50_col], errors="coerce").pct_change()

    # Merge fund info
    meta_cols = [c for c in ["amfi_code", "scheme_name", "fund_house", "category", "sub_category"] if c in fund.columns]
    fund_meta = fund[meta_cols].drop_duplicates(subset=["amfi_code"])

    # Compute 2. CAGR (1/3/5yr), 3. Sharpe, 4. Sortino, 5. Alpha/Beta, 6. Max DD + dates
    metric_rows = []
    ab_rows = []

    for code, grp in nav.groupby("amfi_code"):
        g = grp.dropna(subset=["date", "nav"]).sort_values("date").copy()
        if len(g) < 30:
            continue

        end_date = g["date"].iloc[-1]
        end_nav = g["nav"].iloc[-1]

        def calc_cagr(years):
            target = end_date - pd.Timedelta(days=int(round(years * 365.25)))
            sub = g[g["date"] <= target]
            if sub.empty:
                return np.nan
            start_nav = sub["nav"].iloc[-1]
            actual_yrs = (end_date - sub["date"].iloc[-1]).days / 365.25
            if actual_yrs <= 0 or start_nav <= 0:
                return np.nan
            return ((end_nav / start_nav) ** (1.0 / actual_yrs) - 1.0) * 100.0

        cagr_1y = calc_cagr(1)
        cagr_3y = calc_cagr(3)
        cagr_5y = calc_cagr(5)

        rets = g["daily_return"].dropna()
        std_d = rets.std()
        sharpe = ((rets.mean() - RF_DAILY) / std_d) * np.sqrt(252) if std_d > 0 else np.nan

        neg_rets = rets[rets < 0]
        down_std = neg_rets.std()
        sortino = ((rets.mean() - RF_DAILY) / down_std) * np.sqrt(252) if len(neg_rets) > 1 and down_std > 0 else np.nan

        # Max Drawdown + worst date range
        g["running_max"] = g["nav"].cummax()
        g["drawdown"] = g["nav"] / g["running_max"] - 1.0
        trough_idx = g["drawdown"].idxmin()
        max_dd_pct = g.loc[trough_idx, "drawdown"] * 100.0
        trough_date = g.loc[trough_idx, "date"].strftime("%Y-%m-%d")
        peak_sub = g.loc[:trough_idx]
        peak_date = peak_sub.loc[peak_sub["nav"].idxmax(), "date"].strftime("%Y-%m-%d")

        # OLS Regression vs Nifty 100 (Alpha, Beta, Tracking Error)
        alpha_ann, beta, r_val, p_val, te_nifty100, te_nifty50 = (np.nan,) * 6
        if nifty100_col:
            m = g[["date", "daily_return"]].merge(
                bench[["date", "nifty100_ret"] + (["nifty50_ret"] if nifty50_col else [])],
                on="date",
                how="inner",
            ).dropna(subset=["daily_return", "nifty100_ret"])
            if len(m) >= 30:
                res = stats.linregress(m["nifty100_ret"], m["daily_return"])
                beta = res.slope
                alpha_ann = res.intercept * 252.0 * 100.0  # annualized %
                r_val = res.rvalue
                p_val = res.pvalue
                te_nifty100 = (m["daily_return"] - m["nifty100_ret"]).std() * np.sqrt(252) * 100.0
                if nifty50_col and m["nifty50_ret"].notna().sum() >= 30:
                    te_nifty50 = (m["daily_return"] - m["nifty50_ret"]).std() * np.sqrt(252) * 100.0

        metric_rows.append({
            "amfi_code": code,
            "cagr_1yr_pct": round(cagr_1y, 2) if pd.notna(cagr_1y) else np.nan,
            "cagr_3yr_pct": round(cagr_3y, 2) if pd.notna(cagr_3y) else np.nan,
            "cagr_5yr_pct": round(cagr_5y, 2) if pd.notna(cagr_5y) else np.nan,
            "sharpe_ratio": round(sharpe, 3) if pd.notna(sharpe) else np.nan,
            "sortino_ratio": round(sortino, 3) if pd.notna(sortino) else np.nan,
            "alpha_ann_pct": round(alpha_ann, 2) if pd.notna(alpha_ann) else np.nan,
            "beta": round(beta, 3) if pd.notna(beta) else np.nan,
            "max_drawdown_pct": round(max_dd_pct, 2),
            "dd_peak_date": peak_date,
            "dd_trough_date": trough_date,
            "tracking_error_nifty100_pct": round(te_nifty100, 2) if pd.notna(te_nifty100) else np.nan,
            "tracking_error_nifty50_pct": round(te_nifty50, 2) if pd.notna(te_nifty50) else np.nan,
        })

        ab_rows.append({
            "amfi_code": code,
            "alpha_ann_pct": round(alpha_ann, 2) if pd.notna(alpha_ann) else np.nan,
            "beta": round(beta, 3) if pd.notna(beta) else np.nan,
            "r_squared": round(r_val ** 2, 3) if pd.notna(r_val) else np.nan,
            "p_value": round(p_val, 5) if pd.notna(p_val) else np.nan,
            "tracking_error_nifty100_pct": round(te_nifty100, 2) if pd.notna(te_nifty100) else np.nan,
            "tracking_error_nifty50_pct": round(te_nifty50, 2) if pd.notna(te_nifty50) else np.nan,
        })

    metrics_df = pd.DataFrame(metric_rows).merge(fund_meta, on="amfi_code", how="left")
    ab_df = pd.DataFrame(ab_rows).merge(fund_meta, on="amfi_code", how="left")

    # Bring in expense_ratio_pct from fact_performance for Scorecard
    if "expense_ratio_pct" in perf.columns:
        metrics_df = metrics_df.merge(perf[["amfi_code", "expense_ratio_pct"]], on="amfi_code", how="left")
    else:
        metrics_df["expense_ratio_pct"] = np.nan

    # 7. Fund Scorecard (0–100):
    # 30% * 3yr return rank + 25% * Sharpe rank + 20% * Alpha rank
    # + 15% * expense ratio rank (inverse) + 10% * max DD rank (inverse/less negative is better)
    def pct_rank(series, ascending=True):
        return series.rank(pct=True, ascending=ascending).fillna(0.5) * 100.0

    metrics_df["score_3yr_ret"] = pct_rank(metrics_df["cagr_3yr_pct"], ascending=True)
    metrics_df["score_sharpe"] = pct_rank(metrics_df["sharpe_ratio"], ascending=True)
    metrics_df["score_alpha"] = pct_rank(metrics_df["alpha_ann_pct"], ascending=True)
    metrics_df["score_expense"] = pct_rank(metrics_df["expense_ratio_pct"], ascending=False)
    metrics_df["score_max_dd"] = pct_rank(metrics_df["max_drawdown_pct"].abs(), ascending=False)

    metrics_df["composite_score"] = (
        0.30 * metrics_df["score_3yr_ret"]
        + 0.25 * metrics_df["score_sharpe"]
        + 0.20 * metrics_df["score_alpha"]
        + 0.15 * metrics_df["score_expense"]
        + 0.10 * metrics_df["score_max_dd"]
    ).round(2)

    scorecard = metrics_df.sort_values("composite_score", ascending=False).reset_index(drop=True)
    scorecard["overall_rank"] = scorecard.index + 1

    # Save required CSV deliverables
    scorecard_path = os.path.join(REPORTS_DIR, "fund_scorecard.csv")
    ab_path = os.path.join(REPORTS_DIR, "alpha_beta.csv")
    scorecard.to_csv(scorecard_path, index=False)
    ab_df.to_csv(ab_path, index=False)
    scorecard.to_csv("fund_scorecard.csv", index=False)
    ab_df.to_csv("alpha_beta.csv", index=False)

    print(f"\n[OK] Saved -> {scorecard_path} (and root fund_scorecard.csv)")
    print(f"[OK] Saved -> {ab_path} (and root alpha_beta.csv)")
    print("\n=== TOP 5 FUNDS BY COMPOSITE SCORECARD (0-100) ===")
    show_cols = [c for c in ["overall_rank", "scheme_name", "cagr_3yr_pct", "sharpe_ratio", "alpha_ann_pct", "max_drawdown_pct", "composite_score"] if c in scorecard.columns]
    print(scorecard[show_cols].head(5).to_string(index=False))

    # 8. Benchmark Comparison Chart (Top 5 Funds vs Nifty 50 & Nifty 100 over 3 years)
    top5_codes = scorecard["amfi_code"].head(5).tolist()
    end_dt = nav["date"].max()
    start_3y = end_dt - pd.Timedelta(days=int(round(3 * 365.25)))

    plt.figure(figsize=(12, 6.5))
    for code in top5_codes:
        sub = nav[(nav["amfi_code"] == code) & (nav["date"] >= start_3y)].sort_values("date")
        if not sub.empty:
            indexed = (sub["nav"] / sub["nav"].iloc[0]) * 100.0
            label = fund_meta.loc[fund_meta["amfi_code"] == code, "scheme_name"].values[0] if code in fund_meta["amfi_code"].values else str(code)
            plt.plot(sub["date"], indexed, linewidth=1.8, label=label)

    if nifty50_col:
        b50 = bench[bench["date"] >= start_3y].dropna(subset=[nifty50_col]).sort_values("date")
        if not b50.empty:
            vals = pd.to_numeric(b50[nifty50_col], errors="coerce")
            plt.plot(b50["date"], (vals / vals.iloc[0]) * 100.0, linestyle="--", linewidth=2.2, color="black", label="Nifty 50")

    if nifty100_col:
        b100 = bench[bench["date"] >= start_3y].dropna(subset=[nifty100_col]).sort_values("date")
        if not b100.empty:
            vals = pd.to_numeric(b100[nifty100_col], errors="coerce")
            plt.plot(b100["date"], (vals / vals.iloc[0]) * 100.0, linestyle=":", linewidth=2.2, color="gray", label="Nifty 100")

    plt.title("3-Year Normalized Performance: Top 5 Funds vs Nifty 50 & Nifty 100 (Base = 100)")
    plt.xlabel("Date")
    plt.ylabel("Normalized Value (Base = 100)")
    plt.legend(fontsize=8, loc="upper left")
    plt.tight_layout()
    chart_path = os.path.join(REPORTS_DIR, "benchmark_comparison_3yr.png")
    plt.savefig(chart_path, dpi=150)
    plt.close()
    print(f"\n[OK] Saved -> {chart_path}")


if __name__ == "__main__":
    main()
