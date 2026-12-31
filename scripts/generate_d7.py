from pathlib import Path
import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
from reportlab.lib import colors
from pptx import Presentation
from pptx.util import Inches, Pt

BASE = Path(__file__).resolve().parent.parent
REPORTS = BASE / "reports"
EXPORTS = BASE / "dashboard" / "exports"
REPORTS.mkdir(exist_ok=True)

# Load scorecard if available
scorecard_path = BASE / "data" / "processed" / "fund_scorecard.csv"
df = pd.read_csv(scorecard_path) if scorecard_path.exists() else pd.DataFrame()
top5 = df.head(5) if not df.empty else pd.DataFrame()

# ---------------- 1. GENERATE FINAL REPORT PDF ----------------
pdf_path = REPORTS / "Final_Report.pdf"
doc = SimpleDocTemplate(str(pdf_path), pagesize=A4)
styles = getSampleStyleSheet()
story = []

story.append(Paragraph("Bluestock Fintech — Mutual Fund Analytics Platform", styles["Title"]))
story.append(Paragraph("Capstone Final Report | Rucha Walvekar", styles["Heading2"]))
story.append(Spacer(1, 12))

story.append(Paragraph("1. Executive Summary", styles["Heading2"]))
story.append(Paragraph(
    "This capstone delivers an end-to-end Mutual Fund Analytics Platform covering automated ETL ingestion, "
    "SQLite star-schema warehousing, exploratory data analysis, risk-adjusted performance modeling "
    "(CAGR, Sharpe, Sortino, Alpha, Beta, Max Drawdown, 95% VaR/CVaR, Sector HHI), a fund recommender, "
    "and a 4-page interactive Power BI dashboard.",
    styles["BodyText"]
))
story.append(Spacer(1, 12))

if not top5.empty:
    story.append(Paragraph("2. Top 5 Funds (Scorecard Snapshot)", styles["Heading2"]))
    cols = [c for c in ["scheme_name", "cagr_3yr_pct", "sharpe_ratio", "alpha_ann_pct", "composite_score"] if c in top5.columns]
    table_data = [cols] + top5[cols].round(2).astype(str).values.tolist()
    t = Table(table_data)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F4C81")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]))
    story.append(t)
    story.append(Spacer(1, 12))

story.append(Paragraph("3. Interactive Power BI Dashboard Views", styles["Heading2"]))
for img_name, title in [
    ("page1_industry_overview.png", "Page 1 — Industry Overview"),
    ("page2_fund_performance.png", "Page 2 — Fund Performance"),
    ("page3_investor_analytics.png", "Page 3 — Investor Analytics"),
    ("page4_sip_market_trends.png", "Page 4 — SIP & Market Trends"),
]:
    img_path = EXPORTS / img_name
    if img_path.exists():
        story.append(Paragraph(title, styles["Heading3"]))
        story.append(Image(str(img_path), width=480, height=270))
        story.append(Spacer(1, 10))

doc.build(story)
print(f"Created: {pdf_path}")

# ---------------- 2. GENERATE PRESENTATION PPTX ----------------
pptx_path = REPORTS / "Presentation.pptx"
prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)

# Slide 1: Title
slide = prs.slides.add_slide(prs.slide_layouts[0])
slide.shapes.title.text = "Mutual Fund Analytics Platform"
slide.placeholders[1].text = "Bluestock Fintech Capstone Project | Rucha Walvekar"

# Slide 2: Project Overview
slide = prs.slides.add_slide(prs.slide_layouts[1])
slide.shapes.title.text = "Project Architecture & Deliverables"
tf = slide.placeholders[1].text_frame
for line in [
    "D1: Automated ETL pipeline (data_ingestion.py, live_nav_fetch.py, day2_clean_and_load.py)",
    "D2: SQLite star-schema warehouse (bluestock_mf.db) + schema.sql & queries.sql",
    "D3–D4: EDA & Risk-Adjusted Performance (CAGR, Sharpe, Sortino, Alpha, Beta, VaR/CVaR)",
    "D5: 4-Page Interactive Power BI Dashboard (bluestock_mf_dashboard.pbix)",
    "D6: Advanced Analytics, Sector HHI, Cohort Analysis & Recommender System",
]:
    p = tf.add_paragraph()
    p.text = line
    p.font.size = Pt(20)

# Slides 3-6: Dashboard Pages
for img_name, title in [
    ("page1_industry_overview.png", "Dashboard Page 1: Industry Overview"),
    ("page2_fund_performance.png", "Dashboard Page 2: Fund Performance"),
    ("page3_investor_analytics.png", "Dashboard Page 3: Investor Analytics"),
    ("page4_sip_market_trends.png", "Dashboard Page 4: SIP & Market Trends"),
]:
    img_path = EXPORTS / img_name
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    slide.shapes.title.text = title
    if img_path.exists():
        slide.shapes.add_picture(str(img_path), Inches(0.6), Inches(1.3), width=Inches(12.1))

prs.save(str(pptx_path))
print(f"Created: {pptx_path}")
