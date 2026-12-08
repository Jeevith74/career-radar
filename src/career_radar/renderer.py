import re
from datetime import UTC, datetime
from pathlib import Path

from career_radar.models import JobPosting, RoleAnalysis


def format_job_entry(
    job: JobPosting,
    analysis: RoleAnalysis,
    normalized_skills: list[str],
    new_skills: list[str],
) -> str:
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    skills_md = (
        ", ".join(f"`{s}`" for s in normalized_skills) if normalized_skills else "_None extracted_"
    )
    new_badge = (
        f" — **New to Stack:** {', '.join(f'`{s}`' for s in new_skills)}" if new_skills else ""
    )
    resp_md = "\n".join(f"  - {item}" for item in analysis.responsibilities)

    return (
        f"### [{job.title}]({job.url}) — {job.company}\n"
        f"- **Location:** {job.location} | **Date:** {today}\n"
        f"- **Required Stack:** {skills_md}{new_badge}\n"
        f"- **Actual Responsibilities:**\n{resp_md}\n"
        f"- **Mirror Project Blueprint:** {analysis.project_blueprint}\n"
        f"- **Applicant Differentiator:** {analysis.competitive_edge}\n\n"
        f"---\n\n"
    )


def extract_existing_entries(readme_path: Path) -> list[str]:
    if not readme_path.exists():
        return []
    content = readme_path.read_text(encoding="utf-8")
    match = re.search(r"<!-- LOG_START -->\n?(.*)", content, re.DOTALL)
    if not match:
        return []
    body = match.group(1).strip()
    if not body:
        return []
    chunks = re.split(r"\n(?=### \[)", body)
    return [chunk.strip() + "\n\n" for chunk in chunks if chunk.strip()]


def archive_overflow(entries: list[str], max_entries: int, archive_dir: Path) -> list[str]:
    if len(entries) <= max_entries:
        return entries

    active = entries[:max_entries]
    overflow = entries[max_entries:]

    archive_dir.mkdir(parents=True, exist_ok=True)
    month_file = archive_dir / f"{datetime.now(UTC).strftime('%Y-%m')}.md"
    existing_archive = month_file.read_text(encoding="utf-8") if month_file.exists() else ""
    month_file.write_text("".join(overflow) + existing_archive, encoding="utf-8")
    return active


def render_readme(
    readme_path: Path,
    archive_dir: Path,
    skill_counts: dict[str, int],
    newly_added_skills: set[str],
    new_entries: list[str],
    max_entries: int = 40,
) -> None:
    existing_entries = extract_existing_entries(readme_path)
    combined_entries = archive_overflow(new_entries + existing_entries, max_entries, archive_dir)

    sorted_skills = sorted(skill_counts.items(), key=lambda x: (-x[1], x[0].lower()))
    stack_badges = (
        " ".join(f"`{skill} ({count})`" for skill, count in sorted_skills)
        if sorted_skills
        else "_No skills tracked yet._"
    )

    new_banner = (
        f"\n> **New Skills Discovered Today:** "
        f"{', '.join(f'`{s}`' for s in sorted(newly_added_skills))}\n"
        if newly_added_skills
        else ""
    )

    timestamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    header = (
        f"# Career Intelligence & Portfolio Radar\n"
        f"*Last updated: {timestamp} | Unique Skills Tracked: {len(sorted_skills)}*\n\n"
        f"## Master Skill Stack (Ranked by Market Demand)\n"
        f"<!-- STACK_START -->\n"
        f"{stack_badges}\n"
        f"<!-- STACK_END -->\n"
        f"{new_banner}\n"
        f"---\n\n"
        f"## Daily Role Responsibilities & Portfolio Blueprints\n"
        f"<!-- LOG_START -->\n"
    )

    readme_path.write_text(header + "".join(combined_entries), encoding="utf-8")
