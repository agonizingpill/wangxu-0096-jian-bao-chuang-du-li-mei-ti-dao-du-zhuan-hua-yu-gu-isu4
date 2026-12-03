from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class Segment(StrEnum):
    GUEST = "guest"
    MEMBER = "member"


class CreativeState(StrEnum):
    TEST = "test"
    FEATURED = "featured"


class ForecastStatus(StrEnum):
    QUEUED = "queued"
    ESTIMATED = "estimated"
    APPROVED = "approved"
    DECLINED = "declined"
    VOIDED = "voided"


Code = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{1,39}$")]
EventKey = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{2,69}$")]
EntityId = Annotated[int, Field(ge=1, le=9_223_372_036_854_775_807)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Placement(Input):
    code: Code
    name: str = Field(min_length=1, max_length=80)
    click_hours: int = Field(ge=1, le=168)
    conversion_hours: int = Field(ge=1, le=720)
    min_impressions: int = Field(ge=1, le=10_000_000)
    min_clicks: int = Field(ge=1, le=10_000_000)


class CreativeInput(Input):
    slug: Code
    headline: str = Field(min_length=1, max_length=120)


class Creative(CreativeInput):
    id: EntityId
    placement_code: Code
    state: CreativeState


class Exposure(Input):
    event_key: EventKey
    placement_code: Code
    creative_id: EntityId
    segment: Segment
    reader_key: EventKey
    happened_at: AwareDatetime


class Click(Input):
    event_key: EventKey
    exposure_key: EventKey
    happened_at: AwareDatetime


class Subscription(Input):
    event_key: EventKey
    click_key: EventKey
    happened_at: AwareDatetime


class ForecastRequest(Input):
    candidate_id: EntityId
    observation_cutoff: AwareDatetime


class Forecast(BaseModel):
    id: EntityId
    placement_code: Code
    baseline_id: EntityId
    candidate_id: EntityId
    observation_cutoff: AwareDatetime
    status: ForecastStatus
    worker_job_id: EntityId | None
    review_note: str | None
    reviewed_by: EntityId | None
    reviewed_at: AwareDatetime | None
    queued_at: AwareDatetime | None = None
    voided_at: AwareDatetime | None = None
    void_reason: str | None = None
    supersedes_id: EntityId | None = None
    replaced_by_id: EntityId | None = None


class Estimate(BaseModel):
    arm: Literal["baseline", "candidate"]
    segment: Segment
    impressions: int
    clicks: int
    mature_clicks: int
    conversions: int
    ctr: float
    cvr: float


class Detail(Forecast):
    estimates: list[Estimate]
    expected_signups_per_impression: dict[str, float]
    approval_blockers: list[str]


class Review(Input):
    decision: Literal["approve", "decline"]
    note: str = Field(min_length=3, max_length=500)
