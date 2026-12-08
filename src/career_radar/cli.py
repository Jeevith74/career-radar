import argparse
import logging
from datetime import UTC, datetime
from pathlib import Path

import yaml

from career_radar.analyzer import analyze_job, normalize_skill
from career_radar.models import RadarState
from career_radar.renderer import format_job_entry, render_readme
from career_radar.scraper import collect_new_jobs

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def load_config(config_path: Path) -> dict:
    with config_path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_state(state_path: Path) -> RadarState:
    if state_path.exists():
        return RadarState.model_validate_json(state_path.read_text(encoding="utf-8"))
    return RadarState()


def run_pipeline(config_path: Path, dry_run: bool = False) -> None:
    cfg = load_config(config_path)
    out_cfg = cfg["output"]
    readme_path = Path(out_cfg["readme_path"])
    state_path = Path(out_cfg["state_path"])
    archive_dir = Path(out_cfg["archive_dir"])

    state = load_state(state_path)
    seen_ids = set(state.seen_job_ids)
    raw_aliases = cfg.get("normalization", {}).get("aliases", {})
    aliases = {k.lower(): v for k, v in raw_aliases.items()}
    canonical_map = {k.lower(): k for k in state.skill_counts}

    jobs = collect_new_jobs(cfg["search"], seen_ids)
    logger.info("Found %d new candidate jobs.", len(jobs))

    new_entries: list[str] = []
    newly_added_skills: set[str] = set()

    for job in jobs:
        analysis = analyze_job(job)
        seen_ids.add(job.job_id)
        if not analysis:
            continue

        job_skills: list[str] = []
        job_new_skills: list[str] = []

        for raw_skill in analysis.skills:
            if not raw_skill.strip():
                continue
            canonical = normalize_skill(raw_skill, aliases, canonical_map)
            key = canonical.lower()

            if key not in canonical_map:
                canonical_map[key] = canonical
                state.skill_counts[canonical] = 1
                newly_added_skills.add(canonical)
                job_new_skills.append(canonical)
            else:
                existing_name = canonical_map[key]
                state.skill_counts[existing_name] += 1

            job_skills.append(canonical_map[key])

        new_entries.append(format_job_entry(job, analysis, job_skills, job_new_skills))

    if dry_run:
        logger.info("Dry run complete: %d entries generated without saving.", len(new_entries))
        for entry in new_entries[:2]:
            print(entry)
        return

    if new_entries or not readme_path.exists():
        render_readme(
            readme_path=readme_path,
            archive_dir=archive_dir,
            skill_counts=state.skill_counts,
            newly_added_skills=newly_added_skills,
            new_entries=new_entries,
            max_entries=out_cfg.get("max_readme_entries", 40),
        )
        state.seen_job_ids = sorted(seen_ids)
        state.last_updated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(state.model_dump_json(indent=2), encoding="utf-8")
        logger.info(
            "Updated README.md with %d roles and %d new skills.",
            len(new_entries),
            len(newly_added_skills),
        )
    else:
        logger.info("No new matching jobs to commit.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Career Radar job-to-portfolio pipeline.")
    parser.add_argument("--config", type=Path, default=Path("config/radar.yaml"))
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run without writing state or README",
    )
    args = parser.parse_args()
    run_pipeline(args.config, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
