from typing import Literal

from ninja import Schema
from pydantic import ConfigDict
from pydantic.alias_generators import to_camel


class ApiSchema(Schema):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class ErrorDetail(ApiSchema):
    field: str
    code: str


class ErrorBody(ApiSchema):
    code: str
    message: str
    details: list[ErrorDetail]


class ErrorResponse(ApiSchema):
    error: ErrorBody


class HealthResponse(ApiSchema):
    status: Literal["ok"] = "ok"


class PublicConfig(ApiSchema):
    app_name: str = "eCitoyen Niger"
    default_locale: str = "fr"
    supported_locales: list[str] = ["fr", "ha", "dje"]
    currency: str = "XOF"
    simulated_sms: bool = False
