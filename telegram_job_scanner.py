
import os
import json
import asyncio
import requests

from datetime import datetime
from dotenv import load_dotenv
from telethon import TelegramClient

from job_filter import extract_jobs, validate_result

from database import (
    save_jobs_batch,
    job_exists,
    get_jobs_for_notification
)


# =========================================================
# CONFIGURATION
# =========================================================

load_dotenv()

API_ID = int(os.getenv("TELEGRAM_API_ID"))
API_HASH = os.getenv("TELEGRAM_API_HASH")

CHANNEL_ID = -1002715063688
POST_LIMIT = 100

client = TelegramClient(
    "job_referral_session",
    API_ID,
    API_HASH
)


# =========================================================
# N8N NOTIFICATION FUNCTION
# =========================================================

def send_jobs_to_n8n(jobs):
    """
    Send newly discovered ACCEPT and REVIEW jobs
    to the authenticated n8n webhook.
    """

    webhook_url = os.getenv("N8N_WEBHOOK_URL")
    webhook_secret = os.getenv("N8N_WEBHOOK_SECRET")

    if not webhook_url or not webhook_secret:
        raise RuntimeError(
            "n8n webhook URL or secret is missing from .env"
        )

    if not jobs:
        print("\nNo eligible jobs to send to n8n.")
        return False

    # Convert datetime objects into JSON-compatible strings.
    for job in jobs:
        for key, value in job.items():
            if isinstance(value, datetime):
                job[key] = value.isoformat()

    payload = {
        "source": "telegram_job_scanner",
        "event": "new_jobs_discovered",
        "jobs_count": len(jobs),
        "jobs": jobs
    }

    headers = {
        "x-job-assistant-secret": webhook_secret
    }

    response = requests.post(
        webhook_url,
        json=payload,
        headers=headers,
        timeout=30
    )

    response.raise_for_status()

    print("\nSuccessfully sent jobs to n8n!")
    print("Jobs sent:", len(jobs))
    print("HTTP Status:", response.status_code)

    return True


# =========================================================
# MAIN SCANNER
# =========================================================

async def main():

    await client.start()

    try:

        channel = await client.get_entity(CHANNEL_ID)

        print(f"\nConnected to: {channel.title}")
        print(f"Scanning latest {POST_LIMIT} posts...\n")

        saved_count = 0
        skipped_count = 0
        failed_count = 0
        opportunities_found = 0

        # Collect only newly inserted eligible jobs.
        new_jobs_for_notification = []

        async for message in client.iter_messages(
            channel,
            limit=POST_LIMIT
        ):

            job_post = message.message

            if not job_post or not job_post.strip():
                continue

            # -------------------------------------------------
            # STEP 1: DUPLICATE CHECK
            # -------------------------------------------------

            try:

                if job_exists(CHANNEL_ID, message.id):

                    print(
                        f"Already processed. "
                        f"Skipping message ID: {message.id}"
                    )

                    skipped_count += 1
                    continue

            except Exception as error:

                print("Database check failed:", error)
                failed_count += 1
                continue

            print("\n" + "=" * 60)
            print("MESSAGE ID:", message.id)
            print("TELEGRAM POST DATE:", message.date)
            print("EXTRACTING OPPORTUNITIES...\n")

            try:

                # -------------------------------------------------
                # STEP 2: EXTRACT OPPORTUNITIES
                # -------------------------------------------------

                opportunities = extract_jobs(job_post)

                if not opportunities:

                    raise ValueError(
                        "No opportunities could be extracted."
                    )

                opportunities_found += len(opportunities)

                print(
                    "OPPORTUNITIES FOUND:",
                    len(opportunities)
                )

                validated_opportunities = []

                # -------------------------------------------------
                # STEP 3: CLASSIFY EACH OPPORTUNITY
                # -------------------------------------------------

                for job_data in opportunities:

                    opportunity_text = job_data.get(
                        "opportunity_text",
                        job_post
                    )

                    if not opportunity_text:

                        raise ValueError(
                            "Opportunity text is missing."
                        )

                    validated_job = validate_result(
                        job_data,
                        opportunity_text
                    )

                    if not validated_job:

                        raise ValueError(
                            f"Validation failed for opportunity "
                            f"{job_data.get('opportunity_index')}."
                        )

                    validated_opportunities.append(
                        validated_job
                    )

                    print(
                        "\nOPPORTUNITY:",
                        job_data.get("opportunity_index")
                    )

                    print(
                        "COMPANY:",
                        validated_job.get("company")
                    )

                    print(
                        "ROLE:",
                        validated_job.get("role")
                    )

                    print(
                        "LOCATION:",
                        validated_job.get("location")
                    )

                    print(
                        "DECISION:",
                        validated_job.get("decision")
                    )

                    print(
                        "REASON:",
                        validated_job.get("reason")
                    )

                posted_at = (
                    message.date.replace(tzinfo=None)
                    if message.date else None
                )

                # -------------------------------------------------
                # STEP 4: SAVE OPPORTUNITIES IN MYSQL
                # -------------------------------------------------

                inserted = save_jobs_batch(
                    opportunities=validated_opportunities,
                    channel_id=CHANNEL_ID,
                    message_id=message.id,
                    original_post=job_post,
                    posted_at=posted_at
                )

                if inserted == len(validated_opportunities):

                    saved_count += inserted

                elif inserted > 0:

                    saved_count += inserted

                    print(
                        "WARNING: Some opportunities were skipped "
                        "during insertion."
                    )

                else:

                    print(
                        "No new opportunities inserted. "
                        "Check duplicates or database errors."
                    )

                    skipped_count += 1
                    continue

                # -------------------------------------------------
                # STEP 5: FETCH NEWLY SAVED ELIGIBLE JOBS
                # -------------------------------------------------

                if inserted > 0:

                    notification_jobs = (
                        get_jobs_for_notification(
                            CHANNEL_ID,
                            message.id
                        )
                    )

                    new_jobs_for_notification.extend(
                        notification_jobs
                    )

                    print(
                        "Eligible jobs collected for n8n:",
                        len(notification_jobs)
                    )

            except Exception as error:

                print("Processing failed:", error)
                failed_count += 1

        # -----------------------------------------------------
        # STEP 6: SEND ALL NEW JOBS TO N8N
        # -----------------------------------------------------

        print("\n" + "=" * 60)
        print("SCANNING COMPLETED")

        print(
            "Opportunities extracted:",
            opportunities_found
        )

        print(
            "New opportunities saved:",
            saved_count
        )

        print(
            "Already processed / skipped:",
            skipped_count
        )

        print(
            "Failed messages:",
            failed_count
        )

        print(
            "Eligible jobs collected:",
            len(new_jobs_for_notification)
        )

        if new_jobs_for_notification:

            try:

                send_jobs_to_n8n(
                    new_jobs_for_notification
                )

            except Exception as error:

                print("\nN8N NOTIFICATION FAILED:", error)

                print(
                    "Jobs are saved in MySQL, but "
                    "their notification was not confirmed."
                )

        else:

            print(
                "\nNo newly discovered eligible jobs "
                "to notify."
            )

    finally:

        await client.disconnect()


# =========================================================
# EXECUTION
# =========================================================

if __name__ == "__main__":

    asyncio.run(main())
