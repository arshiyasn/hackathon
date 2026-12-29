"""SQLAlchemy models package."""

from app.models.ai_verification import AIVerification
from app.models.audit_log import AuditLog
from app.models.category import Category
from app.models.complaint import COMPLAINT_PRIORITIES, COMPLAINT_STATUSES, Complaint
from app.models.complaint_assignment import ComplaintAssignment
from app.models.complaint_escalation import ComplaintEscalation
from app.models.complaint_image import ComplaintImage
from app.models.complaint_support import ComplaintSupport
from app.models.department import Department
from app.models.feedback import FEEDBACK_CATEGORIES, FEEDBACK_STATUSES, Feedback
from app.models.municipality import (
    DEFAULT_HIERARCHY_LABELS,
    DEFAULT_SLA_CONFIG,
    MUNICIPALITY_TYPES,
    ZONE_TYPES,
    Municipality,
    RegionWard,
)
from app.models.notification import Notification
from app.models.password_reset_token import PasswordResetToken
from app.models.platform_setting import PlatformSetting
from app.models.priority_history import ComplaintSequence, PriorityHistory
from app.models.region_access import AdminRegionPermission, RegionChangeRequest
from app.models.status_history import ComplaintStatusHistory
from app.models.user import USER_ROLES, User

__all__ = [
    "Municipality",
    "RegionWard",
    "MUNICIPALITY_TYPES",
    "ZONE_TYPES",
    "DEFAULT_HIERARCHY_LABELS",
    "DEFAULT_SLA_CONFIG",
    "AdminRegionPermission",
    "RegionChangeRequest",
    "PriorityHistory",
    "ComplaintSequence",
    "Department",
    "User",
    "USER_ROLES",
    "Complaint",
    "COMPLAINT_PRIORITIES",
    "COMPLAINT_STATUSES",
    "ComplaintImage",
    "ComplaintAssignment",
    "ComplaintSupport",
    "ComplaintEscalation",
    "AIVerification",
    "ComplaintStatusHistory",
    "Notification",
    "Feedback",
    "FEEDBACK_CATEGORIES",
    "FEEDBACK_STATUSES",
    "Category",
    "PlatformSetting",
    "AuditLog",
    "PasswordResetToken",
]
