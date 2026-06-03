"""IMAP email fetching module with MIME parsing."""
import logging
from datetime import datetime
from email import message_from_bytes
from email.header import decode_header
from io import BytesIO
from typing import Optional

import imaplib2
from bs4 import BeautifulSoup

from config.settings import settings

# Configure verbose logging for IMAP debugging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)
imap_logger = logging.getLogger("imaplib2")
imap_logger.setLevel(logging.DEBUG)

def _get_logger():
    """Return a logger instance for this module."""
    return logging.getLogger(__name__)


def _extract_body_snippet(msg) -> str:
    """
    Extract the first 600 characters of plain text from an email message.

    Prefers text/plain parts. If only text/html is available,
    parses HTML with BeautifulSoup and extracts text.
    """
    plain_text_parts = []
    html_content = None

    for part in msg.walk():
        content_type = part.get_content_type()
        charset = part.get_charset() or "utf-8"

        if content_type == "text/plain":
            payload = part.get_payload(decode=True)
            if payload:
                plain_text_parts.append(payload.decode(charset, errors="replace"))
        elif content_type == "text/html" and html_content is None:
            payload = part.get_payload(decode=True)
            if payload:
                html_content = payload.decode(charset, errors="replace")

    if plain_text_parts:
        text = "\n".join(plain_text_parts)
    elif html_content is not None:
        soup = BeautifulSoup(html_content, "html.parser")
        text = soup.get_text(separator=" ")
    else:
        text = ""

    text = " ".join(text.split())
    return text[:600]


def _decode_header_value(raw: str) -> str:
    """Decode a MIME header value (e.g. subject, from)."""
    decoded_parts = decode_header(raw)
    result = ""
    for part, charset in decoded_parts:
        if isinstance(part, bytes):
            result += part.decode(charset or "utf-8", errors="replace")
        else:
            result += part
    return result.strip()


def _parse_date_to_iso8601(date_str: str) -> str:
    """Parse an email date header to an ISO-8601 string."""
    # email.utils.parsedate_to_datetime handles RFC 2822 dates
    from email.utils import parsedate_to_datetime

    try:
        dt = parsedate_to_datetime(date_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.now().astimezone().tzinfo)
        return dt.isoformat()
    except (TypeError, ValueError):
        return datetime.now().astimezone().isoformat()
    

def list_folders() -> list[str]:
    conn = imaplib2.IMAP4_SSL(settings.IMAP_SERVER, settings.IMAP_PORT)
    try:
        conn.login(settings.IMAP_USER, settings.IMAP_APP_PASSWORD)
        status, folders = conn.list()
        for f in folders:
            print(f.decode())
        return [f.decode() for f in folders]
    finally:
        conn.logout()


def fetch_emails(since_date: datetime | None = None) -> list[dict]:
    """
    Fetch emails from the configured IMAP server.

    Args:
        since_date: If provided, only fetch emails on/after this date.
                    Defaults to fetching ALL messages.

    Returns:
        List of dicts with keys: message_id, date, sender, subject, body_snippet
    """
    log = _get_logger()
    
    # Establish connection with verbose logging
    log.info(f"Connecting to IMAP server: {settings.IMAP_SERVER}:{settings.IMAP_PORT}")
    conn = imaplib2.IMAP4_SSL(settings.IMAP_SERVER, settings.IMAP_PORT)
    log.info("Connection established successfully")
    
    try:
        # Login with verbose logging
        log.info(f"Attempting login as user: {settings.IMAP_USER}")
        conn.login(settings.IMAP_USER, settings.IMAP_APP_PASSWORD)
        log.info("Login successful")
        
        # Select folder with verbose logging
        log.info(f"Selecting folder: {settings.IMAP_FOLDERS}")
        status, data = conn.select(settings.IMAP_FOLDERS)
        if status != "OK":
            log.error(f"Failed to select folder '{settings.IMAP_FOLDERS}': {data}")
            raise RuntimeError(f"Could not select IMAP folder: {settings.IMAP_FOLDERS}")
        log.info(f"Folder selected successfully, {data[0].decode()} messages")

        if since_date is None:
            search_criteria = "ALL"
            log.info("Searching for all emails")
        else:
            date_str = since_date.strftime("%d-%b-%Y")
            search_criteria = f'SINCE "{date_str}"'
            log.info(f"Searching for emails since: {date_str}")

        # Search with verbose logging
        log.debug(f"Search criteria: {search_criteria}")
        status, msg_ids = conn.search("UTF-8", search_criteria)
        log.info(f"Search status: {status}, found {len(msg_ids)} messages")
        
        if status != "OK":
            log.warning(f"Search failed with status: {status}, msg_ids: {msg_ids}")
            return []

        results = []
        for num in msg_ids[0].split():
            log.debug(f"Fetching message: {num}")
            status, raw = conn.fetch(num, "(RFC822)")
            if status != "OK":
                log.warning(f"Failed to fetch message {num}: {status}")
                continue

            raw_msg = raw[0][1]
            email_msg = message_from_bytes(raw_msg)

            # Extract message_id (strip angle brackets)
            msg_id = email_msg.get("Message-ID", "")
            if msg_id.startswith("<") and msg_id.endswith(">"):
                msg_id = msg_id[1:-1]

            # Extract date
            date_str = email_msg.get("Date", "")
            date_iso = _parse_date_to_iso8601(date_str)

            # Extract sender
            sender = _decode_header_value(email_msg.get("From", ""))

            # Extract subject
            subject = _decode_header_value(email_msg.get("Subject", ""))

            # Extract body snippet
            body_snippet = _extract_body_snippet(email_msg)

            results.append(
                {
                    "message_id": msg_id,
                    "date": date_iso,
                    "sender": sender,
                    "subject": subject,
                    "body_snippet": body_snippet,
                }
            )
            log.debug(f"Processed email from {sender}: {subject}")

        log.info(f"Successfully fetched {len(results)} emails")
        return results
    except Exception as e:
        log.error(f"Error fetching emails: {e}", exc_info=True)
        raise
    finally:
        log.info("Closing IMAP connection")
        conn.logout()
