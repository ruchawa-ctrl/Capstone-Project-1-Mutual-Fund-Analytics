from pathlib import Path
from datetime import date
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
df = pd.read_csv(BASE / "data" / "processed" / "fund_scorecard.csv").head(5)

html = f"""
<html>
<head><style>
  body {{ font-family: Arial, sans-serif; color: #0F172A; }}
  h2 {{ color: #0F4C81; }}
  table {{ border-collapse: collapse; width: 100%; }}
  th {{ background: #0F4C81; color: white; padding: 8px; text-align: left; }}
  td {{ border: 1px solid #E2E8F0; padding: 8px; }}
</style></head>
<body>
  <h2>Bluestock Mutual Fund Weekly Performance Summary</h2>
  <p>Report Date: <b>{date.today()}</b></p>
  {df.to_html(index=False)}
</body>
</html>
"""
out = BASE / "reports" / "weekly_summary.html"
out.write_text(html, encoding="utf-8")
print(f"Saved HTML report: {out}")
