###BillingManager, PDF receipt, Excel export###


"""
billing.py — Smart Parking System
==================================
Handles all billing logic: fee calculation, PDF receipt generation,
daily report generation, and Excel export.

Classes:
    BillingManager — static methods for all billing operations

Usage:
    from billing import BillingManager

    duration_m, fee = BillingManager.calculate_fee(entry_time, exit_time, is_vip=True)
    path = BillingManager.generate_receipt_pdf(plate, floor, slot, ...)
    path = BillingManager.generate_daily_report_pdf(date_str, sessions, summary)
    path = BillingManager.export_to_excel(sessions, summary, weekly_revenue)
"""

from datetime import datetime

from config import (
    BILLING_FEE_PER_HOUR,
    BILLING_VIP_DISCOUNT,
    REPORTLAB_AVAILABLE,
    OPENPYXL_AVAILABLE,
)

# Optional imports — graceful fallback if not installed
if REPORTLAB_AVAILABLE:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    )
    from reportlab.lib.styles import getSampleStyleSheet

if OPENPYXL_AVAILABLE:
    import openpyxl
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment


# ══════════════════════════════════════════════════════════════════════════════
#   BILLING MANAGER
# ══════════════════════════════════════════════════════════════════════════════

class BillingManager:
    """
    Central class for all billing operations.

    All methods are @staticmethod — no instance needed.
    FEE_PER_HOUR and VIP_DISCOUNT are class-level variables so the
    Settings tab can update them at runtime without recreating the object.
    """

    FEE_PER_HOUR: float = BILLING_FEE_PER_HOUR   # EGP per hour
    VIP_DISCOUNT: float = BILLING_VIP_DISCOUNT    # fraction, e.g. 0.20 = 20%

    # ── Fee Calculation ───────────────────────────────────────────────────────

    @staticmethod
    def calculate_fee(
        entry_time_str: str,
        exit_time_str: str | None = None,
        is_vip: bool = False,
    ) -> tuple[int, float]:
        """
        Calculate parking duration and fee.

        Parameters:
            entry_time_str : "YYYY-MM-DD HH:MM:SS"
            exit_time_str  : "YYYY-MM-DD HH:MM:SS" | None -> uses datetime.now()
            is_vip         : apply VIP discount if True

        Returns:
            (duration_minutes: int, fee_egp: float)
        """
        fmt    = "%Y-%m-%d %H:%M:%S"
        entry  = datetime.strptime(entry_time_str, fmt)
        exit_  = datetime.strptime(exit_time_str, fmt) if exit_time_str else datetime.now()

        minutes = max(1, int((exit_ - entry).total_seconds() / 60))
        fee     = (minutes / 60) * BillingManager.FEE_PER_HOUR

        if is_vip:
            fee *= (1 - BillingManager.VIP_DISCOUNT)

        return minutes, round(fee, 2)

    @staticmethod
    def export_company_report_pdf(company_id, sessions):
        """Export a summary of parking usage for a B2B company."""
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
        import os
        
        if not os.path.exists("reports"):
            os.makedirs("reports")
            
        filename = f"reports/Company_{company_id}_Usage.pdf"
        c = canvas.Canvas(filename, pagesize=letter)
        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, 750, f"B2B Usage Report - Company ID: {company_id}")
        c.setFont("Helvetica", 12)
        c.drawString(50, 730, f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        
        y = 700
        c.drawString(50, y, "Plate")
        c.drawString(150, y, "Entry")
        c.drawString(350, y, "Exit")
        c.drawString(500, y, "Fee")
        y -= 20
        
        for s in sessions:
            if y < 50:
                c.showPage()
                y = 750
            c.drawString(50, y, str(s.get('plate', 'N/A')))
            c.drawString(150, y, str(s.get('entry_time', 'N/A')))
            c.drawString(350, y, str(s.get('exit_time', 'N/A')))
            c.drawString(500, y, f"{s.get('fee', 0):.2f}")
            y -= 15
            
        c.save()
        return filename

    # ── PDF Receipt ───────────────────────────────────────────────────────────

    @staticmethod
    def generate_receipt_pdf(
        plate: str,
        floor: int,
        slot: int,
        entry_time: str,
        exit_time: str | None,
        duration_m: int,
        fee: float,
        is_vip: bool,
        output_path: str | None = None,
    ) -> str | None:
        """
        Generate a PDF parking receipt for a single session.

        Parameters:
            plate, floor, slot  : parking location
            entry_time          : "YYYY-MM-DD HH:MM:SS"
            exit_time           : "YYYY-MM-DD HH:MM:SS" | None
            duration_m          : total minutes parked
            fee                 : final fee in EGP
            is_vip              : whether VIP discount was applied
            output_path         : None -> auto-generated filename

        Returns:
            Path string of saved PDF, or None if reportlab not installed.
        """
        if not REPORTLAB_AVAILABLE:
            return None

        if not output_path:
            output_path = f"receipt_{plate}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

        doc    = SimpleDocTemplate(
            output_path, pagesize=A4,
            topMargin=50, bottomMargin=50, leftMargin=60, rightMargin=60,
        )
        styles = getSampleStyleSheet()
        elems  = []

        # ── Header ────────────────────────────────────────────────────────
        elems.append(Paragraph("SMART PARKING SYSTEM", styles["Title"]))
        elems.append(Paragraph("PARKING RECEIPT", styles["Heading2"]))
        elems.append(Spacer(1, 14))

        # ── Receipt table ─────────────────────────────────────────────────
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        vip_str = "YES  (20% discount applied)" if is_vip else "NO"
        hours   = duration_m // 60
        mins    = duration_m % 60

        data = [
            ["Field",        "Details"],
            ["Receipt Date",  now_str],
            ["Plate Number",  plate],
            ["Location",      f"Floor {floor}  -  Slot {slot}"],
            ["Entry Time",    entry_time],
            ["Exit Time",     exit_time or now_str],
            ["Duration",      f"{hours}h {mins}m  ({duration_m} minutes)"],
            ["Rate",          f"{BillingManager.FEE_PER_HOUR} EGP / hour"],
            ["VIP Status",    vip_str],
            ["TOTAL FEE",     f"{fee} EGP"],
        ]

        t = Table(data, colWidths=[160, 310])
        t.setStyle(TableStyle([
            ("BACKGROUND",     (0, 0),  (-1, 0),  colors.HexColor("#1a1d27")),
            ("TEXTCOLOR",      (0, 0),  (-1, 0),  colors.white),
            ("FONTNAME",       (0, 0),  (-1, 0),  "Helvetica-Bold"),
            ("FONTSIZE",       (0, 0),  (-1, 0),  11),
            ("ALIGN",          (0, 0),  (-1, -1), "LEFT"),
            ("ROWBACKGROUNDS", (0, 1),  (-1, -2), [colors.HexColor("#f8f9fa"), colors.white]),
            ("BACKGROUND",     (0, -1), (-1, -1), colors.HexColor("#22c55e")),
            ("TEXTCOLOR",      (0, -1), (-1, -1), colors.white),
            ("FONTNAME",       (0, -1), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE",       (0, -1), (-1, -1), 13),
            ("GRID",           (0, 0),  (-1, -1), 0.5, colors.HexColor("#dee2e6")),
            ("PADDING",        (0, 0),  (-1, -1), 9),
        ]))
        elems.append(t)
        elems.append(Spacer(1, 22))

        # ── Footer ────────────────────────────────────────────────────────
        elems.append(Paragraph("Thank you for using Smart Parking!", styles["Normal"]))
        elems.append(Paragraph("- Computer Engineering Graduation Project -", styles["Normal"]))

        doc.build(elems)
        return output_path

    # ── Daily Report PDF ──────────────────────────────────────────────────────

    @staticmethod
    def generate_daily_report_pdf(
        date_str: str,
        sessions: list,
        summary: dict,
        output_path: str | None = None,
    ) -> str | None:
        """
        Generate a daily PDF report: summary KPIs + full session table.

        Parameters:
            date_str    : "YYYY-MM-DD"
            sessions    : list of sqlite3.Row from db.get_sessions_by_date()
            summary     : dict {entries, exits, avg_duration, revenue}
            output_path : None -> auto-generated filename

        Returns:
            Path string of saved PDF, or None if reportlab not installed.
        """
        if not REPORTLAB_AVAILABLE:
            return None

        if not output_path:
            output_path = f"daily_report_{date_str}.pdf"

        doc    = SimpleDocTemplate(
            output_path, pagesize=A4,
            topMargin=50, bottomMargin=50, leftMargin=50, rightMargin=50,
        )
        styles = getSampleStyleSheet()
        elems  = []

        # ── Header ────────────────────────────────────────────────────────
        elems.append(Paragraph("SMART PARKING - DAILY REPORT", styles["Title"]))
        elems.append(Paragraph(f"Date: {date_str}", styles["Heading3"]))
        elems.append(Spacer(1, 12))

        # ── KPI summary table ─────────────────────────────────────────────
        summary_data = [
            ["Total Entries", "Total Exits", "Avg Duration", "Total Revenue"],
            [
                str(summary["entries"]),
                str(summary["exits"]),
                f"{summary['avg_duration']} min",
                f"{summary['revenue']} EGP",
            ],
        ]
        st = Table(summary_data, colWidths=[118] * 4)
        st.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0),  colors.HexColor("#2563eb")),
            ("TEXTCOLOR",  (0, 0), (-1, 0),  colors.white),
            ("FONTNAME",   (0, 0), (-1, -1), "Helvetica-Bold"),
            ("ALIGN",      (0, 0), (-1, -1), "CENTER"),
            ("FONTSIZE",   (0, 1), (-1,  1), 14),
            ("GRID",       (0, 0), (-1, -1), 0.5, colors.grey),
            ("PADDING",    (0, 0), (-1, -1), 9),
        ]))
        elems.append(st)
        elems.append(Spacer(1, 16))

        # ── Sessions table ────────────────────────────────────────────────
        elems.append(Paragraph("All Sessions", styles["Heading3"]))

        headers = ["Plate", "Floor", "Slot", "Entry", "Exit", "Min", "Fee (EGP)", "VIP"]
        rows    = [headers]

        for s in sessions:
            dur = _calc_duration_str(s["entry_time"], s["exit_time"])
            rows.append([
                s["plate"],
                str(s["floor"]),
                str(s["slot"]),
                s["entry_time"][11:] if s["entry_time"] else "-",
                s["exit_time"][11:]  if s["exit_time"]  else "-",
                dur,
                f"{s['fee']:.2f}"    if s["fee"]        else "-",
                "VIP"                if s["is_vip"]      else "",
            ])

        dt = Table(rows, colWidths=[72, 36, 36, 65, 65, 36, 62, 32])
        dt.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1,  0), colors.HexColor("#1a1d27")),
            ("TEXTCOLOR",     (0, 0), (-1,  0), colors.white),
            ("FONTNAME",      (0, 0), (-1,  0), "Helvetica-Bold"),
            ("FONTSIZE",      (0, 0), (-1, -1), 8),
            ("ROWBACKGROUNDS",(0, 1), (-1, -1), [colors.HexColor("#f0f4ff"), colors.white]),
            ("GRID",          (0, 0), (-1, -1), 0.3, colors.grey),
            ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
            ("PADDING",       (0, 0), (-1, -1), 5),
        ]))
        elems.append(dt)
        elems.append(Spacer(1, 18))
        elems.append(Paragraph(
            f"Report generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            styles["Normal"],
        ))

        doc.build(elems)
        return output_path

    # ── Excel Export ──────────────────────────────────────────────════════════

    @staticmethod
    def export_to_excel(
        sessions: list,
        summary: dict,
        weekly_revenue: dict | None = None,
        output_path: str | None = None,
    ) -> str | None:
        """
        Export to .xlsx with 3 sheets:
            "Sessions"       - all rows with VIP colour highlighting
            "Summary"        - KPI summary for the selected date
            "Weekly Revenue" - last 7 days revenue per day

        Parameters:
            sessions       : list of sqlite3.Row from db.get_sessions_by_date()
            summary        : dict {date, entries, exits, avg_duration, revenue}
            weekly_revenue : {date_str: revenue_float} | None
            output_path    : None -> auto-generated filename

        Returns:
            Path string of saved .xlsx, or None if openpyxl not installed.
        """
        if not OPENPYXL_AVAILABLE:
            return None

        if not output_path:
            output_path = f"parking_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

        wb = openpyxl.Workbook()

        _build_sessions_sheet(wb.active, sessions)
        _build_summary_sheet(wb.create_sheet("Summary"), summary)
        _build_weekly_sheet(wb.create_sheet("Weekly Revenue"), weekly_revenue)

        wb.save(output_path)
        return output_path

    @staticmethod
    def export_customers_pdf(customers: list, output_path: str | None = None) -> str | None:
        """Export customer list to PDF."""
        if not REPORTLAB_AVAILABLE:
            return None
        import os
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet
        
        if not output_path:
            os.makedirs("reports", exist_ok=True)
            output_path = f"reports/customers_list_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        
        doc = SimpleDocTemplate(output_path, pagesize=A4)
        elements = []
        styles = getSampleStyleSheet()
        elements.append(Paragraph("REGISTERED CUSTOMERS LIST", styles['Title']))
        elements.append(Spacer(1, 12))
        
        headers = ["Plate", "Name", "Phone", "Visits", "Points", "VIP"]
        data = [headers]
        for c in customers:
            data.append([
                str(c["plate"]),
                str(c["name"] or "-"),
                str(c["phone"] or "-"),
                str(c["visit_count"]),
                str(c["points"]),
                "YES" if c["is_vip"] else "NO"
            ])
        
        table = Table(data, colWidths=[80, 120, 100, 60, 60, 60])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#2563eb")),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('PADDING', (0,0), (-1,-1), 6),
        ]))
        elements.append(table)
        doc.build(elements)
        return output_path

    @staticmethod
    def export_customers_excel(customers: list, output_path: str | None = None) -> str | None:
        """Export customer list to Excel."""
        if not OPENPYXL_AVAILABLE:
            return None
        import os
        from openpyxl.styles import Font, PatternFill
        if not output_path:
            os.makedirs("reports", exist_ok=True)
            output_path = f"reports/customers_list_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Customers"
        
        headers = ["Plate", "Name", "Phone", "Visit Count", "Points", "Is VIP", "Last Visit"]
        for ci, h in enumerate(headers, 1):
            cell = ws.cell(1, ci, h)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="2563eb")
            
        for ri, c in enumerate(customers, 2):
            ws.cell(ri, 1, c["plate"])
            ws.cell(ri, 2, c["name"])
            ws.cell(ri, 3, c["phone"])
            ws.cell(ri, 4, c["visit_count"])
            ws.cell(ri, 5, c["points"])
            ws.cell(ri, 6, "YES" if c["is_vip"] else "NO")
            ws.cell(ri, 7, c["last_visit"])
            
        wb.save(output_path)
        return output_path


