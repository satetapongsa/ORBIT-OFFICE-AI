"""ORM models. Import every model module here so Alembic autogenerate sees all tables."""

from app.models.ai import ActionStatus, AiActionRequest, ChatMessage, ChatRole, ChatSession
from app.models.announcement import Announcement, AnnouncementRead
from app.models.attendance import AttendanceRecord, WorkMode
from app.models.audit import AuditLog
from app.models.auth import PasswordResetToken, PendingRegistration, UserSession
from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.chat_attachment import ChatAttachment
from app.models.chat_group import ChatGroup, ChatGroupMember, GroupMessage
from app.models.document import (
    AccessLevel,
    Document,
    DocumentAcl,
    DocumentCategory,
    DocumentChunk,
    DocumentStatus,
    DocumentVersion,
    DocumentVersionText,
    DocumentVisibility,
    FileType,
    ImageType,
    IndexStatus,
    PrincipalType,
    ProcessingStatus,
)
from app.models.employee import EmployeeHrProfile, EmploymentType
from app.models.identity import (
    Department,
    EmploymentStatus,
    Permission,
    Role,
    User,
    UserRole,
    role_permissions,
)
from app.models.leave import LeaveQuota, LeaveRequest, LeaveType
from app.models.meeting import Meeting, MeetingAttendee, MeetingResponse
from app.models.messaging import Conversation, DirectMessage, Note
from app.models.notification import (
    EmailStatus,
    Notification,
    NotificationPreference,
    NotificationType,
)
from app.models.serverless import ChatVersion, RateLimitWindow, StoredFile
from app.models.task import (
    Task,
    TaskAssignee,
    TaskAttachment,
    TaskComment,
    TaskEvent,
    TaskEventType,
    TaskPriority,
    TaskStatus,
)
from app.models.ticket import (
    Ticket,
    TicketAttachment,
    TicketCategory,
    TicketComment,
    TicketEvent,
    TicketEventType,
    TicketStatus,
)

__all__ = [
    "AccessLevel",
    "ActionStatus",
    "AiActionRequest",
    "Announcement",
    "AnnouncementRead",
    "AttendanceRecord",
    "AuditLog",
    "Base",
    "ChatAttachment",
    "ChatGroup",
    "ChatGroupMember",
    "ChatMessage",
    "ChatRole",
    "ChatSession",
    "ChatVersion",
    "Conversation",
    "Department",
    "DirectMessage",
    "Document",
    "DocumentAcl",
    "DocumentCategory",
    "DocumentChunk",
    "DocumentStatus",
    "DocumentVersion",
    "DocumentVersionText",
    "DocumentVisibility",
    "EmailStatus",
    "EmployeeHrProfile",
    "EmploymentStatus",
    "EmploymentType",
    "FileType",
    "GroupMessage",
    "ImageType",
    "IndexStatus",
    "LeaveQuota",
    "LeaveRequest",
    "LeaveType",
    "Meeting",
    "MeetingAttendee",
    "MeetingResponse",
    "Note",
    "Notification",
    "NotificationPreference",
    "NotificationType",
    "PasswordResetToken",
    "PendingRegistration",
    "Permission",
    "PrincipalType",
    "ProcessingStatus",
    "RateLimitWindow",
    "Role",
    "SoftDeleteMixin",
    "StoredFile",
    "Task",
    "TaskAssignee",
    "TaskAttachment",
    "TaskComment",
    "TaskEvent",
    "TaskEventType",
    "TaskPriority",
    "TaskStatus",
    "Ticket",
    "TicketAttachment",
    "TicketCategory",
    "TicketComment",
    "TicketEvent",
    "TicketEventType",
    "TicketStatus",
    "TimestampMixin",
    "UUIDPrimaryKeyMixin",
    "User",
    "UserRole",
    "UserSession",
    "WorkMode",
    "role_permissions",
]
