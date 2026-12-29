"""Complaint and department request schemas."""

from marshmallow import Schema, fields, validate

from app.models.complaint import COMPLAINT_PRIORITIES, COMPLAINT_STATUSES


class ComplaintCreateSchema(Schema):
    title = fields.Str(required=True, validate=validate.Length(min=3, max=180))
    category = fields.Str(required=True, validate=validate.Length(min=2, max=80))
    description = fields.Str(required=True, validate=validate.Length(min=10, max=3000))
    latitude = fields.Float(required=True, validate=validate.Range(min=-90.0, max=90.0))
    longitude = fields.Float(required=True, validate=validate.Range(min=-180.0, max=180.0))
    address_label = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=255))
    ward = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=120))
    priority = fields.Str(
        load_default=None,
        allow_none=True,
        validate=validate.OneOf(COMPLAINT_PRIORITIES),
    )


class ComplaintWithdrawSchema(Schema):
    reason = fields.Str(load_default="", allow_none=True, validate=validate.Length(max=1000))


class ComplaintReopenSchema(Schema):
    reason = fields.Str(required=True, validate=validate.Length(min=5, max=1000))


class ComplaintPriorityOverrideSchema(Schema):
    priority = fields.Str(required=True, validate=validate.OneOf(COMPLAINT_PRIORITIES))
    reason = fields.Str(required=True, validate=validate.Length(min=5, max=500))


class FeedbackCreateSchema(Schema):
    rating = fields.Int(required=True, validate=validate.Range(min=1, max=5))
    is_resolved_confirmed = fields.Bool(load_default=True)
    comment = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=1500))


class CategorySchema(Schema):
    name = fields.Str(required=True, validate=validate.Length(min=2, max=120))
    slug = fields.Str(load_default=None, allow_none=True, validate=validate.Length(min=2, max=120))
    description = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=500))
    upload_guidelines = fields.Str(
        load_default=None, allow_none=True, validate=validate.Length(max=600)
    )
    sla_hours = fields.Int(load_default=48, validate=validate.Range(min=1, max=720))
    default_department_id = fields.Int(load_default=None, allow_none=True)
    is_active = fields.Bool(load_default=True)


class CitizenStatusSchema(Schema):
    is_active = fields.Bool(required=True)


class ComplaintAssignSchema(Schema):
    department_id = fields.Int(required=True)
    assigned_officer_id = fields.Int(load_default=None, allow_none=True)
    priority = fields.Str(
        load_default=None,
        allow_none=True,
        validate=validate.OneOf(COMPLAINT_PRIORITIES),
    )
    note = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=500))


class ComplaintStatusUpdateSchema(Schema):
    status = fields.Str(required=True, validate=validate.OneOf(COMPLAINT_STATUSES))
    note = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=500))
    inspection_notes = fields.Str(
        load_default=None, allow_none=True, validate=validate.Length(max=2000)
    )
    resolution_notes = fields.Str(
        load_default=None, allow_none=True, validate=validate.Length(max=2000)
    )


class DepartmentCreateSchema(Schema):
    name = fields.Str(required=True, validate=validate.Length(min=2, max=120))
    slug = fields.Str(load_default=None, allow_none=True, validate=validate.Length(min=2, max=120))
    description = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=500))
    contact_email = fields.Email(load_default=None, allow_none=True)
    contact_phone = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=30))
    is_active = fields.Bool(load_default=True)
