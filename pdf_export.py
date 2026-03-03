from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from datetime import date as date_type
import io

def build_official_roster_pdf(day: date_type, payload: dict, tech_names: dict[int, str]) -> bytes:
    """
    payload: {"sites":[{"name","jobDesc","assignments":[tid..]}], "techStatus":{tid:"Leave"/...}}
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=12*mm,
        rightMargin=12*mm,
        topMargin=10*mm,
        bottomMargin=10*mm,
        title="Daily Deployment Roster"
    )

    styles = getSampleStyleSheet()
    title = Paragraph("<b>DAILY DEPLOYMENT ROSTER</b>", styles["Title"])
    subtitle = Paragraph(f"<b>{day.strftime('%A %d %B %Y').upper()}</b>", styles["Heading2"])

    sites = payload.get("sites", []) or []
    tech_status = payload.get("techStatus", {}) or {}

    leave_list = [tid for tid, st in tech_status.items() if st == "Leave"]
    off_list = [tid for tid, st in tech_status.items() if st == "Day Off"]

    # Build table columns
    columns = []
    for s in sites:
        columns.append(f"{s['name']}\n({s.get('jobDesc') or 'AC Maintenance'})")
    columns += ["LEAVE STAFF", "DAY OFF STAFF"]

    # Determine rows needed
    max_assign = max((len(s.get("assignments") or []) for s in sites), default=0)
    rows = max(max_assign, len(leave_list), len(off_list), 1)

    data = []
    data.append(columns)

    for r in range(rows):
        row = []
        # site assignments
        for s in sites:
            assigns = s.get("assignments") or []
            tid = assigns[r] if r < len(assigns) else None
            if tid:
                name = tech_names.get(int(tid), f"Technician {tid}")
                if r == 0:
                    name = f"IC: {name}"
                row.append(name)
            else:
                row.append("")
        # leave/off
        row.append(tech_names.get(int(leave_list[r]), f"Technician {leave_list[r]}") if r < len(leave_list) else "")
        row.append(tech_names.get(int(off_list[r]), f"Technician {off_list[r]}") if r < len(off_list) else "")
        data.append(row)

    table = Table(data, repeatRows=1)

    table_style = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.black),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),

        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),

        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),

        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.lightgrey]),
    ])

    # Slight highlight for the first assignment row (IC row)
    if rows >= 1:
        table_style.add("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#D7F3FF"))

    table.setStyle(table_style)

    footer = Paragraph("<b>Authorised By:</b> _______________________", styles["Normal"])

    story = [
        title,
        subtitle,
        Spacer(1, 8),
        table,
        Spacer(1, 12),
        footer
    ]

    doc.build(story)
    return buf.getvalue()