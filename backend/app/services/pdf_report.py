"""Automated Monthly PDF Report Generator using ReportLab with native vector charts."""

from __future__ import annotations

import io
from datetime import date, datetime
from typing import Any

from reportlab.graphics.charts.barcharts import HorizontalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


FOREST = colors.HexColor("#193B32")
IVORY = colors.HexColor("#F5F2EA")
SAGE = colors.HexColor("#A8B5A0")
TERRACOTTA = colors.HexColor("#C56B4E")
CHARCOAL = colors.HexColor("#292D29")
SECONDARY = colors.HexColor("#EAE7DE")
BORDER = colors.HexColor("#DEDCD3")
SUCCESS = colors.HexColor("#527C5A")
DANGER = colors.HexColor("#B94D45")


def _fmt_inr(value: float | None) -> str:
    if value is None:
        return "Insufficient Data"
    return f"INR {value:,.2f}"


def generate_monthly_pdf_report(
    user_name: str,
    month_label: str,
    analytics: dict[str, Any],
    anomalies: list[dict[str, Any]],
    recurring: list[dict[str, Any]],
    recommendations: list[str],
    is_demo: bool = False,
) -> bytes:
    """Build a professionally formatted multi-section PDF financial report."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"UPI Spend Copilot - {month_label} Financial Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleStyle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=19,
        textColor=FOREST,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "SubtitleStyle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=colors.HexColor("#5A605A"),
        spaceAfter=14,
    )
    h2_style = ParagraphStyle(
        "H2Style",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        textColor=FOREST,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyStyle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13.5,
        textColor=CHARCOAL,
        spaceAfter=4,
    )

    story: list[Any] = []
    badge = " [SAMPLE DEMO DATASET]" if is_demo else ""
    story.append(Paragraph(f"UPI Spend Copilot — Monthly Financial Report{badge}", title_style))
    story.append(
        Paragraph(
            f"Prepared for <b>{user_name or 'Account Holder'}</b> &nbsp;|&nbsp; Period: <b>{month_label}</b> &nbsp;|&nbsp; Generated: {datetime.now().strftime('%d %b %Y %H:%M')}",
            subtitle_style,
        )
    )

    # 1. Executive Summary Table
    summary = analytics.get("summary", {})
    kpi_data = [
        ["Total Income", "Total Expenses", "Estimated Net Savings", "Transactions"],
        [
            _fmt_inr(summary.get("total_income", 0.0)),
            _fmt_inr(summary.get("total_expenses", 0.0)),
            _fmt_inr(summary.get("savings_estimate")),
            str(summary.get("transaction_count", 0)),
        ],
    ]
    kpi_table = Table(kpi_data, colWidths=[43 * mm, 43 * mm, 52 * mm, 36 * mm])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), FOREST),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("BACKGROUND", (0, 1), (-1, 1), IVORY),
                ("TEXTCOLOR", (0, 1), (-1, 1), CHARCOAL),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 1), (-1, 1), 10.5),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(kpi_table)
    story.append(Spacer(1, 8))

    # 2. Category Breakdown Chart & Table
    cat_expenses = analytics.get("charts", {}).get("category_expenses", [])
    story.append(Paragraph("Category-Wise Expense Breakdown", h2_style))
    if cat_expenses:
        top_cats = cat_expenses[:7]
        drawing = Drawing(470, max(120, len(top_cats) * 24 + 30))
        chart = HorizontalBarChart()
        chart.x = 120
        chart.y = 20
        chart.height = max(85, len(top_cats) * 20)
        chart.width = 320
        chart.data = [[c["amount"] for c in reversed(top_cats)]]
        chart.categoryAxis.categoryNames = [c["category"] for c in reversed(top_cats)]
        chart.categoryAxis.labels.fontSize = 8
        chart.valueAxis.valueMin = 0
        chart.valueAxis.labels.fontSize = 8
        chart.bars[0].fillColor = FOREST
        drawing.add(chart)
        drawing.add(String(120, max(110, len(top_cats) * 24 + 18), "Top Spending Categories (INR)", fontSize=8.5, fillColor=CHARCOAL))
        story.append(drawing)

        cat_rows = [["Category", "Transactions", "Amount (INR)", "Share %"]]
        for c in cat_expenses:
            cat_rows.append([c["category"], str(c["count"]), f"{c['amount']:,.2f}", f"{c['share_pct']:.1f}%"])
        cat_table = Table(cat_rows, colWidths=[64 * mm, 32 * mm, 46 * mm, 32 * mm])
        cat_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                    ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                    ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(cat_table)
    else:
        story.append(Paragraph("No debit transactions recorded for this period.", body_style))

    # 3. Monthly Trends Comparison
    trends = analytics.get("charts", {}).get("monthly_trends", [])
    if trends:
        story.append(Paragraph("Monthly Income vs Expenses Comparison", h2_style))
        t_rows = [["Month", "Income (INR)", "Expenses (INR)", "Net Savings (INR)"]]
        for tr in trends:
            t_rows.append([tr["month"], f"{tr['income']:,.2f}", f"{tr['expenses']:,.2f}", f"{tr['savings']:,.2f}"])
        t_table = Table(t_rows, colWidths=[38 * mm, 45 * mm, 45 * mm, 46 * mm])
        t_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                    ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                    ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(t_table)

    # 4. Budget Utilization
    budgets = analytics.get("charts", {}).get("budget_utilization", [])
    story.append(Paragraph("Budget Utilization", h2_style))
    if budgets:
        b_rows = [["Category", "Budget Limit", "Spent", "Utilization", "Status"]]
        for b in budgets:
            b_rows.append(
                [
                    b["category"],
                    f"INR {b['monthly_limit']:,.0f}",
                    f"INR {b['spent']:,.0f}",
                    f"{b['utilization_pct']:.1f}%",
                    b["status"].upper(),
                ]
            )
        b_table = Table(b_rows, colWidths=[46 * mm, 35 * mm, 35 * mm, 29 * mm, 29 * mm])
        b_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ALIGN", (1, 0), (3, -1), "RIGHT"),
                    ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                    ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(b_table)
    else:
        story.append(Paragraph("No monthly category budgets configured.", body_style))

    # 5. Recurring Payments
    active_rec = [r for r in recurring if r.get("status") != "dismissed"]
    story.append(Paragraph("Detected & Confirmed Recurring Payments", h2_style))
    if active_rec:
        r_rows = [["Merchant", "Frequency", "Expected Amount", "Est. Next Date (Prediction)", "Status"]]
        for r in active_rec[:10]:
            r_rows.append(
                [
                    r["merchant"],
                    r["frequency"].title(),
                    f"INR {float(r['expected_amount']):,.0f}",
                    r["estimated_next_date"],
                    r["status"].title(),
                ]
            )
        r_table = Table(r_rows, colWidths=[42 * mm, 26 * mm, 35 * mm, 45 * mm, 26 * mm])
        r_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                    ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(r_table)
    else:
        story.append(Paragraph("No active recurring payments detected yet.", body_style))

    # 6. Unusual Spending & Insights
    story.append(Paragraph("Key Insights & Unusual Spending Observations", h2_style))
    for ins in analytics.get("insights", []):
        story.append(Paragraph(f"• <b>{ins['title']}:</b> {ins['summary']}", body_style))
    for anom in anomalies[:5]:
        story.append(Paragraph(f"• <b>[{anom['severity'].upper()}] {anom['title']}:</b> {anom['reason']}", body_style))
    if not analytics.get("insights") and not anomalies:
        story.append(Paragraph("No unusual spending patterns flagged in this period.", body_style))

    # 7. Personalised Recommendations
    story.append(Paragraph("Personalised Recommendations", h2_style))
    for rec in recommendations:
        story.append(Paragraph(f"• {rec}", body_style))

    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "<i>Disclaimer: Generated by UPI Spend Copilot for personal expense visibility. Estimates and projected dates are statistical indicators, not regulated financial advice.</i>",
            subtitle_style,
        )
    )

    doc.build(story)
    return buffer.getvalue()
