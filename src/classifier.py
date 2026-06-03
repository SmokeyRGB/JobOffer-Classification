import json
import logging
import re
import requests
from tenacity import retry, stop_after_attempt, wait_exponential
from pydantic import BaseModel, Field
from typing import Literal

from config.settings import settings

# Configure verbose logging for classifier debugging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

# Valid levels and categories
VALID_LEVELS = [
    "entry-level",
    "junior",
    "mid-level",
    "senior",
    "working-student",
    "internship",
    "unknown",
]

VALID_CATEGORIES = [
    "AI Engineer",
    "ML Engineer",
    "Data Scientist",
    "Full-Stack Developer",
    "Frontend Developer",
    "Backend Developer",
    "Web Developer",
    "Anwendungsentwickler",
    "DevOps",
    "Mobile Developer",
    "Embedded Developer",
    "unknown",
]


class ClassificationResult(BaseModel):
    """Pydantic model for classification results."""

    level: Literal[
        "entry-level",
        "junior",
        "mid-level",
        "senior",
        "working-student",
        "internship",
        "unknown",
    ] = "unknown"
    category: Literal[
        "AI Engineer",
        "ML Engineer",
        "Data Scientist",
        "Full-Stack Developer",
        "Frontend Developer",
        "Backend Developer",
        "Web Developer",
        "Anwendungsentwickler",
        "DevOps",
        "Mobile Developer",
        "Embedded Developer",
        "unknown",
    ] = "unknown"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    is_job_offer: bool = False


def _strip_markdown_fences(text: str) -> str:
    """Remove markdown code fences (```json ... ```) from a string."""
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
)
def classify_email(subject: str, body_snippet: str) -> ClassificationResult:
    """
    Classify an email using the Ollama OpenAI-compatible endpoint.

    Args:
        subject: Email subject line.
        body_snippet: Truncated email body text.

    Returns:
        ClassificationResult with level, category, confidence, and is_job_offer.
    """
    logger.info(f"Classifying email - Subject: {subject[:50]}...")
    logger.debug(f"Body snippet: {body_snippet[:100]}...")
    
    system_prompt = (
        "You are a classifier for job offer emails received by a software developer "
        "job-seeker. Analyze the subject and body snippet and return ONLY a JSON object."
    )

    user_prompt = f"""\
Classify this email. Return JSON with exactly these keys:
- is_job_offer (bool): true if this is a job offer or recruitment email
- level (string): one of [entry-level, junior, mid-level, senior, working-student, internship, unknown]
- category (string): one of [AI Engineer, ML Engineer, Data Scientist, Full-Stack Developer, Frontend Developer, Backend Developer, Web Developer, Anwendungsentwickler, DevOps, Mobile Developer, Embedded Developer, unknown]
- confidence (float 0-1): your confidence in the level+category classification

If is_job_offer is false, set level and category to 'unknown' and confidence to 0.

Subject: {subject}
Body: {body_snippet}"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    url = f"{settings.OLLAMA_BASE_URL}/v1/chat/completions"
    payload = {
        "model": settings.OLLAMA_MODEL,
        "messages": messages,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
    }

    logger.info(f"Sending classification request to {url}")
    logger.debug(f"Using model: {settings.OLLAMA_MODEL}")
    
    try:
        response = requests.post(url, json=payload, timeout=settings.LLM_TIMEOUT)
        logger.info(f"Classification response status: {response.status_code}")
        response.raise_for_status()
        data = response.json()

        raw_content = data["choices"][0]["message"]["content"]
        logger.debug(f"Raw LLM response: {raw_content[:100]}...")
        
        cleaned_json = _strip_markdown_fences(raw_content)
        logger.debug(f"Cleaned JSON: {cleaned_json[:100]}...")

        try:
            result = ClassificationResult(**json.loads(cleaned_json))
            logger.info(f"Classification result: level={result.level}, category={result.category}, confidence={result.confidence}, is_job_offer={result.is_job_offer}")
            return result
        except Exception as e:
            logger.error(f"Failed to parse classification result: {e}")
            logger.debug(f"Raw content was: {raw_content}")
            return ClassificationResult()
    except requests.exceptions.RequestException as e:
        logger.error(f"Request to LLM failed: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error during classification: {e}")
        raise