# ══════════════════════════════════════════════════════════════════════════════
#   PRIVATE HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def _calc_duration_str(entry_time: str | None, exit_time: str | None) -> str:
    """
    Return duration as a string in minutes.
    "Inside" if still parked, "-" if entry_time missing.
    """
    if not entry_time:
        return "-"
    if not exit_time:
        return "Inside"
    try:
        fmt  = "%Y-%m-%d %H:%M:%S"
        diff = datetime.strptime(exit_time, fmt) - datetime.strptime(entry_time, fmt)
        return str(int(diff.total_seconds() / 60))
    except Exception:
        return "-"


def _parse_duration_int(entry_time: str | None, exit_time: str | None) -> int | str:
    """
    Return integer minutes for Excel numeric cells.
    Returns "" when data is missing or parsing fails.
    """
    if not entry_time or not exit_time:
        return ""
    try:
        fmt  = "%Y-%m-%d %H:%M:%S"
        diff = datetime.strptime(exit_time, fmt) - datetime.strptime(entry_time, fmt)
        return int(diff.total_seconds() / 60)
    except Exception:
        return ""


def _build_sessions_sheet(ws, sessions: list) -> None:
    """Populate Sheet 1 'Sessions' of the Excel workbook."""
    ws.title = "Sessions"

    hdr_fill = PatternFill("solid", fgColor="1a1d27")
    hdr_font = Font(bold=True, color="FFFFFF")
    vip_fill = PatternFill("solid", fgColor="3a1a3a")
    vip_font = Font(color="c084fc", bold=True)

    headers = ["Plate", "Floor", "Slot", "Entry Time", "Exit Time",
               "Duration (min)", "Fee (EGP)", "VIP"]
    widths  = [14, 8, 8, 22, 22, 16, 12, 6]

    for ci, (h, w) in enumerate(zip(headers, widths), 1):
        cell           = ws.cell(1, ci, h)
        cell.font      = hdr_font
        cell.fill      = hdr_fill
        cell.alignment = Alignment(horizontal="center")
        ws.column_dimensions[cell.column_letter].width = w

    for ri, s in enumerate(sessions, 2):
        duration_m = _parse_duration_int(s["entry_time"], s["exit_time"])
        row_data   = [
            s["plate"],
            s["floor"],
            s["slot"],
            s["entry_time"],
            s["exit_time"] or "Inside",
            duration_m,
            round(s["fee"], 2) if s["fee"] else 0,
            "VIP" if s["is_vip"] else "",
        ]
        is_vip   = bool(s["is_vip"])
        alt_fill = PatternFill("solid", fgColor="f0f4ff") if ri % 2 == 0 else PatternFill()

        for ci, val in enumerate(row_data, 1):
            cell      = ws.cell(ri, ci, val)
            cell.fill = vip_fill if is_vip else alt_fill
            if is_vip:
                cell.font = vip_font


