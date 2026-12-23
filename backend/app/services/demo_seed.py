"""Demo data: a believable company (employees, HR profiles, tasks, leave, attendance,
announcements) so every screen has something to show.

Idempotent: accounts that already exist are skipped, and the rest is only created when the
employee was created by this run. Everyone gets the same demo password.
"""

from __future__ import annotations

import random
import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.demo import DEMO_EMAIL
from app.core.permissions import SystemRole
from app.core.security import hash_password, utcnow
from app.models.announcement import Announcement
from app.models.attendance import AttendanceRecord, WorkMode
from app.models.employee import EmployeeHrProfile, EmploymentType
from app.models.identity import Department, Role, User, UserRole
from app.models.leave import (
    DEFAULT_LEAVE_TYPES,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
)
from app.models.task import (
    OPEN_TASK_STATUSES,
    Task,
    TaskAssignee,
    TaskPriority,
    TaskStatus,
)
from app.services.rbac_sync import DEV_DEPARTMENTS, sync_rbac

DEMO_DEPARTMENTS = [
    *DEV_DEPARTMENTS,
    ("MKT", "ฝ่ายการตลาด"),
    ("OPS", "ฝ่ายปฏิบัติการ"),
]

FIRST_NAMES = [
    "สมชาย",
    "สมหญิง",
    "วิชัย",
    "สุดา",
    "ประเสริฐ",
    "นภา",
    "กิตติ",
    "พิมพ์ใจ",
    "ธนา",
    "อรุณี",
    "ศักดิ์ชัย",
    "ปรีชา",
    "มณี",
    "ชัยวัฒน์",
    "รัตนา",
    "อนุชา",
    "วราภรณ์",
    "สุรชัย",
    "จิราพร",
    "พงศกร",
    "กัญญา",
    "ธีรพงษ์",
    "ศิริพร",
    "ณัฐพล",
    "ปวีณา",
    "วรเมธ",
    "สุภาพร",
    "เกรียงไกร",
    "ลลิตา",
    "ภานุพงศ์",
    "อารีย์",
    "ชนินทร์",
    "ดวงใจ",
    "ธนพล",
    "พัชรี",
    "นพดล",
    "กมลา",
    "อภิชาติ",
]
LAST_NAMES = [
    "ใจดี",
    "รักษา",
    "แสงทอง",
    "มั่นคง",
    "ศรีสุข",
    "บุญมี",
    "วงศ์ใหญ่",
    "เจริญผล",
    "สุขสวัสดิ์",
    "พึ่งพา",
    "ทองคำ",
    "ชัยมงคล",
    "พงษ์พันธ์",
    "ดีเลิศ",
    "สายสุวรรณ",
    "เพชรรัตน์",
    "แก้วมณี",
    "อินทร์แก้ว",
    "คงเจริญ",
    "มีสุข",
]
ROMAN = [  # e-mail local parts; unique per person (index suffix keeps them distinct)
    "somchai",
    "somying",
    "wichai",
    "suda",
    "prasert",
    "napa",
    "kitti",
    "pimjai",
    "thana",
    "arunee",
    "sakchai",
    "preecha",
    "manee",
    "chaiwat",
    "rattana",
    "anucha",
    "waraporn",
    "surachai",
    "jiraporn",
    "pongsakorn",
    "kanya",
    "theerapong",
    "siriporn",
    "nattapon",
    "paweena",
    "woramet",
    "supaporn",
    "kriangkrai",
    "lalita",
    "phanupong",
    "aree",
    "chanin",
    "duangjai",
    "thanaphon",
    "patcharee",
    "noppadon",
    "kamala",
    "apichat",
]
TITLES = {
    "ADM": ["เลขานุการผู้บริหาร", "เจ้าหน้าที่ธุรการ"],
    "HR": ["เจ้าหน้าที่สรรหา", "เจ้าหน้าที่เงินเดือน", "เจ้าหน้าที่พัฒนาบุคลากร"],
    "IT": ["นักพัฒนาซอฟต์แวร์", "ผู้ดูแลระบบเครือข่าย", "เจ้าหน้าที่ซัพพอร์ต"],
    "FIN": ["นักบัญชี", "เจ้าหน้าที่การเงิน", "นักวิเคราะห์การเงิน"],
    "SALES": ["พนักงานขาย", "ผู้ประสานงานลูกค้า", "ผู้จัดการบัญชีลูกค้า"],
    "MKT": ["นักการตลาดดิจิทัล", "ผู้ออกแบบกราฟิก", "นักเขียนคอนเทนต์"],
    "OPS": ["เจ้าหน้าที่คลังสินค้า", "ผู้ประสานงานโลจิสติกส์", "เจ้าหน้าที่ควบคุมคุณภาพ"],
}
TASK_TITLES = [
    "จัดทำรายงานสรุปประจำเดือน",
    "ตรวจสอบเอกสารสัญญาลูกค้า",
    "อัปเดตแผนงานไตรมาสถัดไป",
    "เตรียมประชุมทีมประจำสัปดาห์",
    "ปรับปรุงขั้นตอนการทำงาน",
    "ติดตามใบแจ้งหนี้ค้างชำระ",
    "สำรวจความพึงพอใจลูกค้า",
    "ทบทวนงบประมาณแผนก",
    "อบรมพนักงานใหม่",
    "จัดทำคู่มือการใช้งานระบบ",
    "ตรวจนับสินค้าคงคลัง",
    "ออกแบบแคมเปญโปรโมชัน",
    "แก้ไขปัญหาเครือข่ายสำนักงาน",
]
ANNOUNCEMENTS = [
    (
        "ยินดีต้อนรับสู่ ORBIT OFFICE AI",
        "ระบบสำนักงานอัจฉริยะพร้อมใช้งานแล้ว ลองเริ่มจากหน้าแดชบอร์ด งาน เอกสาร และถาม AI ได้เลย",
        True,
        True,
    ),
    (
        "ประกาศวันหยุดประจำปี",
        "บริษัทหยุดทำการวันที่ 31 ธันวาคม และ 1 มกราคม ขอให้ทุกคนวางแผนส่งมอบงานก่อนหยุด",
        True,
        False,
    ),
    (
        "อบรมความปลอดภัยข้อมูล",
        "ทุกแผนกเข้าอบรมเรื่องความปลอดภัยข้อมูลออนไลน์ ใช้เวลา 1 ชั่วโมง ลงชื่อผ่านฝ่ายบุคคล",
        False,
        False,
    ),
    (
        "เปลี่ยนรหัสผ่านทุก 90 วัน",
        "ฝ่ายไอทีขอให้พนักงานเปลี่ยนรหัสผ่านที่หน้า บัญชีของฉัน และไม่ใช้รหัสซ้ำกับระบบอื่น",
        False,
        False,
    ),
]


