
import os
import hmac
from flask import Flask, request, jsonify
from dotenv import load_dotenv
from database import get_connection
import time

load_dotenv()

app = Flask(__name__)

API_SECRET = os.getenv("NOTIFICATION_API_SECRET")
CLAIM_TIMEOUT_SECONDS = 300


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

def authenticate_request():
    supplied_secret = request.headers.get(
        "x-notification-api-secret", ""
    )

    if not API_SECRET or not supplied_secret:
        return False

    return hmac.compare_digest(
        supplied_secret,
        API_SECRET
    )


def require_auth():
    if not authenticate_request():
        return jsonify({
            "success": False,
            "error": "Unauthorized"
        }), 401

    return None


# --------------------------------------------------
# REQUEST VALIDATION
# --------------------------------------------------

def get_request_data():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return None, jsonify({
            "success": False,
            "error": "A valid JSON object is required."
        }), 400

    job_id = data.get("job_id")

    # Reject booleans.
    if isinstance(job_id, bool):
        return None, jsonify({
            "success": False,
            "error": "job_id must be a positive integer."
        }), 400

    # Accept numeric strings and convert them to integers.
    if isinstance(job_id, str):
        job_id = job_id.strip()

        if not job_id.isdigit():
            return None, jsonify({
                "success": False,
                "error": "job_id must be a positive integer."
            }), 400

        job_id = int(job_id)

    # Final validation.
    if not isinstance(job_id, int) or job_id <= 0:
        return None, jsonify({
            "success": False,
            "error": "job_id must be a positive integer."
        }), 400

    data["job_id"] = job_id

    return data, None, None


def get_attempt_number(data):
    attempt = data.get("attempt")

    if isinstance(attempt, bool):
        return None

    if isinstance(attempt, str):
        attempt = attempt.strip()

        if not attempt.isdigit():
            return None

        attempt = int(attempt)

    if not isinstance(attempt, int) or attempt <= 0:
        return None

    return attempt


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.route("/health", methods=["GET"])
def health():
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()

        return jsonify({
            "success": True,
            "api": "running",
            "database": "connected"
        }), 200

    except Exception:
        app.logger.exception("Health check failed")

        return jsonify({
            "success": False,
            "api": "running",
            "database": "disconnected"
        }), 503

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()


# --------------------------------------------------
# CLAIM NOTIFICATION
# --------------------------------------------------