def _build_summary_sheet(ws, summary: dict) -> None:
    """Populate Sheet 2 'Summary' of the Excel workbook."""
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 20

    rows = [
        ("Date",                summary.get("date", datetime.now().strftime("%Y-%m-%d"))),
        ("Total Entries",       summary["entries"]),
        ("Total Exits",         summary["exits"]),
        ("Avg Duration (min)",  summary["avg_duration"]),
        ("Total Revenue (EGP)", summary["revenue"]),
    ]
    for ri, (k, v) in enumerate(rows, 1):
        ws.cell(ri, 1, k).font = Font(bold=True)
        ws.cell(ri, 2, v)


def _build_weekly_sheet(ws, weekly_revenue: dict | None) -> None:
    """Populate Sheet 3 'Weekly Revenue' of the Excel workbook."""
    ws.column_dimensions["A"].width = 16
    ws.column_dimensions["B"].width = 18

    hdr_font = Font(bold=True, color="FFFFFF")
    hdr_fill = PatternFill("solid", fgColor="2563eb")

    for ci, label in enumerate(["Date", "Revenue (EGP)"], 1):
        cell      = ws.cell(1, ci, label)
        cell.font = hdr_font
        cell.fill = hdr_fill

    if weekly_revenue:
        for ri, (day, rev) in enumerate(weekly_revenue.items(), 2):
            ws.cell(ri, 1, day)
            ws.cell(ri, 2, rev)

