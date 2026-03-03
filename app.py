import streamlit as st
import pandas as pd
from datetime import date
import io

from db import engine, SessionLocal
from crud import (
    init_db, ensure_default_techs, list_techs, update_tech_name,
    get_day_payload, save_day_payload, delete_site, monthly_counts
)
from export import build_roster_workbook
from pdf_export import build_official_roster_pdf
from auth import require_login, logout_button, guard_admin, is_admin

st.set_page_config(page_title="AC Service Planner", layout="wide")

# --------- Auth ----------
require_login()
logout_button()

# --------- DB init ----------
init_db(engine)

db = SessionLocal()
try:
    ensure_default_techs(db)

    # Tech data
    techs = list_techs(db)
    tech_names = {t.id: t.name for t in techs}
    technicians = list(range(1, 31))

    st.title("AC Service Planner")

    day = st.date_input("Select day", value=date.today())
    payload = get_day_payload(db, day)
    payload.setdefault("sites", [])
    payload.setdefault("techStatus", {})

    tab1, tab2, tab3 = st.tabs(["Planning", "Monthly Tracker", "Team"])

    # ---------- Helpers ----------
    def recompute_availability():
        assigned_ids = []
        for s in payload["sites"]:
            assigned_ids.extend(s.get("assignments") or [])
        available = [
            t for t in technicians
            if payload["techStatus"].get(t, "Normal") == "Normal" and t not in assigned_ids
        ]
        return assigned_ids, available

    def apply_leave_off_rule():
        blocked = {tid for tid, stt in payload["techStatus"].items() if stt != "Normal"}
        for s in payload["sites"]:
            s["assignments"] = [t for t in (s.get("assignments") or []) if t not in blocked]

    # ---------- PLANNING ----------
    with tab1:
        left, right = st.columns([1, 2])

        with left:
            st.subheader("Technicians")
            st.caption("Viewer: view only. Admin: can edit statuses/assignments.")

            for tid in technicians:
                current_status = payload["techStatus"].get(tid, "Normal")
                c1, c2 = st.columns([3, 2])
                with c1:
                    st.write(f"**{tid}. {tech_names.get(tid, f'Technician {tid}')}**")
                with c2:
                    disabled = not is_admin()
                    new_status = st.selectbox(
                        "Status",
                        ["Normal", "Leave", "Day Off"],
                        index=["Normal", "Leave", "Day Off"].index(current_status),
                        key=f"status_{day.isoformat()}_{tid}",
                        label_visibility="collapsed",
                        disabled=disabled
                    )
                    if is_admin() and new_status != current_status:
                        payload["techStatus"][tid] = new_status

            apply_leave_off_rule()

        with right:
            st.subheader("Sites")

            cA, cB = st.columns([2, 2])
            with cA:
                new_site_name = st.text_input("Site Name (e.g., MC Mall)", disabled=not is_admin())
            with cB:
                new_job_desc = st.text_input("Job Type", value="AC Maintenance", disabled=not is_admin())

            if st.button("Add Site", disabled=not is_admin()):
                guard_admin("Adding sites")
                if new_site_name.strip():
                    payload["sites"].append({
                        "id": None,
                        "name": new_site_name.strip(),
                        "jobDesc": (new_job_desc.strip() or "AC Maintenance"),
                        "assignments": []
                    })
                    st.rerun()

            st.divider()

            _, available = recompute_availability()

            for idx, site in enumerate(payload["sites"]):
                st.markdown(f"### 📍 {site['name']}")
                st.caption(site.get("jobDesc") or "AC Maintenance")

                assigns = site.get("assignments") or []
                if assigns:
                    for i, tid in enumerate(assigns):
                        label = f"⭐ IC: {tech_names.get(tid, f'Technician {tid}')}" if i == 0 else f"• {tech_names.get(tid, f'Technician {tid}')}"
                        c1, c2 = st.columns([6, 1])
                        with c1:
                            st.write(label)
                        with c2:
                            if st.button("✖", key=f"unassign_{day.isoformat()}_{idx}_{tid}", disabled=not is_admin()):
                                guard_admin("Unassigning technicians")
                                site["assignments"] = [x for x in assigns if x != tid]
                                st.rerun()
                else:
                    st.info("No staff assigned")

                pick = st.selectbox(
                    "Assign staff",
                    [""] + available,
                    key=f"assign_pick_{day.isoformat()}_{idx}",
                    format_func=lambda x: "" if x == "" else tech_names.get(x, f"Technician {x}"),
                    disabled=not is_admin()
                )

                if st.button("Assign", key=f"assign_btn_{day.isoformat()}_{idx}", disabled=not is_admin()):
                    guard_admin("Assigning technicians")
                    if pick != "":
                        # remove from other sites
                        for s2 in payload["sites"]:
                            s2["assignments"] = [x for x in (s2.get("assignments") or []) if x != pick]
                        site["assignments"] = (site.get("assignments") or []) + [pick]
                        st.rerun()

                if st.button("🗑 Remove site", key=f"remove_site_{day.isoformat()}_{idx}", disabled=not is_admin()):
                    guard_admin("Removing sites")
                    if site.get("id"):
                        delete_site(db, int(site["id"]))
                    payload["sites"].pop(idx)
                    st.rerun()

                st.divider()

            # Save / Export buttons
            c1, c2, c3, c4 = st.columns([1, 1, 1.3, 1.7])

            with c1:
                if st.button("💾 Save Day", disabled=not is_admin()):
                    guard_admin("Saving schedules")
                    save_day_payload(db, day, payload)
                    st.success("Saved!")

            with c2:
                if st.button("🔄 Reload"):
                    st.rerun()

            with c3:
                wb = build_roster_workbook(day, payload["sites"], payload["techStatus"], tech_names)
                buf = io.BytesIO()
                wb.save(buf)
                buf.seek(0)
                st.download_button(
                    "📥 Excel (.xlsx)",
                    data=buf.getvalue(),
                    file_name=f"Deployment_Roster_{day.isoformat()}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )

            with c4:
                pdf_bytes = build_official_roster_pdf(day, payload, tech_names)
                st.download_button(
                    "🧾 Official Roster (PDF)",
                    data=pdf_bytes,
                    file_name=f"Official_Roster_{day.isoformat()}.pdf",
                    mime="application/pdf"
                )

            # Visual roster table
            st.subheader("Visual Roster")
            cols = [s["name"] for s in payload["sites"]] + ["LEAVE STAFF", "DAY OFF STAFF"]

            max_rows = 0
            for s in payload["sites"]:
                max_rows = max(max_rows, len(s.get("assignments") or []))

            leave_list = [t for t in technicians if payload["techStatus"].get(t) == "Leave"]
            off_list = [t for t in technicians if payload["techStatus"].get(t) == "Day Off"]
            max_rows = max(max_rows, len(leave_list), len(off_list), 1)

            table = []
            for r in range(max_rows):
                row = {}
                for s in payload["sites"]:
                    assigns = s.get("assignments") or []
                    tid = assigns[r] if r < len(assigns) else ""
                    if tid != "":
                        name = tech_names.get(tid, f"Technician {tid}")
                        if r == 0:
                            name = f"[IC] {name}"
                        row[s["name"]] = name
                    else:
                        row[s["name"]] = ""
                row["LEAVE STAFF"] = tech_names.get(leave_list[r], f"Technician {leave_list[r]}") if r < len(leave_list) else ""
                row["DAY OFF STAFF"] = tech_names.get(off_list[r], f"Technician {off_list[r]}") if r < len(off_list) else ""
                table.append(row)

            if cols:
                df = pd.DataFrame(table, columns=cols)
                st.dataframe(df, use_container_width=True, height=350)

    # ---------- MONTHLY TRACKER ----------
    with tab2:
        st.subheader("Monthly Tracker")
        counts = monthly_counts(db, day.month, day.year, tech_count=30)

        rows = []
        for tid in technicians:
            rows.append({
                "Technician": f"{tid}. {tech_names.get(tid, f'Technician {tid}')}",
                "Leaves": counts.get(tid, {}).get("Leave", 0),
                "Offs": counts.get(tid, {}).get("Day Off", 0)
            })

        st.dataframe(pd.DataFrame(rows), use_container_width=True)

    # ---------- TEAM ----------
    with tab3:
        st.subheader("Team Management")
        st.caption("Admin only can rename technicians. Viewers can view names.")

        grid_cols = st.columns(5)
        for i, tid in enumerate(technicians):
            with grid_cols[i % 5]:
                new_name = st.text_input(
                    f"ID {tid}",
                    value=tech_names.get(tid, f"Technician {tid}"),
                    key=f"name_{tid}",
                    disabled=not is_admin()
                )
                if is_admin() and new_name and new_name != tech_names.get(tid):
                    update_tech_name(db, tid, new_name)
                    tech_names[tid] = new_name

finally:
    db.close()