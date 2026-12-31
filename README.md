# Mutual Fund Analytics Platform — Bluestock Fintech Capstone

End-to-end financial data engineering, SQLite star-schema modeling, performance analytics, EDA, and downside tail-risk modeling across Indian mutual fund schemes.

## Pipeline Structure
- **Day 1 — Data Ingestion:** data_ingestion.py, live_nav_fetch.py, equirements.txt, raw CSVs + live NAVs from mfapi.in.
- **Day 2 — Cleaning & SQLite Star Schema:** etl/day2_clean_and_load.py, sql/schema.sql, sql/queries.sql, data_dictionary.md, luestock_mf.db, and 10 cleaned CSVs in data/processed/.
- **Day 3 — Fund Performance Analytics:** src/day3_performance_analytics.py, 
otebooks/Performance_Analytics.ipynb (CAGR, Sharpe, Sortino, Volatility, Max Drawdown, 3Y Return vs Benchmark).
- **Day 4 — Exploratory Data Analysis:** src/day4_eda_analysis.py, 
otebooks/EDA_Analysis.ipynb (SIP inflows, category flows, industry folios, AUM share, state transactions).
- **Day 5 — Advanced Risk & Recommender:** src/day5_advanced_analytics.py, src/recommender.py, 
otebooks/Advanced_Analytics.ipynb (95% Historical VaR/CVaR, Sector HHI, risk-grade fund recommender).

## Outputs
All generated CSV summaries and PNG charts are saved in eports/.