# ══════════════════════════════════════════════════════════════════════════════
#   NEW EXPORT FUNCTIONS (Features A, B, C)
# ══════════════════════════════════════════════════════════════════════════════

def export_pricing_report_pdf(history: list) -> str:
    """Feature A: Export pricing history to PDF."""
    if not REPORTLAB_AVAILABLE: return ""
    history = [dict(h) for h in history]
    import os
    os.makedirs("reports", exist_ok=True)
    path = f"reports/Pricing_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    
    doc = SimpleDocTemplate(path, pagesize=A4)
    elements = []
    styles = getSampleStyleSheet()
    elements.append(Paragraph("Dynamic Pricing Engine Report", styles['Title']))
    elements.append(Spacer(1, 12))
    
    data = [["Date", "Plate", "Tier", "Multiplier", "Base Fee", "Final Fee"]]
    for row in history:
        data.append([
            str(row.get("logged_at", ""))[:16],
            str(row.get("plate", "")),
            str(row.get("tier", "")).upper(),
            f"{row.get('multiplier', 1.0)}x",
            f"{row.get('base_fee', 0):.2f}",
            f"{row.get('final_fee', 0):.2f}"
        ])
    
    table = Table(data, colWidths=[100, 80, 80, 80, 80, 80])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#2563eb")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0,0), (-1,0), 12),
        ('BACKGROUND', (0,1), (-1,-1), colors.HexColor("#f8fafc")),
        ('GRID', (0,0), (-1,-1), 1, colors.HexColor("#cbd5e1")),
    ]))
    elements.append(table)
    doc.build(elements)
    return path


