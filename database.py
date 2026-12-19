
import os
import json
import mysql.connector
from dotenv import load_dotenv

load_dotenv()


# ============================================================
# 1. DATABASE CONNECTION
# ============================================================

def get_connection():
    """Create and return a MySQL database connection."""

    try:
        return mysql.connector.connect(
            host=os.getenv("MYSQL_HOST"),
            user=os.getenv("MYSQL_USER"),
            password=os.getenv("MYSQL_PASSWORD"),
            database=os.getenv("MYSQL_DATABASE")
        )

    except mysql.connector.Error as error:
        print("Database connection error:", error)
        return None


# ============================================================
# 2. PREPARE JOB DATA
# ============================================================

def _prepare_job_values(
    job_data,
    channel_id,
    message_id,
    original_post,
    posted_at=None
):
    """Prepare values for one job opportunity."""

    return (
        channel_id,
        message_id,
        job_data.get("opportunity_index", 1),
        job_data.get("company"),
        job_data.get("role"),
        job_data.get("location"),
        job_data.get("work_mode"),
        job_data.get("contact_email"),
        json.dumps(job_data.get("eligible_batches", [])),
        json.dumps(job_data.get("skills_match", [])),
        job_data.get("role_match"),
        job_data.get("location_preference"),
        job_data.get("decision", "REVIEW"),
        job_data.get("reason"),
        original_post,
        job_data.get("opportunity_text", original_post),
        posted_at
    )


# ============================================================
# 3. INSERT JOB QUERY
# ============================================================

INSERT_QUERY = """
    INSERT IGNORE INTO jobs (
        telegram_channel_id,
        telegram_message_id,
        opportunity_index,
        company,
        role,
        location,
        work_mode,
        contact_email,
        eligible_batches,
        skills_match,
        role_match,
        location_preference,
        decision,
        reason,
        original_post,
        opportunity_text,
        posted_at
    )
    VALUES (
        %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s,
        %s, %s
    )
"""


# ============================================================
# 4. SAVE JOBS + CREATE NOTIFICATION OUTBOX RECORDS
# ============================================================

def save_jobs_batch(
    opportunities,
    channel_id,
    message_id,
    original_post,
    posted_at=None
):
    """
    Save all opportunities from one Telegram message.

    Newly inserted ACCEPT and REVIEW jobs are added to
    notification_outbox in the same transaction.

    If any database operation fails, everything rolls back.
    """

    if not opportunities:
        print("No opportunities to save.")
        return 0

    connection = get_connection()

    if connection is None:
        raise RuntimeError("Could not connect to MySQL.")

    cursor = None
    inserted_count = 0
    queued_count = 0

    try:
        cursor = connection.cursor()

        for job in opportunities:

            values = _prepare_job_values(
                job,
                channel_id,
                message_id,
                original_post,
                posted_at
            )

            cursor.execute(INSERT_QUERY, values)

            # Skip duplicate jobs.
            if cursor.rowcount != 1:
                continue

            inserted_count += 1
            job_id = cursor.lastrowid

            decision = str(
                job.get("decision", "REVIEW")
            ).upper()

            # Only ACCEPT and REVIEW jobs need notifications.
            if decision in ("ACCEPT", "REVIEW"):

                cursor.execute(
                    """
                    INSERT INTO notification_outbox (
                        job_id,
                        status
                    )
                    VALUES (%s, 'PENDING')
                    """,
                    (job_id,)
                )

                queued_count += 1

        # Commit jobs and outbox records together.
        connection.commit()

        print(
            f"Telegram message {message_id}: "
            f"{inserted_count} new opportunities saved, "
            f"{len(opportunities) - inserted_count} duplicates skipped."
        )

        print(
            f"Notification records created: {queued_count}"
        )

        return inserted_count

    except mysql.connector.Error as error:

        connection.rollback()

        print("Database transaction failed:", error)

        raise RuntimeError(
            "Could not save jobs and notification records."
        ) from error

    finally:

        if cursor:
            cursor.close()

        connection.close()


# ============================================================
# 5. SAVE ONE JOB (BACKWARD COMPATIBILITY)
# ============================================================

def save_job(
    job_data,
    channel_id,
    message_id,
    original_post,
    posted_at=None
):
    """Save one opportunity using the batch function."""

    inserted = save_jobs_batch(
        opportunities=[job_data],
        channel_id=channel_id,
        message_id=message_id,
        original_post=original_post,
        posted_at=posted_at
    )

    return inserted == 1


# ============================================================
# 6. CHECK TELEGRAM MESSAGE DUPLICATES
# ============================================================

