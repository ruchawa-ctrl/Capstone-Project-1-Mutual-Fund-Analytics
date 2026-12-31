from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parent.parent
nav_df = pd.read_csv(BASE / "data" / "processed" / "02_nav_history.csv")
nav_df["date"] = pd.to_datetime(nav_df["date"])

# Pick the fund with the most NAV history
top_code = nav_df["amfi_code"].value_counts().idxmax()
s = nav_df[nav_df["amfi_code"] == top_code].sort_values("date")["nav"].dropna()
returns = np.log(s / s.shift(1)).dropna()

mu, sigma = returns.mean(), returns.std()
S0 = s.iloc[-1]
days, sims = 252 * 5, 1000

np.random.seed(42)
paths = np.zeros((days, sims))
paths[0] = S0
for t in range(1, days):
    z = np.random.standard_normal(sims)
    paths[t] = paths[t - 1] * np.exp((mu - 0.5 * sigma**2) + sigma * z)

p10, p50, p90 = np.percentile(paths, [10, 50, 90], axis=1)
x = np.arange(days) / 252

plt.figure(figsize=(10, 5))
plt.plot(x, p50, label="Median (P50)", color="#0F4C81", linewidth=2)
plt.fill_between(x, p10, p90, alpha=0.25, color="#1E88E5", label="P10–P90 Uncertainty Band")
plt.title(f"5-Year Monte Carlo NAV Simulation (AMFI {top_code}, {sims} paths)")
plt.xlabel("Years")
plt.ylabel("Projected NAV (INR)")
plt.legend()
plt.tight_layout()
out = BASE / "reports" / "b3_monte_carlo_5yr.png"
plt.savefig(out, dpi=150)
print(f"Saved: {out} | Start NAV: {S0:.2f} | 5Y Median: {p50[-1]:.2f}")
