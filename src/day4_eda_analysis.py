import os
import sqlite3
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


def main():
    conn = sqlite3.connect(DB_PATH)
    sip = load_table(conn, "monthly_sip_inflows")
    cat = load_table(conn, "category_inflows")
    folio = load_table(conn, "industry_folio_count")
    txns = load_table(conn, "fact_transactions")
    aum = load_table(conn, "fact_aum")
    conn.close()

    # Chart 1: Monthly SIP Inflows Trend
    if sip is not None and not sip.empty:
        plt.figure(figsize=(10, 5))
        plt.plot(sip["month"], sip["sip_inflow_crore"], marker="o", linewidth=2, color="#1f77b4")
        plt.xticks(rotation=45, fontsize=8)
        plt.ylabel("SIP Inflow (INR Crore)")
        plt.title("Monthly SIP Inflow Trend")
        plt.tight_layout()
        plt.savefig(os.path.join(REPORTS_DIR, "day4_sip_inflows_trend.png"), dpi=150)
        plt.close()
        print("[OK] Saved day4_sip_inflows_trend.png")

    # Chart 2: Category Net Inflows
    if cat is not None and not cat.empty:
        cat_sum = cat.groupby("category")["net_inflow_crore"].sum().sort_values(ascending=False)
        plt.figure(figsize=(8, 5))
        cat_sum.plot(kind="bar", color="#2ca02c")
        plt.ylabel("Cumulative Net Inflow (INR Crore)")
        plt.title("Total Net Inflows by Category")
        plt.xticks(rotation=30, ha="right")
        plt.tight_layout()
        plt.savefig(os.path.join(REPORTS_DIR, "day4_category_inflows.png"), dpi=150)
        plt.close()
        print("[OK] Saved day4_category_inflows.png")

    # Chart 3: Industry Folio Growth
    if folio is not None and not folio.empty:
        plt.figure(figsize=(10, 5))
        plt.plot(folio["month"], folio["total_folios_crore"], marker="o", label="Total Folios")
        if "equity_folios_crore" in folio.columns:
            plt.plot(folio["month"], folio["equity_folios_crore"], marker="s", label="Equity Folios")
        plt.xticks(rotation=45, fontsize=8)
        plt.ylabel("Folios (Crore)")
        plt.title("Industry Folio Count Growth")
        plt.legend()
        plt.tight_layout()
        plt.savefig(os.path.join(REPORTS_DIR, "day4_folio_growth.png"), dpi=150)
        plt.close()
        print("[OK] Saved day4_folio_growth.png")

    # Chart 4: Top 10 States by Transaction Amount
    if txns is not None and not txns.empty and "state" in txns.columns and "amount" in txns.columns:
        top_states = txns.groupby("state")["amount"].sum().sort_values(ascending=False).head(10)
        plt.figure(figsize=(9, 5))
        top_states.sort_values().plot(kind="barh", color="#ff7f0e")
        plt.xlabel("Total Transaction Amount (INR)")
        plt.title("Top 10 States by Investor Transaction Amount")
        plt.tight_layout()
        plt.savefig(os.path.join(REPORTS_DIR, "day4_top_states_transactions.png"), dpi=150)
        plt.close()
        print("[OK] Saved day4_top_states_transactions.png")

    # Summary CSV: Latest AUM by Fund House
    if aum is not None and not aum.empty and "date_key" in aum.columns:
        latest_date = aum["date_key"].max()
        latest_aum = aum[aum["date_key"] == latest_date].sort_values("aum_crore", ascending=False)
        out_csv = os.path.join(REPORTS_DIR, "day4_latest_aum_by_amc.csv")
        latest_aum.to_csv(out_csv, index=False)
        print(f"[OK] Saved {out_csv}")

    print("[DONE] Day 4 EDA complete.")


if __name__ == "__main__":
    main()
