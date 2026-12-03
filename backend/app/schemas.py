from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.constants import (
    LATITUDE_MAX,
    LATITUDE_MIN,
    LONGITUDE_MAX,
    LONGITUDE_MIN,
    MAX_ADDRESS_LENGTH,
    MAX_CLIENT_NAME_LENGTH,
    MAX_PASSWORD_LENGTH,
    MIN_NONEMPTY_TEXT_LENGTH,
    MIN_PASSWORD_LENGTH,
    PEAK_CAPACITY_MAX_KWP,
    PEAK_CAPACITY_MIN_KWP,
    ROOF_AREA_MAX_M2,
    ROOF_AREA_MIN_M2,
)

CleanText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=MIN_NONEMPTY_TEXT_LENGTH)
]


class Credentials(BaseModel):
    """Validated account credentials accepted by registration and login routes."""

    email: EmailStr
    password: Annotated[
        str, Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)
    ]


class SiteInput(BaseModel):
    """Validated site values received from a create or update request."""

    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)

    client_name: Annotated[
        CleanText, Field(alias="clientName", max_length=MAX_CLIENT_NAME_LENGTH)
    ]
    address: Annotated[CleanText, Field(max_length=MAX_ADDRESS_LENGTH)]
    latitude: float = Field(ge=LATITUDE_MIN, le=LATITUDE_MAX, allow_inf_nan=False)
    longitude: float = Field(ge=LONGITUDE_MIN, le=LONGITUDE_MAX, allow_inf_nan=False)
    roof_area_m2: float | None = Field(
        default=None,
        alias="roofAreaM2",
        gt=ROOF_AREA_MIN_M2,
        le=ROOF_AREA_MAX_M2,
        allow_inf_nan=False,
    )
    peak_kwp: float = Field(
        alias="peakKwp",
        gt=PEAK_CAPACITY_MIN_KWP,
        le=PEAK_CAPACITY_MAX_KWP,
        allow_inf_nan=False,
    )


class SiteResponse(BaseModel):
    """CamelCase site representation returned by site routes."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    client_name: str = Field(alias="clientName")
    address: str
    latitude: float
    longitude: float
    roof_area_m2: float | None = Field(alias="roofAreaM2")
    peak_kwp: float = Field(alias="peakKwp")
