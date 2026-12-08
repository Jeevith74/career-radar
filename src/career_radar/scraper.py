import logging
import os
import random
import time

import pandas as pd
from jobspy import scrape_jobs
from tenacity import retry, stop_after_attempt, wait_exponential

from career_radar.models import JobPosting

logger = logging.getLogger(__name__)


def is_target_seniority(title: str, excluded_keywords: list[str]) -> bool:
    title_lower = title.lower()
    return not any(kw.lower() in title_lower for kw in excluded_keywords)


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=4, max=20),
    reraise=True,
)
def _fetch_batch(
    sites: list[str],
    term: str,
    location: str,
    results_wanted: int,
    hours_old: int,
) -> pd.DataFrame:
    proxy_url = os.getenv("PROXY_URL")
    proxies = [proxy_url] if proxy_url else None

    return scrape_jobs(
        site_name=sites,
        search_term=term,
        location=location,
        results_wanted=results_wanted,
        hours_old=hours_old,
        linkedin_fetch_description=True,
        proxies=proxies,
    )


def collect_new_jobs(search_cfg: dict, seen_ids: set[str]) -> list[JobPosting]:
    collected: list[JobPosting] = []
    batch_seen = set(seen_ids)

    sites = search_cfg.get("sites", ["linkedin"])
    terms = search_cfg.get("terms", [])
    locations = search_cfg.get("locations", ["India"])
    hours_old = search_cfg.get("hours_old", 24)
    results_per_term = search_cfg.get("results_per_term", 10)
    excluded = search_cfg.get("exclude_title_keywords", [])

    for location in locations:
        for term in terms:
            logger.info("Scraping '%s' in '%s'...", term, location)
            try:
                df = _fetch_batch(sites, term, location, results_per_term, hours_old)
            except Exception as exc:
                logger.warning("Failed batch '%s' (%s): %s", term, location, exc)
                continue

            if df is None or df.empty:
                continue

            for _, row in df.iterrows():
                url = str(row["job_url"]).strip() if pd.notna(row.get("job_url")) else ""
                raw_id = row["id"] if pd.notna(row.get("id")) else url
                job_id = str(raw_id).strip()

                if not job_id or job_id in batch_seen:
                    continue

                title = str(row.get("title", "Unknown Role")).strip()
                if not is_target_seniority(title, excluded):
                    batch_seen.add(job_id)
                    continue

                desc = str(row["description"]).strip() if pd.notna(row.get("description")) else ""
                if len(desc) < 120:
                    continue

                company = (
                    str(row["company"]).strip()
                    if pd.notna(row.get("company"))
                    else "Unknown Company"
                )
                loc = str(row["location"]).strip() if pd.notna(row.get("location")) else location

                batch_seen.add(job_id)
                collected.append(
                    JobPosting(
                        job_id=job_id,
                        title=title,
                        company=company,
                        location=loc,
                        url=url,
                        description=desc,
                    )
                )

            time.sleep(random.uniform(2.0, 4.5))

    return collected
