from pathlib import Path

from career_radar.analyzer import normalize_skill
from career_radar.models import JobPosting, RadarState, RoleAnalysis
from career_radar.renderer import format_job_entry, render_readme
from career_radar.scraper import is_target_seniority


def test_seniority_filter() -> None:
    excluded = ["senior", "sr.", "lead", "manager"]
    assert is_target_seniority("Junior Data Scientist", excluded) is True
    assert is_target_seniority("AI Engineer (Entry Level)", excluded) is True
    assert is_target_seniority("Senior Data Scientist", excluded) is False
    assert is_target_seniority("Tech Lead - ML Platform", excluded) is False


def test_skill_normalization() -> None:
    aliases = {"postgres": "PostgreSQL", "sklearn": "scikit-learn"}
    canonical = {"docker": "Docker"}

    assert normalize_skill("postgres", aliases, canonical) == "PostgreSQL"
    assert normalize_skill("DOCKER", aliases, canonical) == "Docker"
    assert normalize_skill("  FastAPI  ", aliases, canonical) == "FastAPI"


def test_readme_stack_and_archiving(tmp_path: Path) -> None:
    readme = tmp_path / "README.md"
    archive = tmp_path / "archive"

    job_1 = JobPosting(
        job_id="101",
        title="Junior MLOps Engineer",
        company="Acme AI",
        location="Berlin",
        url="https://example.com/job/101",
        description="Build and deploy ML pipelines with Docker and FastAPI.",
    )
    job_2 = JobPosting(
        job_id="102",
        title="Data Analyst",
        company="Beta Corp",
        location="Bengaluru",
        url="https://example.com/job/102",
        description="Build automated SQL dashboards and ETL pipelines.",
    )
    analysis = RoleAnalysis(
        skills=["Python", "Docker"],
        responsibilities=["Containerize inference services", "Automate model validation"],
        project_blueprint="Ingest telemetry -> Train classifier -> Serve via FastAPI",
        competitive_edge="Add Great Expectations schema checks in CI",
    )

    entry_1 = format_job_entry(job_1, analysis, ["Python", "Docker"], ["Docker"])
    entry_2 = format_job_entry(job_2, analysis, ["SQL"], [])

    render_readme(
        readme_path=readme,
        archive_dir=archive,
        skill_counts={"Docker": 1, "Python": 5},
        newly_added_skills={"Docker"},
        new_entries=[entry_1, entry_2],
        max_entries=1,
    )

    text = readme.read_text(encoding="utf-8")
    assert "`Python (5)` `Docker (1)`" in text
    assert "New Skills Discovered Today:** `Docker`" in text
    assert "Acme AI" in text
    assert "Beta Corp" not in text

    archive_files = list(archive.glob("*.md"))
    assert len(archive_files) == 1
    assert "Beta Corp" in archive_files[0].read_text(encoding="utf-8")


def test_state_serialization_roundtrip() -> None:
    original = RadarState(
        seen_job_ids=["101", "102"],
        skill_counts={"Python": 4, "SQL": 2},
    )
    raw_json = original.model_dump_json()
    restored = RadarState.model_validate_json(raw_json)

    assert restored.seen_job_ids == ["101", "102"]
    assert restored.skill_counts == {"Python": 4, "SQL": 2}
