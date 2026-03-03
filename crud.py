from sqlalchemy.orm import Session
from datetime import date
from models import Base, Technician, DaySchedule, Site, Assignment, TechStatus

STATUSES = ["Normal", "Leave", "Day Off"]

def init_db(engine):
    Base.metadata.create_all(bind=engine)

def ensure_default_techs(db: Session, count: int = 30):
    existing = db.query(Technician).count()
    if existing >= count:
        return
    for i in range(existing + 1, count + 1):
        db.add(Technician(id=i, name=f"Technician {i}"))
    db.commit()

def list_techs(db: Session):
    return db.query(Technician).order_by(Technician.id).all()

def update_tech_name(db: Session, tech_id: int, name: str):
    tech = db.query(Technician).filter(Technician.id == tech_id).first()
    if not tech:
        db.add(Technician(id=tech_id, name=name))
    else:
        tech.name = name
    db.commit()

def get_or_create_day(db: Session, day: date) -> DaySchedule:
    sched = db.query(DaySchedule).filter(DaySchedule.date == day).first()
    if sched:
        return sched
    sched = DaySchedule(date=day)
    db.add(sched)
    db.commit()
    db.refresh(sched)
    return sched

def get_day_payload(db: Session, day: date):
    sched = db.query(DaySchedule).filter(DaySchedule.date == day).first()
    if not sched:
        return {"date": day, "sites": [], "techStatus": {}}

    tech_status = {ts.tech_id: ts.status for ts in sched.statuses}

    sites_out = []
    for s in sched.sites:
        ordered = sorted(s.assignments, key=lambda a: a.order_index)
        sites_out.append({
            "id": s.id,
            "name": s.name,
            "jobDesc": s.job_desc,
            "assignments": [a.tech_id for a in ordered]
        })

    return {"date": day, "sites": sites_out, "techStatus": tech_status}

def save_day_payload(db: Session, day: date, payload: dict):
    """
    payload:
      {
        "date": day,
        "sites": [{"id":..,"name":..,"jobDesc":..,"assignments":[1,2]}],
        "techStatus": {1:"Normal", 2:"Leave"}
      }
    """
    sched = get_or_create_day(db, day)

    # Clear existing children
    for s in list(sched.sites):
        db.delete(s)
    for st in list(sched.statuses):
        db.delete(st)
    db.commit()
    db.refresh(sched)

    tech_status = payload.get("techStatus", {}) or {}
    blocked = {int(tid) for tid, st in tech_status.items() if st != "Normal"}

    # Insert sites + assignments (remove blocked)
    for site_in in payload.get("sites", []) or []:
        name = (site_in.get("name") or "").strip()
        if not name:
            continue
        job = (site_in.get("jobDesc") or "AC Maintenance").strip()

        s = Site(day_id=sched.id, name=name, job_desc=job)
        db.add(s)
        db.flush()

        assigns = [int(t) for t in (site_in.get("assignments") or []) if int(t) not in blocked]
        for idx, tid in enumerate(assigns):
            db.add(Assignment(site_id=s.id, tech_id=tid, order_index=idx))

    # Insert statuses
    for tid, st in tech_status.items():
        st = st if st in STATUSES else "Normal"
        db.add(TechStatus(day_id=sched.id, tech_id=int(tid), status=st))

    db.commit()

def delete_site(db: Session, site_id: int):
    s = db.query(Site).filter(Site.id == site_id).first()
    if s:
        db.delete(s)
        db.commit()

def monthly_counts(db: Session, month: int, year: int, tech_count: int = 30):
    """
    month: 1..12
    Returns: {tech_id: {"Leave": n, "Day Off": n}}
    """
    counts = {tid: {"Leave": 0, "Day Off": 0} for tid in range(1, tech_count + 1)}

    schedules = db.query(DaySchedule).all()
    for sch in schedules:
        if sch.date.month == month and sch.date.year == year:
            for st in sch.statuses:
                if st.status in ("Leave", "Day Off"):
                    counts[st.tech_id][st.status] += 1

    return counts