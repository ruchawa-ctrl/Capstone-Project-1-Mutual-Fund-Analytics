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


def find_col(df, candidates):
    if df is None:
        return None
    cmap = {c.lower().strip(): c for c in df.columns}
    for cand in candidates:
        if cand.lower() in cmap:
            return cmap[cand.lower()]
    return None


def main():
    conn = sqlite3.connect(DB_PATH)
    nav = load_table(conn, "fact_nav")
    fund = load_table(conn, "dim_fund")
    perf = load_table(conn, "fact_performance")
    txns = load_table(conn, "fact_transactions")
    holdings = load_table(conn, "portfolio_holdings")
    conn.close()

    # Prep NAV daily returns
    ndate = find_col(nav, ["date_key", "date", "nav_date"])
    nav["date"] = pd.to_datetime(nav[ndate], errors="coerce")
    nav["nav"] = pd.to_numeric(nav["nav"], errors="coerce")
    nav = nav.sort_values(["amfi_code", "date"]).reset_index(drop=True)
    nav["daily_return"] = nav.groupby("amfi_code")["nav"].pct_change()

    meta_cols = [c for c in ["amfi_code", "scheme_name", "fund_house", "category", "sub_category"] if fund is not None and c in fund.columns]
    fund_meta = fund[meta_cols].drop_duplicates(subset=["amfi_code"]) if meta_cols else pd.DataFrame()

    # --------------------------------------------------------------
    # 1. Historical VaR (95%) & CVaR for all 40 schemes
    # --------------------------------------------------------------
    var_rows = []
    for code, grp in nav.groupby("amfi_code"):
        rets = grp["daily_return"].dropna()
        if len(rets) < 20:
            continue
        var_95 = np.percentile(rets, 5)
        tail = rets[rets <= var_95]
        cvar_95 = tail.mean() if not tail.empty else var_95
        var_rows.append({
            "amfi_code": code,
            "obs_days": len(rets),
            "var_95_daily_pct": round(var_95 * 100, 3),
            "cvar_95_daily_pct": round(cvar_95 * 100, 3),
            "worst_day_pct": round(rets.min() * 100, 3),
            "best_day_pct": round(rets.max() * 100, 3),
        })

    var_df = pd.DataFrame(var_rows)
    if not fund_meta.empty:
        var_df = var_df.merge(fund_meta, on="amfi_code", how="left")
    var_df = var_df.sort_values("var_95_daily_pct").reset_index(drop=True)

    var_path = os.path.join(REPORTS_DIR, "var_cvar_report.csv")
    var_df.to_csv(var_path, index=False)
    var_df.to_csv("var_cvar_report.csv", index=False)
    print(f"[OK] Task 1: Saved {var_path} ({len(var_df)} schemes)")
    print("  Highest tail-risk (most negative VaR):")
    print(var_df[["scheme_name", "var_95_daily_pct", "cvar_95_daily_pct"]].head(3).to_string(index=False))

    # --------------------------------------------------------------
    # 2. Rolling 90-day Sharpe Ratio for 5 key funds
    # --------------------------------------------------------------
    key_codes = [119551, 120503, 118632, 119092, 120841]
    avail_codes = nav["amfi_code"].unique().tolist()
    plot_codes = [c for c in key_codes if c in avail_codes]
    if len(plot_codes) < 5:
        plot_codes = avail_codes[:5]

    plt.figure(figsize=(12, 6))
    for code in plot_codes:
        g = nav[nav["amfi_code"] == code].sort_values("date").copy()
        roll_mean = g["daily_return"].rolling(90).mean()
        roll_std = g["daily_return"].rolling(90).std()
        g["rolling_sharpe_90d"] = (roll_mean / roll_std) * np.sqrt(252)
        label = (
            fund_meta.loc[fund_meta["amfi_code"] == code, "scheme_name"].values[0]
            if not fund_meta.empty and code in fund_meta["amfi_code"].values
            else str(code)
        )
        plt.plot(g["date"], g["rolling_sharpe_90d"], linewidth=1.6, label=label)

    plt.axhline(0, color="black", linestyle="--", linewidth=0.9, alpha=0.7)
    plt.title("Rolling 90-Day Sharpe Ratio — 5 Key Mutual Fund Schemes")
    plt.xlabel("Date")
    plt.ylabel("Annualized Rolling 90-Day Sharpe Ratio")
    plt.legend(fontsize=8, loc="best")
    plt.tight_layout()
    chart_path = os.path.join(REPORTS_DIR, "rolling_sharpe_chart.png")
    plt.savefig(chart_path, dpi=150)
    plt.close()
    print(f"[OK] Task 2: Saved {chart_path}")

    # --------------------------------------------------------------
    # 3. Investor Cohort Analysis (grouped by first transaction year)
    # --------------------------------------------------------------
    if txns is not None and not txns.empty:
        tdate = find_col(txns, ["date_key", "date", "transaction_date", "txn_date"])
        inv_col = find_col(txns, ["investor_id", "client_id", "folio_no", "user_id", "pan"])
        amt_col = find_col(txns, ["amount", "amount_inr", "txn_amount"])
        type_col = find_col(txns, ["transaction_type", "txn_type"])
        f_col = find_col(txns, ["amfi_code", "scheme_code", "scheme_name"])

        t = txns.copy()
        t["date"] = pd.to_datetime(t[tdate], errors="coerce")
        t["amount"] = pd.to_numeric(t[amt_col], errors="coerce")

        if inv_col:
            first_yr = t.groupby(inv_col)["date"].min().dt.year.rename("cohort_year")
            t = t.merge(first_yr, on=inv_col, how="left")
        else:
            t["cohort_year"] = t["date"].dt.year

        cohort_rows = []
        for yr, grp in t.dropna(subset=["cohort_year"]).groupby("cohort_year"):
            sip_grp = grp[grp[type_col].astype(str).str.upper() == "SIP"] if type_col else grp
            avg_sip = sip_grp["amount"].mean() if not sip_grp.empty else np.nan
            total_inv = grp["amount"].sum()
            top_fund = grp[f_col].value_counts().index[0] if f_col and not grp[f_col].dropna().empty else "N/A"
            cohort_rows.append({
                "cohort_year": int(yr),
                "investors": grp[inv_col].nunique() if inv_col else len(grp),
                "avg_sip_amount": round(avg_sip, 2) if pd.notna(avg_sip) else 0,
                "total_invested": round(total_inv, 2),
                "top_fund_preference": top_fund,
            })
        cohort_df = pd.DataFrame(cohort_rows).sort_values("cohort_year")
        cohort_csv = os.path.join(REPORTS_DIR, "investor_cohort_analysis.csv")
        cohort_df.to_csv(cohort_csv, index=False)
        print(f"[OK] Task 3: Saved {cohort_csv}")
        print(cohort_df.to_string(index=False))

        # ----------------------------------------------------------
        # 4. SIP Continuity Analysis (6+ SIP txns, gap > 35 days = at-risk)
        # ----------------------------------------------------------
        if inv_col and type_col:
            sips = t[t[type_col].astype(str).str.upper() == "SIP"].dropna(subset=[inv_col, "date"]).sort_values([inv_col, "date"])
            sip_counts = sips.groupby(inv_col).size()
            eligible = sip_counts[sip_counts >= 6].index
            cont_rows = []
            for inv in eligible:
                dates = sips.loc[sips[inv_col] == inv, "date"].sort_values()
                gaps = dates.diff().dt.days.dropna()
                avg_gap = gaps.mean()
                cont_rows.append({
                    inv_col: inv,
                    "sip_count": len(dates),
                    "avg_gap_days": round(avg_gap, 1),
                    "status": "at-risk" if avg_gap > 35 else "consistent",
                })
            cont_df = pd.DataFrame(cont_rows)
            if not cont_df.empty:
                cont_csv = os.path.join(REPORTS_DIR, "sip_continuity_report.csv")
                cont_df.to_csv(cont_csv, index=False)
                at_risk_pct = (cont_df["status"] == "at-risk").mean() * 100
                print(f"[OK] Task 4: Saved {cont_csv} | Eligible (6+ SIPs): {len(cont_df)} | At-risk (>35d): {at_risk_pct:.1f}%")
            else:
                print("[INFO] Task 4: No investors found with 6+ SIP transactions.")

    # --------------------------------------------------------------
    # 6. Sector HHI Concentration (portfolio_holdings)
    # --------------------------------------------------------------
    if holdings is not None and not holdings.empty:
        ccol = find_col(holdings, ["amfi_code", "scheme_code"])
        scol = find_col(holdings, ["sector", "industry"])
        wcol = next((c for c in holdings.columns if any(k in c.lower() for k in ["weight", "alloc", "pct", "holding"])), None)
        if ccol and scol and wcol:
            h = holdings.copy()
            h[wcol] = pd.to_numeric(h[wcol], errors="coerce").fillna(0)
            sec_wts = h.groupby([ccol, scol])[wcol].sum().reset_index()
            sec_wts["wt_sq"] = sec_wts[wcol] ** 2
            hhi = sec_wts.groupby(ccol)["wt_sq"].sum().reset_index()
            hhi.columns = ["amfi_code", "sector_hhi"]
            hhi["sector_hhi"] = hhi["sector_hhi"].round(1)
            hhi["band"] = hhi["sector_hhi"].apply(
                lambda x: "Very High" if x > 2500 else ("High" if x > 1800 else ("Moderate" if x >= 1000 else "Low / Diversified"))
            )
            if not fund_meta.empty:
                hhi = hhi.merge(fund_meta, on="amfi_code", how="left")
            hhi = hhi.sort_values("sector_hhi", ascending=False)
            hhi_csv = os.path.join(REPORTS_DIR, "sector_hhi_concentration.csv")
            hhi.to_csv(hhi_csv, index=False)
            print(f"[OK] Task 6: Saved {hhi_csv} ({len(hhi)} funds)")


if __name__ == "__main__":
    main()
