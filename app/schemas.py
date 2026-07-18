"""Pydantic request/response models - the service's public contract."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Gender = Literal["male", "female"]
Unit = Literal["cm", "inches"]
Method = Literal["auto", "formula", "llm", "model"]


class FieldDef(BaseModel):
    """A single measurement field Bagisto wants estimated."""

    slug: str
    label: str
    group: str = "upper_body"


class BodyInputs(BaseModel):
    """The few inputs a customer provides (Hockerty-style)."""

    height: float = Field(..., gt=0, description="Height in the request unit.")
    weight: float = Field(..., gt=0, description="Weight (kg for metric, lb for imperial).")
    age: int = Field(..., ge=1, le=120)
    body_shape: Optional[str] = None
    fit_preference: Optional[str] = None
    fit_notes: list[str] = Field(default_factory=list)


class EstimateRequest(BaseModel):
    gender: Gender = "female"
    unit: Unit = "inches"
    inputs: BodyInputs
    fields: list[FieldDef]
    method: Method = "auto"


class MeasurementValue(BaseModel):
    value: float
    source: str
    confidence: float = 0.6


class EstimateResponse(BaseModel):
    unit: Unit
    method_used: str
    measurements: dict[str, MeasurementValue]
    notes: str = (
        "These are AI estimates from a model that is still learning. "
        "Please review and confirm every measurement before saving."
    )


# --- Session (launch token) -------------------------------------------------


class SessionRequest(BaseModel):
    token: str


class FitOptions(BaseModel):
    fit_preferences: dict[str, str] = Field(default_factory=dict)
    fit_note_options: dict[str, str] = Field(default_factory=dict)


class CustomerContext(BaseModel):
    gender: Gender = "female"
    unit: Unit = "inches"
    name: Optional[str] = None


class SessionResponse(BaseModel):
    customer: CustomerContext
    fields: list[FieldDef]
    fit_options: FitOptions = Field(default_factory=FitOptions)
    existing_profile: Optional[dict] = None
    return_url: Optional[str] = None
    default_method: str = "auto"
    calculating_min_ms: int = 1800
    # Where the wizard links its data-use notice. Configured on the service.
    privacy_policy_url: Optional[str] = None


# --- Profile completion (push back to Bagisto) ------------------------------


class CustomMeasurement(BaseModel):
    name: str
    value: float


class CompleteRequest(BaseModel):
    token: str
    profile_name: str = "My Measurements"
    gender: Gender = "female"
    unit: Unit = "inches"
    fit_preference: Optional[str] = None
    fit_notes: list[str] = Field(default_factory=list)
    fit_notes_other: Optional[str] = None
    # slug -> {value, group}
    measurements: dict[str, dict] = Field(default_factory=dict)
    custom: list[CustomMeasurement] = Field(default_factory=list)
    photo_refs: list[str] = Field(default_factory=list)
    inputs: Optional[BodyInputs] = None
    # The customer is shown a notice that their body profile is used to keep
    # training the measurement AI. This records that the notice was presented
    # (implied by completing the wizard); it is not a blocking consent gate.
    data_use_notice_ack: bool = False
    notice_version: Optional[str] = None


class CompleteResponse(BaseModel):
    status: str = "success"
    saved: bool = False
    return_url: Optional[str] = None
    message: str = ""