def _roles(session: Session) -> dict[str, Role]:
    return {r.code: r for r in session.scalars(select(Role))}


def _weekdays_back(end: date, count: int) -> list[date]:
    days: list[date] = []
    cursor = end
    while len(days) < count:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor -= timedelta(days=1)
    return days


def ensure_demo_viewer(session: Session) -> None:
    """The password-less account behind the demo button: a sales manager's view (ADR-075)."""
    sync_rbac(session)
    existing = session.scalar(select(User.id).where(User.email == DEMO_EMAIL))
    if existing is not None:
        _give_the_viewer_tasks(session, existing)
        return
    department = session.scalar(select(Department).where(Department.code == "SALES"))
    if department is None:
        department = Department(code="SALES", name=dict(DEMO_DEPARTMENTS)["SALES"])
        session.add(department)
        session.flush()
    roles = _roles(session)
    user = User(
        employee_code="DEMO-0001",
        email=DEMO_EMAIL,
        password_hash=None,
        first_name="ผู้เยี่ยมชม",
        last_name="ทดลองใช้",
        display_name="ผู้เยี่ยมชม (ทดลองใช้)",
        department_id=department.id,
        job_title="บัญชีสาธิต",
        is_active=True,
    )
    user.role_links = [
        UserRole(role_id=roles[r.value].id) for r in (SystemRole.MANAGER, SystemRole.EMPLOYEE)
    ]
    session.add(user)
    session.flush()
    _give_the_viewer_tasks(session, user.id)


