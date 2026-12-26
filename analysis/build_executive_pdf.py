import os
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from pypdf import PdfReader

OUT_PDF = "docs/executive_readout.pdf"
CHART_PATH = "docs/figures/parallel_trends.png"

doc = SimpleDocTemplate(
    OUT_PDF,
    pagesize=A4,
    leftMargin=14 * mm,
    rightMargin=14 * mm,
    topMargin=12 * mm,
    bottomMargin=12 * mm,
)

styles = getSampleStyleSheet()
title_style = ParagraphStyle(
    "ExecTitle",
    parent=styles["Heading1"],
    fontSize=15.5,
    leading=19,
    textColor=colors.HexColor("#111827"),
    spaceAfter=2,
)
sub_style = ParagraphStyle(
    "ExecSub",
    parent=styles["Normal"],
    fontSize=8.5,
    leading=11,
    textColor=colors.HexColor("#4b5563"),
    spaceAfter=6,
)
h2_style = ParagraphStyle(
    "ExecH2",
    parent=styles["Heading2"],
    fontSize=11,
    leading=14,
    textColor=colors.HexColor("#be123c"),
    spaceBefore=5,
    spaceAfter=3,
)
body_style = ParagraphStyle(
    "ExecBody",
    parent=styles["Normal"],
    fontSize=8.7,
    leading=11.8,
    textColor=colors.HexColor("#1f2937"),
    spaceAfter=4,
)
callout_style = ParagraphStyle(
    "Callout",
    parent=styles["Normal"],
    fontSize=9.0,
    leading=12.2,
    textColor=colors.HexColor("#111827"),
)

story = []

# ==============================================================================
# PAGE 1: THE ANSWER FIRST, INCREMENTALITY CHART & WEEK-21 ROOT CAUSE
# ==============================================================================
story.append(Paragraph("TOMATO BOOST ADS: EXECUTIVE READOUT &amp; PRODUCT DECISION", title_style))
story.append(Paragraph("Scope: 6-Month Evaluation (6 Apr – 4 Oct 2026 | 9 Cities | 811,935 Orders | ₹77.71 Lakh Ad Spend)", sub_style))

# Answer-First Callout Box
ans_table = Table(
    [[Paragraph(
        "<b>THE ANSWER FIRST — WHAT IS TRUE ABOUT BOOST:</b><br/>"
        "Sales quotes a <b>3.11x naive ROAS</b> (₹2.42 Cr 24h attributed GMV ÷ ₹77.71 lakh ad spend), but causal analysis proves "
        "most of those orders would have happened organically. Across the 1 June Wave 1 launch (4 early vs. 5 late cities), "
        "Difference-in-Differences estimates an <b>Incremental ROAS of 0.48x</b> (95% CI: <b>[-0.21x, 1.23x]</b>; Synthetic Control: <b>0.49x</b>). "
        "Because the interval spans zero, <b>net-new GMV lift is statistically unproven</b> (inconclusive, not proof of zero). Meanwhile, "
        "the Week 21 dip was <b>not an ads failure</b>—it was a <b>64.47% UPI payment failure bug on Android 7.4.0 in Kolkata</b> costing ~<b>₹3.21 lakh</b>.",
        callout_style,
    )]],
    colWidths=[182 * mm],
)
ans_table.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fef2f2")),
    ("BOX", (0, 0), (-1, -1), 1.0, colors.HexColor("#e11d48")),
    ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ("TOPPADDING", (0, 0), (-1, -1), 6),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
]))
story.append(ans_table)
story.append(Spacer(1, 5))

# Key Metrics Strip
kpi_data = [
    ["6-Month Delivered GMV", "Total Boost Ad Spend", "Viewable CTR / CVR", "Naive 24h ROAS", "Causal DiD iROAS"],
    ["₹46.23 Cr\n(811,935 orders)", "₹77,70,833\n(411 advertisers)", "5.11% CTR\n5.22% CVR", "3.11x\n(0.13x at 1h; 3.76x 7d)", "0.48x\n95% CI [-0.21x, 1.23x]"],
]
kpi_tbl = Table(kpi_data, colWidths=[36.4 * mm] * 5)
kpi_tbl.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111827")),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTSIZE", (0, 0), (-1, 0), 7.5),
    ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#f9fafb")),
    ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
    ("FONTSIZE", (0, 1), (-1, 1), 8.2),
    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d1d5db")),
    ("TOPPADDING", (0, 0), (-1, -1), 4),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
]))
story.append(kpi_tbl)