def export_pricing_report_excel(history: list) -> str:
    """Feature A: Export pricing history to Excel."""
    if not OPENPYXL_AVAILABLE: return ""
    history = [dict(h) for h in history]
    import os
    os.makedirs("reports", exist_ok=True)
    path = f"reports/Pricing_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    
    wb = Workbook()
    ws = wb.active
    ws.title = "Pricing History"
    
    headers = ["Date", "Plate", "Entry", "Exit", "Tier", "Multiplier", "Base Fee", "Final Fee", "Discounts"]
    for ci, h in enumerate(headers, 1):
        cell = ws.cell(1, ci, h)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="2563eb")
        
    for ri, row in enumerate(history, 2):
        ws.cell(ri, 1, str(row.get("logged_at", "")))
        ws.cell(ri, 2, str(row.get("plate", "")))
        ws.cell(ri, 3, str(row.get("entry_time", "")))
        ws.cell(ri, 4, str(row.get("exit_time", "")))
        ws.cell(ri, 5, str(row.get("tier", "")).upper())
        ws.cell(ri, 6, row.get("multiplier", 1.0))
        ws.cell(ri, 7, row.get("base_fee", 0.0))
        ws.cell(ri, 8, row.get("final_fee", 0.0))
        ws.cell(ri, 9, str(row.get("discounts", "")))
        
    wb.save(path)
    return path


def generate_booking_confirmation_pdf(plate: str, floor: int, slot: int, arrive: str, depart: str) -> str:
    """Feature C: Generate PDF confirmation for bookings."""
    if not REPORTLAB_AVAILABLE: return ""
    import os
    os.makedirs("receipts", exist_ok=True)
    path = f"receipts/Booking_{plate}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    
    doc = SimpleDocTemplate(path, pagesize=A4)
    elements = []
    styles = getSampleStyleSheet()
    
    elements.append(Paragraph("Smart Parking - Booking Confirmation", styles['Title']))
    elements.append(Spacer(1, 20))
    
    data = [
        ["Plate Number:", plate],
        ["Assigned Slot:", f"Floor {floor}, Slot {slot}"],
        ["Arrival Time:", arrive],
        ["Departure Time:", depart],
        ["Status:", "CONFIRMED"],
        ["Generated:", datetime.now().strftime("%Y-%m-%d %H:%M:%S")]
    ]
    
    table = Table(data, colWidths=[150, 250])
    table.setStyle(TableStyle([
        ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('PADDING', (0,0), (-1,-1), 10),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    ]))
    elements.append(table)
    doc.build(elements)
    return path


