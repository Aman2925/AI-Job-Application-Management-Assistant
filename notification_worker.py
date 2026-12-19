
import os
import json
import requests

from dotenv import load_dotenv

from database import (
    get_pending_notifications,
    mark_notification_attempt,
    mark_notification_sent,
    mark_notification_failed
)

load_dotenv()

WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL")
WEBHOOK_SECRET = os.getenv("N8N_WEBHOOK_SECRET")

BATCH_SIZE = 50
REQUEST_TIMEOUT = 30


def convert_datetime(value):
    """Convert Python datetime objects into JSON-safe strings."""

    if hasattr(value, "isoformat"):
        return value.isoformat()

    return value


def prepare_job_payload(job):
    """Prepare one job for n8n."""

    return {
        "job_id": job["job_id"],
        "telegram_channel_id": job["telegram_channel_id"],
        "telegram_message_id": job["telegram_message_id"],
        "opportunity_index": job["opportunity_index"],
        "company": job["company"],
        "role": job["role"],
        "location": job["location"],
        "work_mode": job["work_mode"],
        "contact_email": job["contact_email"],
        "eligible_batches": job["eligible_batches"],
        "skills_match": job["skills_match"],
        "decision": job["decision"],
        "reason": job["reason"],
        "match_score": job["match_score"],
        "score_breakdown": job["score_breakdown"],
        "opportunity_text": job["opportunity_text"],
        "posted_at": convert_datetime(job["posted_at"])
    }


def send_notification(job):
    """Send one job notification to the n8n webhook."""

    payload = {
        "source": "python_notification_worker",
        "event": "new_jobs_discovered",
        "jobs_count": 1,
        "jobs": [
            prepare_job_payload(job)
        ]
    }

    headers = {
        "x-job-assistant-secret": WEBHOOK_SECRET
    }

    response = requests.post(
        WEBHOOK_URL,
        json=payload,
        headers=headers,
        timeout=REQUEST_TIMEOUT
    )

    response.raise_for_status()

    return response


def run_worker():

    if not WEBHOOK_URL or not WEBHOOK_SECRET:
        raise ValueError(
            "N8N_WEBHOOK_URL or N8N_WEBHOOK_SECRET missing."
        )

    print("\nStarting notification worker...")

    jobs = get_pending_notifications(limit=BATCH_SIZE)

    if not jobs:
        print("No pending notifications are due.")
        return

    print(f"Notifications found: {len(jobs)}")

    successful = 0
    failed = 0

    for job in jobs:

        job_id = job["job_id"]

        print(
            f"\nProcessing Job ID: {job_id} | "
            f"{job['company']} | {job['role']}"
        )

        try:
            # Schedule the retry before attempting delivery.
            mark_notification_attempt(job_id)

            # Send notification to n8n.
            send_notification(job)

            # Mark as SENT only after HTTP success.
            mark_notification_sent(job_id)

            successful += 1

            print(f"Job {job_id}: Notification sent successfully.")

        except Exception as error:

            failed += 1

            error_message = str(error)

            print(
                f"Job {job_id}: Notification failed: "
                f"{error_message}"
            )

            try:
                mark_notification_failed(
                    job_id,
                    error_message
                )

            except Exception as database_error:

                print(
                    "Could not record notification failure:",
                    database_error
                )

    print("\n========== WORKER SUMMARY ==========")
    print("Total processed:", len(jobs))
    print("Successful:", successful)
    print("Failed:", failed)
    print("====================================")


if __name__ == "__main__":
    run_worker()
