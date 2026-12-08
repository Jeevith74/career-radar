import json
import logging
import os

import requests
from pydantic import ValidationError
from tenacity import retry, stop_after_attempt, wait_exponential

from career_radar.models import JobPosting, RoleAnalysis

logger = logging.getLogger(__name__)
DEFAULT_BASE_URL = "http://localhost:11434/v1/chat/completions"
DEFAULT_MODEL = "qwen2.5:3b"


def normalize_skill(
    raw_skill: str,
    aliases: dict[str, str],
    canonical_map: dict[str, str],
) -> str:
    cleaned = raw_skill.strip()
    key = cleaned.lower()
    if key in aliases:
        return aliases[key]
    if key in canonical_map:
        return canonical_map[key]
    return cleaned


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=2, max=15),
    reraise=True,
)
def _call_llm(prompt: str, base_url: str, api_key: str, model: str) -> str:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "Output strictly valid JSON matching the user schema.",
            },
            {"role": "user", "content": prompt},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
    }
    response = requests.post(base_url, headers=headers, json=payload, timeout=120)
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def analyze_job(job: JobPosting) -> RoleAnalysis | None:
    base_url = os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL)
    api_key = os.getenv("LLM_API_KEY", "ollama")
    model = os.getenv("LLM_MODEL", DEFAULT_MODEL)

    prompt = f"""
Analyze this job posting for '{job.title}' at '{job.company}' ({job.location}).
Extract and synthesize strictly in JSON:
1. "skills": Concrete technical tools, languages, frameworks, and cloud services.
2. "responsibilities": 3 concise action-oriented bullets describing the ACTUAL
   day-to-day technical deliverables (skip generic HR boilerplate).
3. "project_blueprint": 1 end-to-end portfolio project idea simulating these
   responsibilities: [Data Source] -> [Core Processing/Model] -> [Deployable Deliverable].
4. "competitive_edge": 1 concrete production-grade addition (e.g., Dockerized API,
   CI/CD, data drift monitoring, automated schema validation, query optimization)
   that beats typical applicants who only submit static scripts or notebooks.

JSON Schema:
{{
  "skills": ["Python", "SQL"],
  "responsibilities": ["Build...", "Automate...", "Analyze..."],
  "project_blueprint": "Ingest X -> Process with Y -> Serve via Z...",
  "competitive_edge": "Add automated schema validation and..."
}}

Job Description:
{job.description[:4000]}
"""
    try:
        raw_json = _call_llm(prompt, base_url, api_key, model)
        return RoleAnalysis.model_validate(json.loads(raw_json))
    except (requests.RequestException, json.JSONDecodeError, ValidationError) as exc:
        logger.warning("Analysis failed for %s (%s): %s", job.title, job.job_id, exc)
        return None