def generate_db_history_excel(history: list) -> str:
    """Feature B: Export DB history to Excel."""
    if not OPENPYXL_AVAILABLE: return ""
    history = [dict(h) for h in history]
    import os
    os.makedirs("reports", exist_ok=True)
    path = f"reports/DB_History_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    
    wb = Workbook()
    ws = wb.active
    ws.title = "Database History"
    
    headers = ["ID", "Plate", "Floor", "Slot", "Entry Time", "Exit Time", "Fee", "VIP"]
    for ci, h in enumerate(headers, 1):
        cell = ws.cell(1, ci, h)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="2563eb")
        
    for ri, row in enumerate(history, 2):
        ws.cell(ri, 1, row.get("id", "") or row.get("rowid", ""))
        ws.cell(ri, 2, row.get("plate", ""))
        ws.cell(ri, 3, row.get("floor", ""))
        ws.cell(ri, 4, row.get("slot", ""))
        ws.cell(ri, 5, row.get("entry_time", ""))
        ws.cell(ri, 6, row.get("exit_time", ""))
        ws.cell(ri, 7, row.get("fee", 0.0))
        ws.cell(ri, 8, "Yes" if row.get("is_vip") else "No")
        
    wb.save(path)
    return path


def generate_weekly_report_pdf(sessions: list, summary: dict, date_range: str, bookings: list = None, company_usage: list = None) -> str:
    """Feature: Generate Weekly Parking Report PDF."""
    if not REPORTLAB_AVAILABLE: return ""
    sessions = [dict(s) for s in sessions]
    import os
    from reportlab.graphics.shapes import Drawing
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from collections import defaultdict
    
    os.makedirs("reports", exist_ok=True)
    path = f"reports/Weekly_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    
    doc = SimpleDocTemplate(path, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
    elements = []
    styles = getSampleStyleSheet()
    
    # Cover
    elements.append(Paragraph(f"Weekly Parking Report — {date_range}", styles['Title']))
    elements.append(Spacer(1, 20))
    
    # KPI summary table
    kpi_data = [
        ["Total Entries", "Total Exits", "Revenue", "Avg Duration"],
        [str(summary.get("entries", 0)), str(summary.get("exits", 0)), f"{summary.get('revenue', 0)} EGP", f"{summary.get('avg_duration', 0)} min"]
    ]
    t_kpi = Table(kpi_data, colWidths=[120, 120, 120, 120])
    t_kpi.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#3b82f6")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('GRID', (0,0), (-1,-1), 1, colors.HexColor("#e2e8f0")),
        ('PADDING', (0,0), (-1,-1), 10),
    ]))
    elements.append(t_kpi)
    elements.append(Spacer(1, 20))
    
    # Online Bookings Section
    if bookings:
        elements.append(Paragraph("Online Bookings Summary", styles['Heading2']))
        b_data = [["Plate", "Arrive", "Depart", "Slot", "Status"]]
        for b in bookings[:10]: # Top 10 latest
            b_data.append([
                b.get("plate", ""),
                b.get("arrive_time", "")[11:],
                b.get("depart_time", "")[11:],
                f"F{b.get('floor')}S{b.get('slot')}",
                "Confirmed" if b.get("confirmed") else "Pending"
            ])
        t_b = Table(b_data, colWidths=[100, 100, 100, 100, 80])
        t_b.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0f172a")),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ]))
        elements.append(t_b)
        elements.append(Spacer(1, 20))

    # Company / B2B Section
    if company_usage:
        elements.append(Paragraph("Corporate (B2B) Activity", styles['Heading2']))
        c_data = [["Company Name", "Plates Active", "Sessions", "Contract Price"]]
        for c in company_usage:
            c_data.append([
                c.get("name", ""),
                str(c.get("active_plates", 0)),
                str(c.get("total_sessions", 0)),
                f"{c.get('price_per_month', 0):.2f} EGP"
            ])
        t_c = Table(c_data, colWidths=[150, 100, 100, 130])
        t_c.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#065f46")),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ]))
        elements.append(t_c)
        elements.append(Spacer(1, 20))
    
    # Daily breakdown & Revenue Chart Prep
    daily_rev = defaultdict(float)
    daily_count = defaultdict(int)
    for s in sessions:
        if s.get("entry_time"):
            day = s["entry_time"][:10]
            daily_count[day] += 1
            if s.get("fee"): daily_rev[day] += s["fee"]
            
    days_sorted = sorted(daily_rev.keys())
    
    # Daily breakdown table
    elements.append(Paragraph("Daily Breakdown (Entries)", styles['Heading2']))
    db_data = [["Date", "Sessions", "Revenue (EGP)"]]
    for d in days_sorted:
        db_data.append([d, str(daily_count[d]), f"{daily_rev[d]:.2f}"])
        
    t_db = Table(db_data, colWidths=[150, 100, 150])
    t_db.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1e293b")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    ]))
    elements.append(t_db)
    elements.append(Spacer(1, 20))
    
    # Revenue Chart
    if days_sorted:
        elements.append(Paragraph("Revenue Trend", styles['Heading2']))
        d = Drawing(400, 200)
        bc = VerticalBarChart()
        bc.x = 50
        bc.y = 50
        bc.height = 125
        bc.width = 300
        bc.data = [[daily_rev[day] for day in days_sorted]]
        bc.categoryAxis.categoryNames = [day[-5:] for day in days_sorted]
        bc.valueAxis.valueMin = 0
        bc.bars[0].fillColor = colors.HexColor("#3b82f6")
        d.add(bc)
        elements.append(d)
        elements.append(Spacer(1, 20))
        
    # Footer
    elements.append(Paragraph(f"Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - Smart Parking Management System", styles['Normal']))
    
    doc.build(elements)
    return path


