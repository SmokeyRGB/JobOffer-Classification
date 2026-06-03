"""Main pipeline orchestration module for job offer classification."""

import argparse
import logging
from datetime import datetime

from config.settings import settings

from src import email_fetcher, storage
from src.classifier import classify_email


def run_pipeline(since_date: datetime | None = None) -> None:
    """
    Execute the full classification pipeline.

    1. Initialize the database.
    2. Fetch emails via IMAP.
    3. Classify each email and persist the result.
    4. Log a summary.
    """
    # Configure logging
    logging.basicConfig(
        level=getattr(logging, settings.LOG_LEVEL.upper()),
        format="%(asctime)s - %(levelname)s - %(message)s",
    )
    logger = logging.getLogger(__name__)

    # 1. Initialize database
    storage.init_db()
    logger.info("Database initialized.")

    # 2. Fetch emails
    emails = email_fetcher.fetch_emails(since_date)
    logger.info(f"Fetched {len(emails)} emails.")

    # Counters for summary
    total_fetched = len(emails)
    skipped_duplicates = 0
    not_job_offers = 0
    classified = 0
    low_confidence = 0

    # 3. Process each email
    for email in emails:
        message_id = email["message_id"]

        # Skip duplicates
        if storage.is_known_message(message_id):
            logger.warning(f"Skipping known message: {message_id}")
            skipped_duplicates += 1
            continue

        # Insert email record
        email_id = storage.insert_email(
            message_id=message_id,
            date=email["date"],
            sender=email["sender"],
            subject=email["subject"],
            body_snippet=email["body_snippet"],
        )
        logger.info(f"Processing email from {email['sender']}: {email['subject']}")

        # Classify
        result = classify_email(email["subject"], email["body_snippet"])

        # Store raw LLM response (as JSON string)
        raw_json_string = result.json()
        storage.update_raw_llm_response(email_id, raw_json_string)

        # Non-job-offer emails: stored but no classification row
        if not result.is_job_offer:
            logger.info(f"Email {email_id} is not a job offer; skipping classification.")
            not_job_offers += 1
            continue

        # Low confidence warning
        if result.confidence < settings.CLASSIFICATION_CONFIDENCE_THRESHOLD:
            logger.warning(
                f"Low confidence ({result.confidence:.2f}) for email {email_id}: "
                f"level={result.level}, category={result.category}"
            )
            low_confidence += 1

        # Insert classification
        storage.insert_classification(
            email_id=email_id,
            level=result.level,
            category=result.category,
            confidence=result.confidence,
        )
        classified += 1
        logger.info(f"Email {email_id} classified as {result.level} / {result.category}.")

    # 4. Summary
    logger.info("=" * 50)
    logger.info("Pipeline summary:")
    logger.info(f"  Total fetched:      {total_fetched}")
    logger.info(f"  Skipped (duplicate):{skipped_duplicates}")
    logger.info(f"  Not job offers:     {not_job_offers}")
    logger.info(f"  Classified:         {classified}")
    logger.info(f"  Low confidence:     {low_confidence}")
    logger.info("=" * 50)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Job Offer Classification Pipeline")
    parser.add_argument(
        "--since",
        type=str,
        default=None,
        help="Only process emails since this date (YYYY-MM-DD)",
    )
    args = parser.parse_args()

    since_date = None
    if args.since:
        since_date = datetime.strptime(args.since, "%Y-%m-%d")

    run_pipeline(since_date)
