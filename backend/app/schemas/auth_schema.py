"""Authentication request schemas."""

from marshmallow import Schema, fields, validate


class RegisterSchema(Schema):
    full_name = fields.Str(required=True, validate=validate.Length(min=2, max=120))
    email = fields.Email(required=True, validate=validate.Length(max=180))
    password = fields.Str(required=True, validate=validate.Length(min=6, max=128))
    phone = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=30))


class LoginSchema(Schema):
    email = fields.Email(required=True)
    password = fields.Str(required=True, validate=validate.Length(min=1, max=128))
    expected_role = fields.Str(
        load_default=None,
        allow_none=True,
        validate=validate.OneOf(("citizen", "officer", "admin")),
    )


class UpdateProfileSchema(Schema):
    full_name = fields.Str(validate=validate.Length(min=2, max=120))
    phone = fields.Str(allow_none=True, validate=validate.Length(max=30))