# Incrementality Chart Section
story.append(Paragraph("1. Causal Incrementality Evidence (Wave 1 Launch: 4 Early vs. 5 Late Cities)", h2_style))
story.append(Paragraph(
    "Pre-launch weekly GMV gaps (Weeks 1–8) were flat (mean ₹0.11M, Week 5 placebo iROAS = 0.25x), validating parallel trends. "
    "After Wave 1 launched on 1 June (Weeks 9–16), early cities gained only +₹27,484/city-week above control (<b>0.48x iROAS</b>; "
    "rain/festival-controlled TWFE = <b>0.56x</b>). Comparing Boost buyers (4.20★, ₹2.28L pre-GMV) vs. non-buyers (3.86★, ₹1.68L pre-GMV) "
    "reflects restaurant self-selection, not true ad lift.",
    body_style,
))

if os.path.exists(CHART_PATH):
    img = Image(CHART_PATH, width=178 * mm, height=74 * mm)
    story.append(img)

# Week-21 Root Cause Section
story.append(Paragraph("2. Week-21 Dip Root Cause: Isolated Android 7.4.0 + UPI Bug in Kolkata", h2_style))
w21_data = [
    ["Metric (Kolkata W20 → W21)", "Week 20", "Week 21", "Change", "Root-Cause Finding"],
    ["Sessions & Attempts/Session", "19,664 | 0.1792", "19,382 | 0.1798", "-1.43% | +0.33%", "Traffic & checkout intent completely normal"],
    ["Order Success Rate & AOV", "94.92% | ₹566.69", "77.59% | ₹554.31", "-17.33 pp | -2.18%", "Checkout success collapsed (rain 240.7mm did not cut traffic)"],
    ["Android 7.4.0 + UPI Failure", "Baseline ~2.1%", "64.47% (606/940)", "+62.4 pp spike", "Cost 580 lost orders = ₹3,21,312 (~₹3.21 lakh) & -20.91% Kolkata GMV"],
]
w21_tbl = Table(w21_data, colWidths=[41 * mm, 29 * mm, 31 * mm, 27 * mm, 54 * mm])
w21_tbl.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTSIZE", (0, 0), (-1, -1), 7.6),
    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d1d5db")),
    ("BACKGROUND", (0, 3), (-1, 3), colors.HexColor("#fef2f2")),
    ("TOPPADDING", (0, 0), (-1, -1), 3.5),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
]))
story.append(w21_tbl)

story.append(PageBreak())

# ==============================================================================
# PAGE 2: WHAT TO CHANGE, EXPECTED EFFECT, RISKS & NEXT EXPERIMENT
# ==============================================================================
story.append(Paragraph("PAGE 2: ACTION PLAN, EXPECTED IMPACT, RISKS &amp; NEXT EXPERIMENT", title_style))
story.append(Paragraph("Decision Framework for Ads Product, Sales Leadership, Billing Ops &amp; Engineering", sub_style))

