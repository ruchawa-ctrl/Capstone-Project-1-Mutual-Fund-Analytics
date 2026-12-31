import os
import sqlite3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.express as px
import plotly.graph_objects as go

DB_PATH = "bluestock_mf.db"
OUT_DIR = os.path.join("reports", "eda_charts")
os.makedirs(OUT_DIR, exist_ok=True)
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
    aum = load_table(conn, "fact_aum")
    sip = load_table(conn, "monthly_sip_inflows")
    cat = load_table(conn, "category_inflows")
    folio = load_table(conn, "industry_folio_count")
    txns = load_table(conn, "fact_transactions")
    holdings = load_table(conn, "portfolio_holdings")
    conn.close()

    # --------------------------------------------------------------
    # 1. NAV Trend Analysis (All 40 schemes 2022–2026) — Plotly + PNG
    # --------------------------------------------------------------
    if nav is not None and not nav.empty:
        ndate = find_col(nav, ["date_key", "date", "nav_date"])
        nav["date"] = pd.to_datetime(nav[ndate], errors="coerce")
        nav["nav"] = pd.to_numeric(nav["nav"], errors="coerce")
        nav = nav.sort_values(["amfi_code", "date"])
        if fund is not None and "scheme_name" in fund.columns:
            nav_plot = nav.merge(fund[["amfi_code", "scheme_name"]].drop_duplicates(), on="amfi_code", how="left")
            color_col = "scheme_name"
        else:
            nav_plot = nav.copy()
            color_col = "amfi_code"

        fig1 = px.line(nav_plot, x="date", y="nav", color=color_col,
                       title="Daily NAV Trend — All 40 Mutual Fund Schemes (2022–2026)")
        # Highlight 2023 bull run & 2024 market corrections
        fig1.add_vrect(x0="2023-03-01", x1="2023-12-31", fillcolor="green", opacity=0.12,
                       line_width=0, annotation_text="2023 Bull Run", annotation_position="top left")
        fig1.add_vrect(x0="2024-09-25", x1="2024-12-31", fillcolor="red", opacity=0.12,
                       line_width=0, annotation_text="2024 Correction", annotation_position="top left")
        fig1.update_layout(showlegend=False, xaxis_title="Date", yaxis_title="NAV (INR)")
        fig1.write_html(os.path.join(OUT_DIR, "01_nav_trend_plotly.html"))

        # Static PNG version (normalized so all 40 schemes are comparable)
        plt.figure(figsize=(12, 6))
        for code, grp in nav.groupby("amfi_code"):
            g = grp.dropna(subset=["date", "nav"])
            if not g.empty and g["nav"].iloc[0] > 0:
                plt.plot(g["date"], g["nav"] / g["nav"].iloc[0] * 100, alpha=0.45, linewidth=1)
        plt.axvspan(pd.Timestamp("2023-03-01"), pd.Timestamp("2023-12-31"), color="green", alpha=0.12, label="2023 Bull Run")
        plt.axvspan(pd.Timestamp("2024-09-25"), pd.Timestamp("2024-12-31"), color="red", alpha=0.12, label="2024 Correction")
        plt.title("Normalized Daily NAV Trend — All 40 Schemes (Base = 100)")
        plt.xlabel("Date"); plt.ylabel("Normalized NAV")
        plt.legend(); plt.tight_layout()
        plt.savefig(os.path.join(OUT_DIR, "01_nav_trend_40_schemes.png"), dpi=150)
        plt.close()
        print("[OK] 01_nav_trend_40_schemes.png & plotly HTML")

    # --------------------------------------------------------------
    # 2. AUM Growth Grouped Bar Chart (2022–2025) — Seaborn
    # --------------------------------------------------------------
    if aum is not None and not aum.empty:
        adate = find_col(aum, ["date_key", "date"])
        aum["year"] = pd.to_datetime(aum[adate], errors="coerce").dt.year
        aum_yr = aum.groupby(["fund_house", "year"])["aum_lakh_crore"].max().reset_index()
        aum_yr = aum_yr[aum_yr["year"].between(2022, 2025)]
        order = aum_yr.groupby("fund_house")["aum_lakh_crore"].max().sort_values(ascending=False).index

        plt.figure(figsize=(13, 6.5))
        ax = sns.barplot(data=aum_yr, x="fund_house", y="aum_lakh_crore", hue="year", order=order, palette="viridis")
        plt.xticks(rotation=30, ha="right")
        plt.ylabel("AUM (Lakh Crore INR)")
        plt.title("AUM Growth by Fund House (2022–2025) — SBI Mutual Fund Dominance")
        sbi_max = aum_yr[aum_yr["fund_house"].str.contains("SBI", case=False, na=False)]["aum_lakh_crore"].max()
        if pd.notna(sbi_max):
            plt.annotate(f"SBI Peak: ₹{sbi_max:.1f}L Cr", xy=(0, sbi_max), xytext=(0.8, sbi_max * 0.95),
                         arrowprops=dict(arrowstyle="->", color="red"), fontweight="bold", color="red")
        plt.tight_layout()
        plt.savefig(os.path.join(OUT_DIR, "02_aum_growth_by_amc.png"), dpi=150)
        plt.close()
        print("[OK] 02_aum_growth_by_amc.png")

    # --------------------------------------------------------------
    # 3. SIP Inflow Time-Series (Jan 2022 – Dec 2025) — Plotly + PNG
    # --------------------------------------------------------------
    if sip is not None and not sip.empty:
        fig3 = px.line(sip, x="month", y="sip_inflow_crore", markers=True,
                       title="Monthly SIP Inflows (Jan 2022 – Dec 2025)")
        max_idx = sip["sip_inflow_crore"].idxmax()
        max_row = sip.loc[max_idx]
        fig3.add_annotation(x=max_row["month"], y=max_row["sip_inflow_crore"],
                            text=f"ATH: ₹{max_row['sip_inflow_crore']:,.0f} Cr ({max_row['month']})",
                            showarrow=True, arrowhead=2, ay=-40)
        fig3.write_html(os.path.join(OUT_DIR, "03_sip_inflows_plotly.html"))

        plt.figure(figsize=(12, 5.5))
        plt.plot(sip["month"], sip["sip_inflow_crore"], marker="o", linewidth=2, color="#1f77b4")
        plt.annotate(f"ATH: ₹{max_row['sip_inflow_crore']:,.0f} Cr\n({max_row['month']})",
                     xy=(max_idx, max_row["sip_inflow_crore"]),
                     xytext=(max(0, max_idx - 10), max_row["sip_inflow_crore"] * 0.92),
                     arrowprops=dict(arrowstyle="->", color="crimson"), fontweight="bold", color="crimson")
        plt.xticks(range(0, len(sip), 3), sip["month"].iloc[::3], rotation=45)
        plt.ylabel("SIP Inflow (₹ Crore)"); plt.title("Monthly SIP Inflow Trend (Jan 2022 – Dec 2025)")
        plt.tight_layout()
        plt.savefig(os.path.join(OUT_DIR, "03_sip_inflow_timeseries.png"), dpi=150)
        plt.close()
        print("[OK] 03_sip_inflow_timeseries.png & plotly HTML")

    # --------------------------------------------------------------
    # 4. Category Inflow Heatmap — Seaborn
    # --------------------------------------------------------------
    if cat is not None and not cat.empty:
        piv = cat.pivot_table(index="category", columns="month", values="net_inflow_crore", aggfunc="sum")
        plt.figure(figsize=(14, 6))
        sns.heatmap(piv, cmap="RdYlGn", center=0, linewidths=0.3, cbar_kws={"label": "Net Inflow (₹ Cr)"})
        plt.title("Monthly Net Inflow Heatmap by Fund Category")
        plt.xlabel("Month"); plt.ylabel("Category")
        plt.tight_layout()
        plt.savefig(os.path.join(OUT_DIR, "04_category_inflow_heatmap.png"), dpi=150)
        plt.close()
        print("[OK] 04_category_inflow_heatmap.png")

    # --------------------------------------------------------------
    # 5. Investor Demographics (Age Pie, SIP Box Plot, Gender Split)
    # --------------------------------------------------------------
    if txns is not None and not txns.empty:
        age_col = find_col(txns, ["age_group", "investor_age_group", "age_bracket"])
        amt_col = find_col(txns, ["amount", "amount_inr", "txn_amount"])
        gen_col = find_col(txns, ["gender", "investor_gender"])
        type_col = find_col(txns, ["transaction_type", "txn_type"])

        if age_col:
            plt.figure(figsize=(7, 6))
            txns[age_col].value_counts().plot(kind="pie", autopct="%1.1f%%", startangle=140, colormap="Set2")
            plt.ylabel(""); plt.title("Investor Distribution by Age Group")
            plt.tight_layout()
            plt.savefig(os.path.join(OUT_DIR, "05a_demographics_age_pie.png"), dpi=150)
            plt.close()

            if amt_col:
                sip_df = txns[txns[type_col].astype(str).str.upper() == "SIP"] if type_col else txns
                if sip_df.empty:
                    sip_df = txns
                plt.figure(figsize=(9, 5.5))
                sns.boxplot(data=sip_df, x=age_col, y=amt_col, palette="pastel")
                plt.ylim(0, sip_df[amt_col].quantile(0.95) * 1.15)
                plt.title("SIP Amount Distribution by Age Group")
                plt.xlabel("Age Group"); plt.ylabel("Amount (INR)")
                plt.tight_layout()
                plt.savefig(os.path.join(OUT_DIR, "05b_sip_amount_by_age_boxplot.png"), dpi=150)
                plt.close()

        if gen_col:
            plt.figure(figsize=(6.5, 5.5))
            txns[gen_col].value_counts().plot(kind="pie", autopct="%1.1f%%", startangle=90, colors=["#4c72b0", "#dd8452", "#55a868"])
            plt.ylabel(""); plt.title("Investor Gender Split")
            plt.tight_layout()
            plt.savefig(os.path.join(OUT_DIR, "05c_demographics_gender_split.png"), dpi=150)
            plt.close()
        print("[OK] 05a/05b/05c demographics charts saved")

    # --------------------------------------------------------------
    # 6. Geographic Distribution (State Bar Chart + T30 vs B30 Pie)
    # --------------------------------------------------------------
    if txns is not None and not txns.empty:
        st_col = find_col(txns, ["state", "investor_state"])
        amt_col = find_col(txns, ["amount", "amount_inr", "txn_amount"])
        tier_col = find_col(txns, ["city_tier", "tier", "t30_b30"])

        if st_col and amt_col:
            top_st = txns.groupby(st_col)[amt_col].sum().sort_values(ascending=True).tail(15)
            plt.figure(figsize=(10, 6.5))
            top_st.plot(kind="barh", color="#2b8cbe")
            plt.xlabel("Total Amount (INR)"); plt.title("Geographic Distribution: SIP/Transaction Amount by State")
            plt.tight_layout()
            plt.savefig(os.path.join(OUT_DIR, "06a_state_distribution_bar.png"), dpi=150)
            plt.close()

        if tier_col:
            plt.figure(figsize=(6.5, 5.5))
            txns[tier_col].value_counts().plot(kind="pie", autopct="%1.1f%%", startangle=90, colors=["#66c2a5", "#fc8d62"])
            plt.ylabel(""); plt.title("T30 vs B30 City Tier Distribution")
            plt.tight_layout()
            plt.savefig(os.path.join(OUT_DIR, "06b_t30_vs_b30_pie.png"), dpi=150)
            plt.close()
        print("[OK] 06a/06b geographic charts saved")

    # --------------------------------------------------------------
    # 7. Folio Count Growth (Jan 2022 – Dec 2025)
    # --------------------------------------------------------------
    if folio is not None and not folio.empty:
        plt.figure(figsize=(11, 5.5))
        plt.plot(folio["month"], folio["total_folios_crore"], marker="o", linewidth=2.2, color="#2ca02c", label="Total Folios (Cr)")
        if "equity_folios_crore" in folio.columns:
            plt.plot(folio["month"], folio["equity_folios_crore"], marker="s", linewidth=1.8, linestyle="--", label="Equity Folios (Cr)")
        first_v, last_v = folio["total_folios_crore"].iloc[0], folio["total_folios_crore"].iloc[-1]
        plt.annotate(f"Start: {first_v:.2f} Cr\n({folio['month'].iloc[0]})", xy=(0, first_v), xytext=(1, first_v + 2),
                     arrowprops=dict(arrowstyle="->"), fontsize=9)
        plt.annotate(f"Peak: {last_v:.2f} Cr\n({folio['month'].iloc[-1]})", xy=(len(folio)-1, last_v),
                     xytext=(max(0, len(folio)-6), last_v - 3), arrowprops=dict(arrowstyle="->", color="green"), fontweight="bold")
        plt.xticks(rotation=45)
        plt.ylabel("Folios (Crore)"); plt.title("Mutual Fund Industry Folio Count Growth")
        plt.legend(); plt.tight_layout()
        plt.savefig(os.path.join(OUT_DIR, "07_folio_count_growth.png"), dpi=150)
        plt.close()
        print("[OK] 07_folio_count_growth.png")

    # --------------------------------------------------------------
    # 8. NAV Return Correlation Matrix (10 Selected Funds) — Seaborn
    # --------------------------------------------------------------
    if nav is not None and not nav.empty:
        top_codes = sorted(nav["amfi_code"].dropna().unique())[:10]
        sub = nav[nav["amfi_code"].isin(top_codes)].copy()
        sub["daily_ret"] = sub.groupby("amfi_code")["nav"].pct_change()
        piv_ret = sub.pivot_table(index="date", columns="amfi_code", values="daily_ret")
        if fund is not None and "scheme_name" in fund.columns:
            nmap = dict(zip(fund["amfi_code"], fund["scheme_name"].str[:22]))
            piv_ret.columns = [nmap.get(c, str(c)) for c in piv_ret.columns]
        corr = piv_ret.corr()
        plt.figure(figsize=(10, 8))
        sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", vmin=-1, vmax=1, linewidths=0.4)
        plt.title("Daily NAV Return Correlation Matrix (10 Selected Funds)")
        plt.xticks(rotation=35, ha="right", fontsize=8); plt.yticks(fontsize=8)
        plt.tight_layout()
        plt.savefig(os.path.join(OUT_DIR, "08_nav_correlation_heatmap.png"), dpi=150)
        plt.close()
        print("[OK] 08_nav_correlation_heatmap.png")

    # --------------------------------------------------------------
    # 9. Sector Allocation Donut Chart (portfolio_holdings)
    # --------------------------------------------------------------
    if holdings is not None and not holdings.empty:
        sec_col = find_col(holdings, ["sector", "industry"])
        wt_col = next((c for c in holdings.columns if any(k in c.lower() for k in ["weight", "alloc", "pct", "holding"])), None)
        if sec_col and wt_col:
            h_df = holdings.copy()
            h_df[wt_col] = pd.to_numeric(h_df[wt_col], errors="coerce").fillna(0)
            sec_agg = h_df.groupby(sec_col)[wt_col].sum().sort_values(ascending=False)
            top_sec = sec_agg.head(8).copy()
            if len(sec_agg) > 8:
                top_sec["Others"] = sec_agg.iloc[8:].sum()

            plt.figure(figsize=(8, 8))
            wedges, texts, autotexts = plt.pie(top_sec.values, labels=top_sec.index, autopct="%1.1f%%",
                                               startangle=140, pctdistance=0.82)
            centre = plt.Circle((0, 0), 0.62, fc="white")
            plt.gca().add_artist(centre)
            plt.title("Aggregate Sector Allocation Across Equity Funds")
            plt.tight_layout()
            plt.savefig(os.path.join(OUT_DIR, "09_sector_allocation_donut.png"), dpi=150)
            plt.close()
            print("[OK] 09_sector_allocation_donut.png")

    # Bonus Chart 10: Expense Ratio Distribution
    perf = load_table(sqlite3.connect(DB_PATH), "fact_performance")
    if perf is not None and "expense_ratio_pct" in perf.columns:
        plt.figure(figsize=(8, 5))
        sns.histplot(perf["expense_ratio_pct"].dropna(), bins=15, kde=True, color="#9467bd")
        plt.xlabel("Expense Ratio (%)"); plt.title("Distribution of Fund Expense Ratios")
        plt.tight_layout()
        plt.savefig(os.path.join(OUT_DIR, "10_expense_ratio_distribution.png"), dpi=150)
        plt.close()
        print("[OK] 10_expense_ratio_distribution.png")

    # Bonus Chart 11: Return vs Volatility by Category
    if perf is not None and {"std_dev_ann_pct", "return_3yr_pct", "category"}.issubset(perf.columns):
        plt.figure(figsize=(9, 5.5))
        sns.scatterplot(data=perf, x="std_dev_ann_pct", y="return_3yr_pct", hue="category", s=90)
        plt.title("3-Year Return vs Annualized Volatility by Category")
        plt.tight_layout()
        plt.savefig(os.path.join(OUT_DIR, "11_return_vs_volatility_category.png"), dpi=150)
        plt.close()
        print("[OK] 11_return_vs_volatility_category.png")

    # Bonus Chart 12: Transaction Type Mix
    if txns is not None and not txns.empty:
        tcol = find_col(txns, ["transaction_type", "txn_type"])
        if tcol:
            plt.figure(figsize=(7, 5))
            txns[tcol].value_counts().plot(kind="bar", color=["#1f77b4", "#ff7f0e", "#d62728"])
            plt.xticks(rotation=0); plt.ylabel("Transaction Count")
            plt.title("Investor Transactions by Type (SIP / Lumpsum / Redemption)")
            plt.tight_layout()
            plt.savefig(os.path.join(OUT_DIR, "12_transaction_type_mix.png"), dpi=150)
            plt.close()
            print("[OK] 12_transaction_type_mix.png")

    print(f"\n[DONE] All EDA charts exported to {OUT_DIR}")


if __name__ == "__main__":
    main()
