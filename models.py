from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy import Column, Integer, String, Date, ForeignKey, UniqueConstraint

Base = declarative_base()

class Technician(Base):
    __tablename__ = "technicians"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)

class DaySchedule(Base):
    __tablename__ = "day_schedules"
    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False, unique=True, index=True)

    sites = relationship("Site", cascade="all, delete-orphan", back_populates="day")
    statuses = relationship("TechStatus", cascade="all, delete-orphan", back_populates="day")

class Site(Base):
    __tablename__ = "sites"
    id = Column(Integer, primary_key=True, index=True)
    day_id = Column(Integer, ForeignKey("day_schedules.id"), nullable=False)
    name = Column(String, nullable=False)
    job_desc = Column(String, nullable=False, default="AC Maintenance")

    day = relationship("DaySchedule", back_populates="sites")
    assignments = relationship("Assignment", cascade="all, delete-orphan", back_populates="site")

class Assignment(Base):
    __tablename__ = "assignments"
    id = Column(Integer, primary_key=True, index=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=False)
    tech_id = Column(Integer, ForeignKey("technicians.id"), nullable=False)
    order_index = Column(Integer, nullable=False, default=0)  # 0 = IC

    site = relationship("Site", back_populates="assignments")
    tech = relationship("Technician")

    __table_args__ = (UniqueConstraint("site_id", "tech_id", name="uq_site_tech"),)

class TechStatus(Base):
    __tablename__ = "tech_statuses"
    id = Column(Integer, primary_key=True, index=True)
    day_id = Column(Integer, ForeignKey("day_schedules.id"), nullable=False)
    tech_id = Column(Integer, ForeignKey("technicians.id"), nullable=False)
    status = Column(String, nullable=False, default="Normal")  # Normal, Leave, Day Off

    day = relationship("DaySchedule", back_populates="statuses")
    tech = relationship("Technician")

    __table_args__ = (UniqueConstraint("day_id", "tech_id", name="uq_day_tech_status"),)