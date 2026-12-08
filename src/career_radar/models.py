from datetime import UTC, datetime

from pydantic import BaseModel, Field


class JobPosting(BaseModel):
    job_id: str
    title: str
    company: str
    location: str
    url: str
    description: str


class RoleAnalysis(BaseModel):
    skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(min_length=1)
    project_blueprint: str
    competitive_edge: str


class RadarState(BaseModel):
    seen_job_ids: list[str] = Field(default_factory=list)
    skill_counts: dict[str, int] = Field(default_factory=dict)
    last_updated: str = Field(
        default_factory=lambda: datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    )
