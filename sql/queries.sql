-- 1. Top 5 funds by AUM (latest scheme_performance)
SELECT amfi_code, scheme_name, fund_house, category, aum_crore
FROM fact_performance
ORDER BY aum_crore DESC
LIMIT 5;

-- 2. Average NAV per month across all schemes
SELECT strftime('%Y-%m', date_key) AS year_month,
       ROUND(AVG(nav), 2) AS avg_nav,
       COUNT(*) AS obs_count
FROM fact_nav
GROUP BY year_month
ORDER BY year_month;

-- 3. SIP YoY growth (from monthly_sip_inflows)
SELECT month, sip_inflow_crore, sip_aum_lakh_crore, yoy_growth_pct
FROM monthly_sip_inflows
WHERE yoy_growth_pct IS NOT NULL
ORDER BY month;

-- 4. Investor transactions by state
SELECT state,
       COUNT(*) AS total_txns,
       ROUND(SUM(amount), 2) AS total_amount,
       ROUND(AVG(amount), 2) AS avg_amount
FROM fact_transactions
GROUP BY state
ORDER BY total_amount DESC;

-- 5. Funds with expense ratio < 1%
SELECT amfi_code, scheme_name, fund_house, category, plan, expense_ratio_pct, return_3yr_pct
FROM fact_performance
WHERE expense_ratio_pct < 1.0
ORDER BY expense_ratio_pct ASC;

-- 6. Top 5 funds by 3-Year Return vs Benchmark
SELECT scheme_name, fund_house, return_3yr_pct, benchmark_3yr_pct,
       ROUND(return_3yr_pct - benchmark_3yr_pct, 2) AS outperformance_pct
FROM fact_performance
ORDER BY return_3yr_pct DESC
LIMIT 5;

-- 7. Transaction breakdown by type (SIP / Lumpsum / Redemption)
SELECT transaction_type,
       COUNT(*) AS txn_count,
       ROUND(SUM(amount), 2) AS total_amount,
       ROUND(AVG(amount), 2) AS avg_amount
FROM fact_transactions
GROUP BY transaction_type
ORDER BY total_amount DESC;

-- 8. KYC Status distribution across transactions
SELECT kyc_status,
       COUNT(*) AS txn_count,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM fact_transactions), 2) AS pct_share
FROM fact_transactions
GROUP BY kyc_status
ORDER BY txn_count DESC;

-- 9. Latest AUM share by Fund House
SELECT fund_house, aum_crore, aum_lakh_crore, num_schemes
FROM fact_aum
WHERE date_key = (SELECT MAX(date_key) FROM fact_aum)
ORDER BY aum_crore DESC;

-- 10. Risk-Adjusted Efficiency: Average Sharpe Ratio & Max Drawdown by Risk Grade
SELECT risk_grade,
       COUNT(*) AS num_schemes,
       ROUND(AVG(sharpe_ratio), 2) AS avg_sharpe,
       ROUND(AVG(max_drawdown_pct), 2) AS avg_max_drawdown
FROM fact_performance
GROUP BY risk_grade
ORDER BY avg_sharpe DESC;
