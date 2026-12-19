
import json
from database import get_connection


def format_json(value):
    """Convert MySQL JSON values into readable text."""
    if value is None:
        return "Not specified"

    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return value

    if isinstance(value, list):
        return ", ".join(str(item) for item in value) or "Not specified"

    if isinstance(value, dict):
        return json.dumps(value, indent=2)

    return str(value)


def fetch_pending_jobs():
    """Fetch ACCEPT and REVIEW jobs not yet reviewed."""
    connection = get_connection()

    if connection is None:
        raise RuntimeError("Database connection failed.")

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                j.id,
                j.company,
                j.role,
                j.location,
                j.work_mode,
                j.contact_email,
                j.eligible_batches,
                j.skills_match,
                j.role_match,
                j.decision,
                j.reason,
                j.opportunity_text,
                j.match_score,
                a.approval_status
            FROM jobs j
            LEFT JOIN applications a
                ON j.id = a.job_id
            WHERE j.decision IN ('ACCEPT', 'REVIEW')
              AND a.id IS NULL
            ORDER BY
                CASE j.decision
                    WHEN 'ACCEPT' THEN 1
                    WHEN 'REVIEW' THEN 2
                END,
                j.match_score DESC,
                j.id ASC
        """

        cursor.execute(query)
        return cursor.fetchall()

    finally:
        if cursor:
            cursor.close()
        connection.close()


def display_job(job, position, total):
    """Display one opportunity for manual review."""

    print("\n" + "=" * 75)
    print(f"JOB {position} OF {total}")
    print("=" * 75)

    print(f"Database ID       : {job['id']}")
    print(f"Company           : {job['company'] or 'Not specified'}")
    print(f"Role              : {job['role'] or 'Not specified'}")
    print(f"Location          : {job['location'] or 'Not specified'}")
    print(f"Work Mode         : {job['work_mode'] or 'Not specified'}")
    print(f"Contact Email     : {job['contact_email'] or 'Not specified'}")
    print(f"Original Decision : {job['decision']}")
    print(f"Match Score       : {job['match_score'] if job['match_score'] is not None else 'Not available'}")
    print(f"Role Match        : {job['role_match'] or 'Not specified'}")

    print("\nEligible Batches:")
    print(format_json(job["eligible_batches"]))

    print("\nMatched Skills:")
    print(format_json(job["skills_match"]))

    print("\nClassification Reason:")
    print(job["reason"] or "Not specified")

    print("\nOriginal Opportunity:")
    print("-" * 75)
    print(job["opportunity_text"] or "No opportunity text available.")
    print("-" * 75)


def save_decision(job_id, decision):
    """Save approval or rejection without sending an email."""

    connection = get_connection()

    if connection is None:
        raise RuntimeError("Database connection failed.")

    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            INSERT INTO applications (
                job_id,
                approval_status,
                application_status
            )
            VALUES (%s, %s, 'NOT_SENT')
        """

        cursor.execute(query, (job_id, decision))
        connection.commit()

        print(f"\nDecision saved successfully: {decision}")

    except Exception:
        connection.rollback()
        raise

    finally:
        if cursor:
            cursor.close()
        connection.close()


def main():
    print("\n" + "=" * 75)
    print("         AI JOB APPLICATION MANAGEMENT ASSISTANT")
    print("                  JOB REVIEW MODULE")
    print("=" * 75)

    jobs = fetch_pending_jobs()

    if not jobs:
        print("\nNo unreviewed ACCEPT or REVIEW opportunities found.")
        return

    total = len(jobs)
    approved = 0
    rejected = 0
    skipped = 0

    print(f"\nUnreviewed opportunities available: {total}")

    for index, job in enumerate(jobs, start=1):

        display_job(job, index, total)

        while True:
            choice = input(
                "\nChoose: [A] Approve | [R] Reject | "
                "[S] Skip | [Q] Quit: "
            ).strip().upper()

            if choice in ("A", "R", "S", "Q"):
                break

            print("Invalid choice. Please enter A, R, S or Q.")

        if choice == "A":
            save_decision(job["id"], "APPROVED")
            approved += 1

        elif choice == "R":
            save_decision(job["id"], "REJECTED")
            rejected += 1

        elif choice == "S":
            skipped += 1
            print("Skipped. This job will remain available for review.")

        elif choice == "Q":
            print("\nReview stopped by user.")
            break

    print("\n" + "=" * 75)
    print("                  REVIEW SUMMARY")
    print("=" * 75)
    print(f"Approved : {approved}")
    print(f"Rejected : {rejected}")
    print(f"Skipped  : {skipped}")
    print("=" * 75)
    print("No application emails were sent.")


if __name__ == "__main__":
    main()
