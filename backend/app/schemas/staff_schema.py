"""Marshmallow schemas for administrator staff management."""

from marshmallow import Schema, fields, validate


class StaffCreateSchema(Schema):
    full_name = fields.Str(required=True, validate=validate.Length(min=2, max=120))
    email = fields.Email(required=True, validate=validate.Length(max=180))
    phone = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=30))
    department_id = fields.Int(required=True)
    designation = fields.Str(required=True, validate=validate.Length(min=2, max=120))
    temporary_password = fields.Str(
        load_default=None,
        allow_none=True,
        validate=validate.Length(min=8, max=128),
    )


class StaffUpdateSchema(Schema):
    full_name = fields.Str(validate=validate.Length(min=2, max=120))
    phone = fields.Str(allow_none=True, validate=validate.Length(max=30))
    department_id = fields.Int()
    designation = fields.Str(validate=validate.Length(min=2, max=120))
    is_active = fields.Bool()


class StaffStatusSchema(Schema):
    is_active = fields.Bool(required=True)