def generate_monthly_report_pdf(sessions: list, summary: dict, month_str: str, bookings: list = None, company_usage: list = None) -> str:
    """Feature: Generate Monthly Parking Report PDF."""
    if not REPORTLAB_AVAILABLE: return ""
    sessions = [dict(s) for s in sessions]
    import os
    from collections import defaultdict
    
    os.makedirs("reports", exist_ok=True)
    path = f"reports/Monthly_Report_{month_str.replace('/', '_')}_{datetime.now().strftime('%H%M%S')}.pdf"
    
    doc = SimpleDocTemplate(path, pagesize=A4, rightMargin=40, leftMargin=40)
    elements = []
    styles = getSampleStyleSheet()
    
    # Cover
    elements.append(Paragraph(f"Monthly Parking Report — {month_str}", styles['Title']))
    elements.append(Spacer(1, 20))
    
    # Exec summary
    exec_data = [
        ["Total Revenue", "Total Sessions", "Avg Daily Revenue"],
        [f"{summary.get('revenue', 0):.2f} EGP", str(summary.get('entries', 0)), f"{summary.get('revenue', 0)/30:.2f} EGP"]
    ]
    t_exec = Table(exec_data, colWidths=[150, 150, 150])
    t_exec.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#10b981")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('GRID', (0,0), (-1,-1), 1, colors.HexColor("#e2e8f0")),
        ('PADDING', (0,0), (-1,-1), 10),
    ]))
    elements.append(t_exec)
    elements.append(Spacer(1, 20))
    
    if bookings:
        elements.append(Paragraph("Online Bookings Overview", styles['Heading2']))
        elements.append(Paragraph(f"Total Bookings this Month: {len(bookings)}", styles['Normal']))
        elements.append(Spacer(1, 10))

    if company_usage:
        elements.append(Paragraph("Corporate (B2B) Activity", styles['Heading2']))
        c_data = [["Company Name", "Plates", "Sessions"]]
        for c in company_usage:
            c_data.append([c.get('name', ''), str(c.get('active_plates', 0)), str(c.get('total_sessions', 0))])
        t_c = Table(c_data, colWidths=[200, 100, 100])
        t_c.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#065f46")),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ]))
        elements.append(t_c)
        elements.append(Spacer(1, 20))
    
    # Heatmap Summary (Top 5 slots)
    slot_counts = defaultdict(int)
    for s in sessions:
        slot_counts[f"F{s.get('floor', 0)} S{s.get('slot', 0)}"] += 1
    top_slots = sorted(slot_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    
    elements.append(Paragraph("Most Used Slots (Top 5)", styles['Heading2']))
    ts_data = [["Slot", "Visits"]]
    for sl, c in top_slots:
        ts_data.append([sl, str(c)])
        
    t_ts = Table(ts_data, colWidths=[200, 100])
    t_ts.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1e293b")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    ]))
    elements.append(t_ts)
    elements.append(Spacer(1, 20))
    
    # Footer
    elements.append(Paragraph(f"Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - Digital Signature Placeholder", styles['Normal']))
    
    doc.build(elements)
    return path


def generate_b2b_invoice_pdf(company: dict, usage: list, invoice: dict) -> str:
    """Feature: Generate B2B Invoice PDF."""
    if not REPORTLAB_AVAILABLE: return ""
    company = dict(company)
    usage = [dict(u) for u in usage]
    invoice = dict(invoice)
    import os
    os.makedirs("reports", exist_ok=True)
    safe_name = "".join([c for c in company.get('name', 'B2B') if c.isalnum()]).strip()
    path = f"reports/Invoice_{safe_name}_{invoice.get('period_start', 'start')}.pdf"
    
    doc = SimpleDocTemplate(path, pagesize=A4, rightMargin=40, leftMargin=40)
    elements = []
    styles = getSampleStyleSheet()
    
    # Header
    elements.append(Paragraph("SMART PARKING - TAX INVOICE", styles['Title']))
    elements.append(Spacer(1, 20))
    
    # Billed To
    elements.append(Paragraph(f"<b>Billed To:</b> {company.get('name', '')}", styles['Normal']))
    elements.append(Paragraph(f"<b>Contact:</b> {company.get('contact_name', '')} ({company.get('contact_phone', '')})", styles['Normal']))
    elements.append(Paragraph(f"<b>Invoice Period:</b> {invoice.get('period_start', '')} to {invoice.get('period_end', '')}", styles['Normal']))
    elements.append(Spacer(1, 20))
    
    # Usage Table
    usage_data = [["Plate", "Employee", "Sessions", "Amount (EGP)"]]
    for u in usage:
        usage_data.append([
            u.get("plate", ""),
            u.get("employee_name", ""),
            str(u.get("sessions", 0)),
            f"{u.get('amount', 0):.2f}"
        ])
        
    t_usage = Table(usage_data, colWidths=[100, 150, 80, 100])
    t_usage.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1e293b")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    ]))
    elements.append(t_usage)
    elements.append(Spacer(1, 20))
    
    # Totals
    subtotal = invoice.get("amount_egp", 0) / 1.14
    vat = invoice.get("amount_egp", 0) - subtotal
    total = invoice.get("amount_egp", 0)
    
    totals_data = [
        ["Subtotal", f"{subtotal:.2f} EGP"],
        ["VAT (14%)", f"{vat:.2f} EGP"],
        ["TOTAL DUE", f"{total:.2f} EGP"]
    ]
    t_totals = Table(totals_data, colWidths=[330, 100])
    t_totals.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'RIGHT'),
        ('FONTNAME', (0,-1), (-1,-1), 'Helvetica-Bold'),
        ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor("#e2e8f0")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ('PADDING', (0,0), (-1,-1), 8),
    ]))
    elements.append(t_totals)
    elements.append(Spacer(1, 30))
    
    # Payment Instructions
    elements.append(Paragraph("<b>Payment Instructions:</b>", styles['Heading3']))
    elements.append(Paragraph("Please pay via bank transfer to Account: 1234567890 (Smart Parking LLC)", styles['Normal']))
    elements.append(Paragraph("Or use Fawry Reference on your dashboard.", styles['Normal']))
    
    doc.build(elements)
    return path