@app.route("/claim", methods=["POST"])
def claim_notification():
    auth_error = require_auth()

    if auth_error:
        return auth_error

    data, error_response, status_code = get_request_data()

    if error_response:
        return error_response, status_code

    job_id = data["job_id"]

    # Retry deadlocks and lock timeouts using fresh transactions.
    max_retries = 3

    for retry_number in range(max_retries):
        conn = None
        cursor = None

        try:
            conn = get_connection()
            conn.start_transaction()

            cursor = conn.cursor(dictionary=True)

            # Lock the job row to serialize claims for this job.
            cursor.execute(
                """
                SELECT id
                FROM jobs
                WHERE id = %s
                FOR UPDATE
                """,
                (job_id,)
            )

            job = cursor.fetchone()

            if not job:
                conn.rollback()

                return jsonify({
                    "success": False,
                    "error": "Job not found."
                }), 404

            # Lock existing delivery record.
            cursor.execute(
                """
                SELECT
                    job_id,
                    status,
                    attempts,
                    claimed_at,
                    TIMESTAMPDIFF(
                        SECOND,
                        claimed_at,
                        NOW()
                    ) AS claim_age_seconds
                FROM notification_delivery
                WHERE job_id = %s
                FOR UPDATE
                """,
                (job_id,)
            )

            delivery = cursor.fetchone()

            # First claim.
            if not delivery:
                cursor.execute(
                    """
                    INSERT INTO notification_delivery (
                        job_id,
                        status,
                        attempts,
                        claimed_at
                    )
                    VALUES (%s, 'PROCESSING', 1, NOW())
                    """,
                    (job_id,)
                )

                conn.commit()

                return jsonify({
                    "success": True,
                    "job_id": job_id,
                    "result": "CLAIMED",
                    "attempt": 1
                }), 200

            # Never send a job already marked as SENT.
            if delivery["status"] == "SENT":
                conn.commit()

                return jsonify({
                    "success": True,
                    "job_id": job_id,
                    "result": "ALREADY_SENT",
                    "attempt": delivery["attempts"]
                }), 200

            # Check whether the existing claim has expired.
            claim_is_stale = (
                delivery["claimed_at"] is None
                or delivery["claim_age_seconds"] is None
                or delivery["claim_age_seconds"] >= CLAIM_TIMEOUT_SECONDS
            )

            if not claim_is_stale:
                conn.commit()

                return jsonify({
                    "success": True,
                    "job_id": job_id,
                    "result": "BUSY",
                    "attempt": delivery["attempts"]
                }), 200

            # Reclaim an expired or released notification.
            new_attempt = delivery["attempts"] + 1

            cursor.execute(
                """
                UPDATE notification_delivery
                SET
                    attempts = %s,
                    claimed_at = NOW(),
                    last_error = NULL
                WHERE job_id = %s
                  AND status = 'PROCESSING'
                """,
                (new_attempt, job_id)
            )

            conn.commit()

            return jsonify({
                "success": True,
                "job_id": job_id,
                "result": "CLAIMED",
                "attempt": new_attempt
            }), 200

        except Exception as exc:
            if conn:
                conn.rollback()

            error_number = getattr(exc, "errno", None)

            if error_number in (1213, 1205):
                app.logger.warning(
                    "Claim transaction retry %s/%s for job %s: MySQL error %s",
                    retry_number + 1,
                    max_retries,
                    job_id,
                    error_number
                )

                if retry_number < max_retries - 1:
                    time.sleep(0.2 * (retry_number + 1))
                    continue

                app.logger.error(
                    "Claim retries exhausted for job %s",
                    job_id
                )

                return jsonify({
                    "success": False,
                    "error": "Database temporarily busy. Please retry."
                }), 503

            app.logger.exception(
                "Notification claim failed for job %s",
                job_id
            )

            return jsonify({
                "success": False,
                "error": "Unable to claim notification."
            }), 500

        finally:
            if cursor:
                cursor.close()

            if conn:
                conn.close()

    return jsonify({
        "success": False,
        "error": "Unable to claim notification after retries."
    }), 503



# --------------------------------------------------
# MARK NOTIFICATION AS SENT
# --------------------------------------------------

