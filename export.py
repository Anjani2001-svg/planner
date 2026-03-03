from openpyxl import Workbook
from openpyxl.utils import get_column_letter

def build_roster_workbook(day_date, sites, tech_status, tech_names):
    wb = Workbook()
    ws = wb.active
    ws.title = "Deployment Roster"

    ws["A1"] = f"DAILY DEPLOYMENT ROSTER - {day_date.strftime('%d %B %Y')}"
    ws["A1"].font = ws["A1"].font.copy(bold=True)

    header_row = 3
    ws.cell(row=header_row, column=1, value="CATEGORY")

    for i, s in enumerate(sites, start=2):
        ws.cell(row=header_row, column=i, value=f"SITE: {s['name']}")

    leave_col = 2 + len(sites)
    off_col = 3 + len(sites)
    ws.cell(row=header_row, column=leave_col, value="LEAVE STAFF")
    ws.cell(row=header_row, column=off_col, value="DAY OFF STAFF")

    ws.cell(row=header_row + 1, column=1, value="JOB TYPE")
    for i, s in enumerate(sites, start=2):
        ws.cell(row=header_row + 1, column=i, value=s.get("jobDesc") or "AC Maintenance")
    ws.cell(row=header_row + 1, column=leave_col, value="N/A")
    ws.cell(row=header_row + 1, column=off_col, value="N/A")

    leave_staff = [tid for tid, st in tech_status.items() if st == "Leave"]
    off_staff = [tid for tid, st in tech_status.items() if st == "Day Off"]
    max_assign = max((len(s.get("assignments", [])) for s in sites), default=0)
    rows = max(max_assign, len(leave_staff), len(off_staff), 1)

    start_row = header_row + 2
    for r in range(rows):
        ws.cell(row=start_row + r, column=1, value="STAFF")

        for c, s in enumerate(sites, start=2):
            assigns = s.get("assignments", [])
            tid = assigns[r] if r < len(assigns) else None
            if tid:
                name = tech_names.get(int(tid), f"Technician {tid}")
                if r == 0:
                    name = f"[IC] {name}"
                ws.cell(row=start_row + r, column=c, value=name)

        if r < len(leave_staff):
            ws.cell(row=start_row + r, column=leave_col, value=tech_names.get(int(leave_staff[r]), f"Technician {leave_staff[r]}"))
        if r < len(off_staff):
            ws.cell(row=start_row + r, column=off_col, value=tech_names.get(int(off_staff[r]), f"Technician {off_staff[r]}"))

    for col in range(1, off_col + 1):
        ws.column_dimensions[get_column_letter(col)].width = 24

    return wb