def job_exists(channel_id, message_id):
    """Check whether any opportunity from a Telegram post exists."""

    connection = get_connection()

    if connection is None:
        raise RuntimeError("Could not connect to MySQL.")

    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            SELECT 1
            FROM jobs
            WHERE telegram_channel_id = %s
              AND telegram_message_id = %s
            LIMIT 1
        """

        cursor.execute(query, (channel_id, message_id))

        return cursor.fetchone() is not None

    except mysql.connector.Error as error:

        raise RuntimeError(
            f"Database lookup failed: {error}"
        ) from error

    finally:

        if cursor:
            cursor.close()

        connection.close()


# ============================================================
# 7. FETCH JOBS FOR LEGACY NOTIFICATION USE
# ============================================================

def get_jobs_for_notification(channel_id, message_id):
    """Fetch ACCEPT and REVIEW jobs from one Telegram message."""

    connection = get_connection()

    if connection is None:
        raise RuntimeError("Could not connect to MySQL.")

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                id AS job_id,
                telegram_channel_id,
                telegram_message_id,
                opportunity_index,
                company,
                role,
                location,
                work_mode,
                contact_email,
                eligible_batches,
                skills_match,
                decision,
                reason,
                match_score,
                score_breakdown,
                opportunity_text,
                posted_at
            FROM jobs
            WHERE telegram_channel_id = %s
              AND telegram_message_id = %s
              AND decision IN ('ACCEPT', 'REVIEW')
            ORDER BY opportunity_index
        """

        cursor.execute(query, (channel_id, message_id))

        return cursor.fetchall()

    except mysql.connector.Error as error:

        raise RuntimeError(
            f"Could not fetch notification jobs: {error}"
        ) from error

    finally:

        if cursor:
            cursor.close()

        connection.close()


# ============================================================
# 8. FETCH PENDING NOTIFICATIONS
# ============================================================

def get_pending_notifications(limit=50):
    """
    Fetch notifications that are pending and due for delivery.

    Only jobs whose retry time has arrived are returned.
    """

    if not isinstance(limit, int) or limit < 1:
        raise ValueError("Limit must be a positive integer.")

    connection = get_connection()

    if connection is None:
        raise RuntimeError("Could not connect to MySQL.")

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                o.id AS notification_id,
                o.job_id,
                o.status,
                o.attempts,
                o.next_attempt_at,

                j.telegram_channel_id,
                j.telegram_message_id,
                j.opportunity_index,
                j.company,
                j.role,
                j.location,
                j.work_mode,
                j.contact_email,
                j.eligible_batches,
                j.skills_match,
                j.decision,
                j.reason,
                j.match_score,
                j.score_breakdown,
                j.opportunity_text,
                j.posted_at

            FROM notification_outbox o

            INNER JOIN jobs j
                ON o.job_id = j.id

            WHERE o.status = 'PENDING'
              AND o.next_attempt_at <= NOW()

            ORDER BY o.created_at ASC, o.id ASC

            LIMIT %s
        """

        cursor.execute(query, (limit,))

        return cursor.fetchall()

    except mysql.connector.Error as error:

        raise RuntimeError(
            f"Could not fetch pending notifications: {error}"
        ) from error

    finally:

        if cursor:
            cursor.close()

        connection.close()


# ============================================================
# 9. RECORD A NOTIFICATION ATTEMPT
# ============================================================

def mark_notification_attempt(job_id):
    """
    Record a delivery attempt before calling the webhook.

    Retry schedule:
    1 minute, 2 minutes, 4 minutes, 8 minutes,
    16 minutes, 32 minutes, then every 60 minutes.
    """

    connection = get_connection()

    if connection is None:
        raise RuntimeError("Could not connect to MySQL.")

    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            UPDATE notification_outbox

            SET
                next_attempt_at = DATE_ADD(
                    NOW(),
                    INTERVAL
                    CASE
                        WHEN attempts < 6
                            THEN POW(2, attempts)
                        ELSE 60
                    END MINUTE
                ),

                last_attempt_at = NOW(),
                attempts = attempts + 1,
                last_error = NULL

            WHERE job_id = %s
              AND status = 'PENDING'
        """

        cursor.execute(query, (job_id,))

        if cursor.rowcount != 1:
            raise RuntimeError(
                f"Notification {job_id} is not pending."
            )

        connection.commit()

    except Exception as error:

        connection.rollback()
        raise

    finally:

        if cursor:
            cursor.close()

        connection.close()


# ============================================================
# 10. MARK NOTIFICATION AS SENT
# ============================================================

def mark_notification_sent(job_id):
    """Mark a successfully delivered notification as SENT."""

    connection = get_connection()

    if connection is None:
        raise RuntimeError("Could not connect to MySQL.")

    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            UPDATE notification_outbox

            SET
                status = 'SENT',
                sent_at = NOW(),
                last_error = NULL

            WHERE job_id = %s
              AND status = 'PENDING'
        """

        cursor.execute(query, (job_id,))

        if cursor.rowcount != 1:
            raise RuntimeError(
                f"Could not mark notification {job_id} as SENT."
            )

        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:

        if cursor:
            cursor.close()

        connection.close()


# ============================================================
# 11. RECORD NOTIFICATION FAILURE
# ============================================================

def mark_notification_failed(job_id, error_message):
    """
    Record a delivery failure.

    The notification remains PENDING.
    Its next_attempt_at was already scheduled by
    mark_notification_attempt().
    """

    connection = get_connection()

    if connection is None:
        raise RuntimeError("Could not connect to MySQL.")

    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            UPDATE notification_outbox

            SET last_error = %s

            WHERE job_id = %s
              AND status = 'PENDING'
        """

        cursor.execute(
            query,
            (str(error_message)[:5000], job_id)
        )

        if cursor.rowcount != 1:
            raise RuntimeError(
        f"Could not record failure for notification {job_id}."
        )

        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:

        if cursor:
            cursor.close()

        connection.close()