@app.route("/sent", methods=["POST"])
def mark_notification_sent():
    auth_error = require_auth()

    if auth_error:
        return auth_error

    data, error_response, status_code = get_request_data()

    if error_response:
        return error_response, status_code

    attempt = get_attempt_number(data)

    if attempt is None:
        return jsonify({
            "success": False,
            "error": "A positive integer attempt is required."
        }), 400

    job_id = data["job_id"]

    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE notification_delivery
            SET
                status = 'SENT',
                sent_at = NOW(),
                last_error = NULL
            WHERE job_id = %s
              AND status = 'PROCESSING'
              AND attempts = %s
              AND claimed_at IS NOT NULL
            """,
            (job_id, attempt)
        )

        if cursor.rowcount != 1:
            conn.rollback()

            return jsonify({
                "success": False,
                "error": "No matching active claim. It may have expired or changed."
            }), 409

        conn.commit()

        return jsonify({
            "success": True,
            "job_id": job_id,
            "attempt": attempt,
            "result": "SENT"
        }), 200

    except Exception:
        if conn:
            conn.rollback()

        app.logger.exception("Mark sent failed")

        return jsonify({
            "success": False,
            "error": "Unable to mark notification as sent."
        }), 500

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()


# --------------------------------------------------
# RECORD DELIVERY FAILURE
# --------------------------------------------------

@app.route("/failed", methods=["POST"])
def mark_notification_failed():
    auth_error = require_auth()

    if auth_error:
        return auth_error

    data, error_response, status_code = get_request_data()

    if error_response:
        return error_response, status_code

    attempt = get_attempt_number(data)

    if attempt is None:
        return jsonify({
            "success": False,
            "error": "A positive integer attempt is required."
        }), 400

    job_id = data["job_id"]

    error_message = str(
        data.get("error", "Unknown delivery failure")
    )[:5000]

    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE notification_delivery
            SET
                claimed_at = NULL,
                last_error = %s
            WHERE job_id = %s
              AND status = 'PROCESSING'
              AND attempts = %s
              AND claimed_at IS NOT NULL
            """,
            (error_message, job_id, attempt)
        )

        if cursor.rowcount != 1:
            conn.rollback()

            return jsonify({
                "success": False,
                "error": "No matching active claim. It may have expired or changed."
            }), 409

        conn.commit()

        return jsonify({
            "success": True,
            "job_id": job_id,
            "attempt": attempt,
            "result": "FAILURE_RECORDED"
        }), 200

    except Exception:
        if conn:
            conn.rollback()

        app.logger.exception("Failure recording failed")

        return jsonify({
            "success": False,
            "error": "Unable to record notification failure."
        }), 500

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()



# --------------------------------------------------
# MARK JOB APPLICATION AS SENT
# --------------------------------------------------

@app.route("/application-sent", methods=["POST"])
def mark_application_sent():
    auth_error = require_auth()

    if auth_error:
        return auth_error

    data, error_response, status_code = get_request_data()

    if error_response:
        return error_response, status_code

    job_id = data["job_id"]

    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO applications (
                job_id,
                approval_status,
                application_status,
                applied_at
            )
            VALUES (%s, 'APPROVED', 'SENT', NOW())
            ON DUPLICATE KEY UPDATE
                approval_status = 'APPROVED',
                application_status = 'SENT',
                applied_at = NOW()
            """,
            (job_id,)
        )

        conn.commit()

        return jsonify({
            "success": True,
            "job_id": job_id,
            "application_status": "SENT"
        }), 200

    except Exception:
        if conn:
            conn.rollback()

        app.logger.exception("Application status update failed")

        return jsonify({
            "success": False,
            "error": "Unable to update application status."
        }), 500

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()


# --------------------------------------------------
# MARK JOB APPLICATION AS REJECTED
# --------------------------------------------------

@app.route("/application-rejected", methods=["POST"])
def mark_application_rejected():
    auth_error = require_auth()

    if auth_error:
        return auth_error

    data, error_response, status_code = get_request_data()

    if error_response:
        return error_response, status_code

    job_id = data["job_id"]

    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Do not overwrite a successfully sent application if an old or
        # duplicate rejection response is received later.
        cursor.execute(
            """
            INSERT INTO applications (
                job_id,
                approval_status,
                application_status,
                applied_at
            )
            VALUES (%s, 'REJECTED', 'NOT_SENT', NULL)
            ON DUPLICATE KEY UPDATE
                approval_status = IF(
                    application_status = 'SENT',
                    'APPROVED',
                    'REJECTED'
                ),
                application_status = IF(
                    application_status = 'SENT',
                    'SENT',
                    'NOT_SENT'
                ),
                applied_at = IF(
                    application_status = 'SENT',
                    applied_at,
                    NULL
                )
            """,
            (job_id,)
        )

        conn.commit()

        return jsonify({
            "success": True,
            "job_id": job_id,
            "approval_status": "REJECTED"
        }), 200

    except Exception:
        if conn:
            conn.rollback()

        app.logger.exception("Application rejection update failed")

        return jsonify({
            "success": False,
            "error": "Unable to update application rejection status."
        }), 500

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5001,
        debug=False
    )