story.append(Paragraph("3. Five Concrete Actions to Take Now &amp; Quantified Expected Effects", h2_style))
act_data = [
    ["Action / Policy Change", "Target Problem (Data Proof)", "Expected Quantified Effect"],
    [
        "1. Stop quoting '3x ROAS' as extra sales; re-label partner UI",
        "Sales' 3.11x 24h ROAS (vs. 0.48x causal iROAS) overstates net lift; top 10% advertisers (42 of 411) fund 19.26% of spend and risk churn.",
        "Prevents merchant disputes across 411 advertisers; sets realistic 24h attribution benchmarks (5.22% CVR; ₹184.96 CPO) labeled 'not all extra orders'."
    ],
    [
        "2. Refund erroneous charges & enforce hard daily budget caps",
        "368 pre-campaign-start clicks billed ₹3,561.44; 1,408 campaign-days overran daily caps by ₹69,088.12.",
        "Immediate ₹72,649.56 merchant credit/refund restores partner trust and eliminates 100% of future pacing over-billing."
    ],
    [
        "3. Pilot outcome-linked / new-customer Boost pricing",
        "Repeat buyers generate most 24h attributed orders; Pizza converts best (5.94% CVR) & Ahmedabad leads CTR (5.11%).",
        "Shifts ad spend toward net-new customer acquisition and high-converting cuisines, targeting >1.0x verified incremental ROAS."
    ],
    [
        "4. Deploy automated payment-failure anomaly alerts (+2.5σ)",
        "Kolkata Android 7.4.0 UPI failure hit 64.47% in Week 21 undetected, losing ₹3.21 lakh GMV.",
        "Detects city × app-version × payment spikes within 1 hour, preventing >₹3 lakh/week in preventable checkout losses."
    ],
    [
        "5. Enforce data hygiene & read-only AI guardrails",
        "1,200 duplicate order IDs and 369 legacy city aliases distorted raw reporting.",
        "Canonical dbt star schema + sqlglot-validated AI analyst (/api/ask, 100% eval score) ensures one source of truth."
    ],
]
act_tbl = Table(act_data, colWidths=[50 * mm, 64 * mm, 68 * mm])
act_tbl.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111827")),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTSIZE", (0, 0), (-1, -1), 7.8),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d1d5db")),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f9fafb")]),
    ("TOPPADDING", (0, 0), (-1, -1), 4.5),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
]))
story.append(act_tbl)

story.append(Paragraph("4. Key Risks &amp; Mitigations", h2_style))
story.append(Paragraph(
    "• <b>Short-Term Ad Revenue Dip (Sales Pushback):</b> Replacing '3x ROAS' claims with transparent 'not all extra orders' wording and "
    "refunding ₹72.6k may slow near-term Boost bookings by 10–15% (~₹8–12L/half-year). <i>Mitigation:</i> Pair transparency with hard budget caps "
    "and discounted new-customer acquisition credits so high-LTV advertisers retain budgets.<br/>"
    "• <b>Attribution Window Manipulation:</b> Switching from 1h (0.13x ROAS) to 7d (3.76x ROAS) inflates reported ROAS by 29x without adding a single "
    "real order. <i>Mitigation:</i> Lock 24h last-click as the canonical reporting standard in semantic/metrics.yml.<br/>"
    "• <b>Underpowered City-Level Measurement:</b> With only 9 cities, macro weather/festival noise yields wide CIs ([-0.21x, 1.23x]). "
    "<i>Mitigation:</i> Move immediately to a user/geo randomized holdout test below.",
    body_style,
))

story.append(Paragraph("5. Next Experiment: 4-Week Customer-Level Randomized Holdout ('Ghost Ads')", h2_style))
exp_data = [
    ["Experiment Parameter", "Specification & Statistical Design"],
    ["Randomization Unit & Split", "Customer-level randomized holdout across all 9 cities: 90% Treatment (eligible to see Boost) vs. 10% Control (never shown Boost; organic ranking only)."],
    ["Sample Size & Power", "~34,000+ monthly ad-clicking users (3,400+ in 10% holdout) gives >90% statistical power (α = 0.05) to detect a true +0.25x incremental ROAS lift—eliminating the 9-city cluster bottleneck."],
    ["Duration & Guardrails", "4 full weeks (28 days) to capture repeat ordering; exclude any app-version payment anomalies automatically via the new +2.5σ checkout monitor."],
    ["Primary Success Metric", "True Incremental GMV per User = (Treatment Total GMV/User − Control Total GMV/User) × Treated Users ÷ Total Ad Spend. Decision rule: Scale Boost if lower 95% CI > 1.20x; redesign auction/targeting if < 1.00x."],
]
exp_tbl = Table(exp_data, colWidths=[48 * mm, 134 * mm])
exp_tbl.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#be123c")),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTSIZE", (0, 0), (-1, -1), 7.9),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d1d5db")),
    ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#f9fafb")),
    ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
    ("TOPPADDING", (0, 0), (-1, -1), 4.5),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
]))
story.append(exp_tbl)

doc.build(story)

reader = PdfReader(OUT_PDF)
num_pages = len(reader.pages)
print(f"Generated {OUT_PDF} successfully! Exact page count: {num_pages} pages.")
assert num_pages == 2, f"Expected exactly 2 pages, got {num_pages}!"
