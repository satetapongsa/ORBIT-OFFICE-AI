"""The public demo account (ADR-075): signs in without a password and can only read."""

from __future__ import annotations

from app.core.errors import AppError

DEMO_EMAIL = "demo@orbit.example.com"


class DemoReadOnlyError(AppError):
    status_code = 403
    code = "demo_read_only"
    message = "โหมดทดลองใช้ดูได้อย่างเดียว ไม่สามารถเพิ่ม แก้ไข หรือลบข้อมูล"