def _give_the_viewer_tasks(session: Session, user_id: uuid.UUID) -> None:
    """So "assigned to me" is not empty: a few of the department's open tasks."""
    if session.scalar(select(TaskAssignee.task_id).where(TaskAssignee.user_id == user_id)):
        return
    tasks = session.scalars(
        select(Task.id)
        .join(Department, Department.id == Task.department_id)
        .where(
            Department.code == "SALES",
            Task.status.in_(OPEN_TASK_STATUSES),
            Task.deleted_at.is_(None),
        )
        .order_by(Task.created_at)
        .limit(5)
    )
    session.add_all(TaskAssignee(task_id=t, user_id=user_id) for t in tasks)
    session.flush()


def seed_demo(session: Session, password: str, *, timezone: str = "Asia/Bangkok") -> dict[str, int]:
    """Create demo departments, employees and activity. Returns counts of what was created."""
    rng = random.Random(20261219)  # noqa: S311 - fixed seed: the same demo company every time
    sync_rbac(session)
    roles = _roles(session)
    tz = ZoneInfo(timezone)
    now = utcnow()
    today = datetime.now(tz).date()

    depts = {
        d.code: d
        for d in session.scalars(select(Department).where(Department.deleted_at.is_(None)))
    }
    for code, name in DEMO_DEPARTMENTS:
        if code not in depts:
            depts[code] = Department(code=code, name=name)
            session.add(depts[code])
    session.flush()

    leave_types = {t.code: t for t in session.scalars(select(LeaveType))}
    if not leave_types:
        for i, (code, name, days, color) in enumerate(DEFAULT_LEAVE_TYPES, start=1):
            leave_types[code] = LeaveType(
                code=code, name=name, days_per_year=days, color=color, is_active=True, sort_order=i
            )
            session.add(leave_types[code])
        session.flush()

    password_hash = hash_password(password)
    codes = [c for c, _ in DEMO_DEPARTMENTS]
    created: list[User] = []
    managers: dict[str, User] = {}
    for i in range(len(FIRST_NAMES)):
        dept_code = codes[i % len(codes)]
        first = FIRST_NAMES[i]
        last = LAST_NAMES[(i * 7) % len(LAST_NAMES)]
        email = f"{ROMAN[i]}.{i + 1:02d}@orbit.example.com"
        existing = session.scalar(select(User).where(User.email == email))
        is_manager = i < len(codes)  # the first person of each department leads it
        if existing is not None:
            if is_manager:
                managers[dept_code] = existing
            continue
        role_codes = [SystemRole.EMPLOYEE]
        if is_manager:
            role_codes.insert(0, SystemRole.MANAGER)
        title = (
            f"ผู้จัดการ{depts[dept_code].name.replace('ฝ่าย', '')}"
            if is_manager
            else rng.choice(TITLES[dept_code])
        )
        user = User(
            employee_code=f"EMP-{i + 1:04d}",
            email=email,
            password_hash=password_hash,
            first_name=first,
            last_name=last,
            display_name=f"{first} {last}",
            department_id=depts[dept_code].id,
            job_title=title,
            phone_work=f"02-{rng.randint(100, 999)}-{rng.randint(1000, 9999)}",
            is_active=True,
            password_changed_at=now.replace(microsecond=0),
        )
        user.role_links = [UserRole(role_id=roles[r.value].id) for r in role_codes]
        session.add(user)
        session.flush()
        hire = today - timedelta(days=rng.randint(90, 365 * 8))
        session.add(
            EmployeeHrProfile(
                user_id=user.id,
                date_of_birth=date(rng.randint(1976, 2001), rng.randint(1, 12), rng.randint(1, 28)),
                national_id_last4=f"{rng.randint(0, 9999):04d}",
                personal_phone=(
                    f"08{rng.randint(1, 9)}-{rng.randint(100, 999)}-{rng.randint(1000, 9999)}"
                ),
                hire_date=hire,
                employment_type=(
                    EmploymentType.FULL_TIME if rng.random() < 0.85 else EmploymentType.CONTRACT
                ).value,
                emergency_contact={"name": "ญาติผู้ใหญ่", "phone": "081-000-0000"},
            )
        )
        created.append(user)
        if is_manager:
            managers[dept_code] = user
    session.flush()
    for code, manager in managers.items():
        if depts[code].manager_id is None:
            depts[code].manager_id = manager.id

    counts = {
        "employees": len(created),
        "tasks": 0,
        "leave": 0,
        "attendance": 0,
        "announcements": 0,
    }
    if not created:
        return counts

    # Tasks: spread over statuses so the board and analytics have shape.
    statuses = list(TaskStatus)
    priorities = list(TaskPriority)
    for n, title in enumerate(TASK_TITLES * 2):
        owner = created[n % len(created)]
        boss = managers.get(
            next((c for c in codes if depts[c].id == owner.department_id), codes[0]), owner
        )
        status = statuses[n % len(statuses)]
        task = Task(
            title=title,
            description="งานตัวอย่างสำหรับสาธิตระบบ",
            status=status.value,
            priority=priorities[rng.randrange(len(priorities))].value,
            due_at=now + timedelta(days=rng.randint(-5, 21)),
            created_by=boss.id,
            department_id=owner.department_id,
            completed_at=now - timedelta(days=rng.randint(0, 6))
            if status is TaskStatus.COMPLETED
            else None,
        )
        session.add(task)
        session.flush()
        session.add(TaskAssignee(task_id=task.id, user_id=owner.id, assigned_by=boss.id))
        counts["tasks"] += 1

    # Leave requests: a few approved, pending and rejected.
    kinds = ["ANNUAL", "SICK", "PERSONAL"]
    outcomes = [
        LeaveStatus.APPROVED,
        LeaveStatus.PENDING,
        LeaveStatus.PENDING,
        LeaveStatus.REJECTED,
    ]
    for n, user in enumerate(created[: min(16, len(created))]):
        kind = leave_types.get(kinds[n % len(kinds)])
        if kind is None:
            continue
        start = today + timedelta(days=rng.randint(-20, 30))
        while start.weekday() >= 5:
            start += timedelta(days=1)
        length = rng.randint(1, 2)
        end = start
        for _ in range(length - 1):
            end += timedelta(days=1)
            while end.weekday() >= 5:
                end += timedelta(days=1)
        status = outcomes[n % len(outcomes)]
        decided = status in (LeaveStatus.APPROVED, LeaveStatus.REJECTED)
        session.add(
            LeaveRequest(
                user_id=user.id,
                leave_type_id=kind.id,
                start_date=start,
                end_date=end,
                half_day="NONE",
                days=Decimal(length),
                reason="ธุระส่วนตัว" if kind.code != "SICK" else "ไม่สบาย พักผ่อนตามคำแนะนำแพทย์",
                status=status.value,
                decided_by=managers.get("HR", user).id if decided else None,
                decided_at=now if decided else None,
            )
        )
        counts["leave"] += 1

    # Attendance: the last 10 working days for everyone.
    for user in created:
        for day in _weekdays_back(today, 10):
            if rng.random() < 0.06:
                continue  # absent / not recorded
            late = rng.random() < 0.12
            minute = rng.randint(20, 55) if late else rng.randint(30, 59)
            hour = 9 if late else 8
            check_in = datetime.combine(day, time(hour, minute), tzinfo=tz)
            check_out = datetime.combine(day, time(18, rng.randint(0, 40)), tzinfo=tz)
            if day == today:
                check_out = None  # type: ignore[assignment]
            session.add(
                AttendanceRecord(
                    user_id=user.id,
                    work_date=day,
                    check_in_at=check_in,
                    check_out_at=check_out,
                    work_mode=rng.choices(
                        [WorkMode.OFFICE.value, WorkMode.WFH.value, WorkMode.ONSITE.value],
                        weights=[70, 25, 5],
                    )[0],
                    late=late,
                )
            )
            counts["attendance"] += 1

    # Announcements (only when none exist yet).
    if session.scalar(select(Announcement.id).limit(1)) is None:
        author = managers.get("HR") or created[0]
        for title, body, important, pinned in ANNOUNCEMENTS:
            session.add(
                Announcement(
                    title=title,
                    body=body,
                    important=important,
                    pinned=pinned,
                    author_id=author.id,
                    published_at=now - timedelta(hours=rng.randint(1, 72)),
                )
            )
            counts["announcements"] += 1
    session.flush()
    return counts