# ── Top-level functions for B2B Tab compatibility ───────────────────────────

def export_company_report_pdf(company, sessions):
    """Exposes BillingManager method as a top-level function."""
    cid = company.get('id', 'N/A') if isinstance(company, dict) else 'N/A'
    return BillingManager.export_company_report_pdf(cid, sessions)

def generate_b2b_invoice_pdf(company, usage, invoice_data):
    """Generate a B2B monthly invoice PDF."""
    if not REPORTLAB_AVAILABLE:
        return None
        
    import os
    if not os.path.exists("reports"):
        os.makedirs("reports")
        
    cname = company.get('name', 'Company').replace(" ", "_") if isinstance(company, dict) else "Company"
    path = f"reports/Invoice_{cname}_{datetime.now().strftime('%Y-%m')}.pdf"
    
    doc = SimpleDocTemplate(path, pagesize=A4)
    styles = getSampleStyleSheet()
    elems = []
    
    elems.append(Paragraph(f"B2B MONTHLY INVOICE", styles["Title"]))
    elems.append(Paragraph(f"Company: {company.get('name') if isinstance(company, dict) else 'Unknown'}", styles["Heading2"]))
    elems.append(Paragraph(f"Period: {invoice_data.get('start_date')} to {invoice_data.get('end_date')}", styles["Normal"]))
    elems.append(Spacer(1, 12))
    
    data = [
        ["Metric", "Value"],
        ["Base Monthly Price", f"{invoice_data.get('base_price', 0):.2f} EGP"],
        ["Reserved Slots", str(invoice_data.get('slots', 0))],
        ["Extra Usage Fees", f"{invoice_data.get('extra_fees', 0):.2f} EGP"],
        ["TOTAL DUE", f"{invoice_data.get('total_due', 0):.2f} EGP"]
    ]
    
    t = Table(data, colWidths=[200, 200])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('FONTSIZE', (0,-1), (-1,-1), 14),
    ]))
    elems.append(t)
    
    doc.build(elems)
    return path
