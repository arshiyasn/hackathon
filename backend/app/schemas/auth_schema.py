"""Authentication request schemas with multi-region citizen registration fields."""

from marshmallow import Schema, fields, validate


class RegisterSchema(Schema):
    full_name = fields.Str(required=True, validate=validate.Length(min=2, max=120))
    email = fields.Email(required=True, validate=validate.Length(max=180))
    password = fields.Str(required=True, validate=validate.Length(min=6, max=128))
    phone = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=30))

    # Multi-region residential/service jurisdiction fields
    municipality_id = fields.Int(load_default=None, allow_none=True)
    ward_id = fields.Int(load_default=None, allow_none=True)
    country = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=100))
    state = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=120))
    district = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=120))
    city = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=120))
    ward_name = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=140))
    locality = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=140))
    residential_address = fields.Str(
        load_default=None, allow_none=True, validate=validate.Length(max=300)
    )
    postal_code = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=30))
    home_latitude = fields.Float(
        load_default=None, allow_none=True, validate=validate.Range(min=-90.0, max=90.0)
    )
    home_longitude = fields.Float(
        load_default=None, allow_none=True, validate=validate.Range(min=-180.0, max=180.0)
    )


class LoginSchema(Schema):
    email = fields.Email(required=True)
    password = fields.Str(required=True, validate=validate.Length(min=1, max=128))
    expected_role = fields.Str(
        load_default=None,
        allow_none=True,
        validate=validate.OneOf(("citizen", "officer", "admin", "super_admin")),
    )


class UpdateProfileSchema(Schema):
    full_name = fields.Str(validate=validate.Length(min=2, max=120))
    phone = fields.Str(allow_none=True, validate=validate.Length(max=30))
    is_available = fields.Bool()
