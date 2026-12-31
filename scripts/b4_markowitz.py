from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parent.parent
nav_df = pd.read_csv(BASE / "data" / "processed" / "02_nav_history.csv")
nav_df["date"] = pd.to_datetime(nav_df["date"])

top5_codes = nav_df["amfi_code"].value_counts().head(5).index.tolist()
pivot = nav_df[nav_df["amfi_code"].isin(top5_codes)].pivot_table(
    index="date", columns="amfi_code", values="nav"
).ffill().dropna()

rets = pivot.pct_change().dropna()
mean_r = rets.mean() * 252
cov = rets.cov() * 252

n_ports = 5000
results = np.zeros((3, n_ports))
weights_list = []

np.random.seed(42)
for i in range(n_ports):
    w = np.random.random(len(top5_codes))
    w /= w.sum()
    weights_list.append(w)
    port_r = np.dot(w, mean_r)
    port_v = np.sqrt(np.dot(w.T, np.dot(cov, w)))
    results[0, i] = port_v
    results[1, i] = port_r
    results[2, i] = (port_r - 0.065) / port_v  # Rf = 6.5%

best_idx = np.argmax(results[2])
plt.figure(figsize=(10, 6))
sc = plt.scatter(results[0] * 100, results[1] * 100, c=results[2], cmap="viridis", s=10, alpha=0.6)
plt.colorbar(sc, label="Sharpe Ratio")
plt.scatter(results[0, best_idx] * 100, results[1, best_idx] * 100, color="red", s=120, marker="*", label="Max Sharpe Portfolio")
plt.title("Markowitz Efficient Frontier (5 Mutual Funds)")
plt.xlabel("Annualized Volatility (%)")
plt.ylabel("Annualized Return (%)")
plt.legend()
plt.tight_layout()
out = BASE / "reports" / "b4_efficient_frontier.png"
plt.savefig(out, dpi=150)
print(f"Saved: {out} | Best Sharpe: {results[2, best_idx]:.2f}")
print("Optimal Weights:", dict(zip(top5_codes, np.round(weights_list[best_idx], 4))))
