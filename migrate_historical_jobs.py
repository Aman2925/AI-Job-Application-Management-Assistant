
import json
from collections import Counter

from database import get_connection
from job_filter import extract_jobs, validate_result


CHANNEL_ID = -1002715063688

# Explicit confirmation required before database writes.
CONFIRM_MIGRATION = "MIGRATE_105_OPPORTUNITIES"

# Columns shared by existing-row updates and new-row inserts.
DATA_COLUMNS = [
    "company",
    "role",
    "location",
    "work_mode",
    "contact_email",
    "eligible_batches",
    "skills_match",
    "role_match",
    "location_preference",
    "decision",
    "reason",
    "original_post",
    "opportunity_text",
    "posted_at",
    "match_score",
    "score_breakdown",
]

JSON_COLUMNS = {
    "eligible_batches",
    "skills_match",
    "score_breakdown",
}


def prepare_values(job, original_post, posted_at):
    values = {}

    for column in DATA_COLUMNS:
        if column == "original_post":
            value = original_post
        elif column == "posted_at":
            value = posted_at
        else:
            value = job.get(column)

        if column in JSON_COLUMNS:
            value = json.dumps(value if value is not None else [])

        values[column] = value

    return values


def main():

    connection = get_connection()

    if connection is None:
        print("Could not connect to MySQL.")
        return

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # --------------------------------------------------
        # 1. Read all historical posts.
        # --------------------------------------------------

        cursor.execute(
            """
            SELECT
                telegram_channel_id,
                telegram_message_id,
                MAX(original_post) AS original_post,
                MAX(posted_at) AS posted_at
            FROM jobs
            WHERE telegram_channel_id = %s
            GROUP BY telegram_channel_id, telegram_message_id
            ORDER BY telegram_message_id
            """,
            (CHANNEL_ID,)
        )

        messages = cursor.fetchall()

        print("\n" + "=" * 65)
        print("HISTORICAL JOB MIGRATION")
        print("=" * 65)
        print("Telegram posts found:", len(messages))

        # Stage all results in memory before making database changes.
        staged = []
        failed_messages = []

        decision_counts = Counter()
        company_counts = Counter()

        # --------------------------------------------------
        # 2. Extract and validate every opportunity.
        # --------------------------------------------------

        for message in messages:

            message_id = message["telegram_message_id"]
            original_post = message["original_post"]
            posted_at = message["posted_at"]

            print(f"\nProcessing message: {message_id}")

            try:
                if not original_post or not original_post.strip():
                    raise ValueError("Original post is empty.")

                opportunities = extract_jobs(original_post)

                if not opportunities:
                    raise ValueError("No opportunities extracted.")

                cursor.execute(
                    """
                    SELECT opportunity_index
                    FROM jobs
                    WHERE telegram_channel_id = %s
                      AND telegram_message_id = %s
                    """,
                    (CHANNEL_ID, message_id)
                )

                existing_indexes = {
                    row["opportunity_index"]
                    for row in cursor.fetchall()
                }

                validated = []

                for job in opportunities:

                    index = job.get("opportunity_index")
                    opportunity_text = job.get("opportunity_text")

                    if not isinstance(index, int) or index < 1:
                        raise ValueError("Invalid opportunity index.")

                    if not opportunity_text:
                        raise ValueError(
                            f"Opportunity {index} has no source text."
                        )

                    result = validate_result(job, opportunity_text)

                    if not result:
                        raise ValueError(
                            f"Validation failed for opportunity {index}."
                        )

                    validated.append(result)

                indexes = [
                    job["opportunity_index"]
                    for job in validated
                ]

                if len(indexes) != len(set(indexes)):
                    raise ValueError("Duplicate opportunity indexes.")

                extracted_indexes = set(indexes)

                # Never silently leave an existing opportunity unmigrated.
                if not existing_indexes.issubset(extracted_indexes):
                    missing = existing_indexes - extracted_indexes
                    raise ValueError(
                        f"Existing opportunity indexes missing: {missing}"
                    )

                for job in validated:

                    index = job["opportunity_index"]
                    company = job.get("company") or "Unknown"
                    role = job.get("role") or "Unknown"

                    action = (
                        "UPDATE"
                        if index in existing_indexes
                        else "INSERT"
                    )

                    staged.append({
                        "channel_id": CHANNEL_ID,
                        "message_id": message_id,
                        "index": index,
                        "original_post": original_post,
                        "posted_at": posted_at,
                        "job": job,
                        "action": action,
                    })

                    decision_counts[job["decision"]] += 1
                    company_counts[company] += 1

                    print(
                        f"  [{index}] {company} | {role} | "
                        f"{job['decision']} | {action}"
                    )

            except Exception as error:
                failed_messages.append((message_id, str(error)))
                print("FAILED:", error)

        # --------------------------------------------------
        # 3. Abort if any message failed.
        # --------------------------------------------------

        updates = sum(x["action"] == "UPDATE" for x in staged)
        inserts = sum(x["action"] == "INSERT" for x in staged)

        print("\n" + "=" * 65)
        print("PRE-MIGRATION VALIDATION")
        print("=" * 65)
        print("Historical posts:", len(messages))
        print("Validated opportunities:", len(staged))
        print("Existing rows to update:", updates)
        print("New rows to insert:", inserts)
        print("Failed messages:", len(failed_messages))

        if failed_messages:
            print("\nMIGRATION ABORTED.")
            print("Resolve every failed message before retrying.")

            for message_id, error in failed_messages:
                print(f"Message {message_id}: {error}")

            return

        if not staged:
            print("MIGRATION ABORTED: Nothing to migrate.")
            return

        if CONFIRM_MIGRATION != "MIGRATE_105_OPPORTUNITIES":
            print("\nMIGRATION ABORTED.")
            print("Confirmation string is not set correctly.")
            return

        print("\nAll messages passed validation.")
        print("Starting database transaction...")

        # --------------------------------------------------
        # 4. Begin transaction and write changes.
        # --------------------------------------------------

        connection.rollback()
        connection.start_transaction()

        update_count = 0
        insert_count = 0

        update_columns = [
            "company",
            "role",
            "location",
            "work_mode",
            "contact_email",
            "eligible_batches",
            "skills_match",
            "role_match",
            "location_preference",
            "decision",
            "reason",
            "original_post",
            "opportunity_text",
            "posted_at",
            "match_score",
            "score_breakdown",
        ]

        update_sql = (
            "UPDATE jobs SET "
            + ", ".join(f"{column} = %s" for column in update_columns)
            + """
            WHERE telegram_channel_id = %s
              AND telegram_message_id = %s
              AND opportunity_index = %s
            """
        )

        insert_columns = [
            "telegram_channel_id",
            "telegram_message_id",
            "opportunity_index",
        ] + DATA_COLUMNS

        insert_sql = (
            "INSERT INTO jobs ("
            + ", ".join(insert_columns)
            + ") VALUES ("
            + ", ".join(["%s"] * len(insert_columns))
            + ")"
        )

        for item in staged:

            job = item["job"]

            values = prepare_values(
                job,
                item["original_post"],
                item["posted_at"]
            )

            if item["action"] == "UPDATE":

                cursor.execute(
                    update_sql,
                    tuple(values[column] for column in update_columns)
                    + (
                        item["channel_id"],
                        item["message_id"],
                        item["index"],
                    )
                )

                # rowcount may be zero if values were already identical.
                # Verify the target record still exists.
                cursor.execute(
                    """
                    SELECT id
                    FROM jobs
                    WHERE telegram_channel_id = %s
                      AND telegram_message_id = %s
                      AND opportunity_index = %s
                    """,
                    (
                        item["channel_id"],
                        item["message_id"],
                        item["index"],
                    )
                )

                if cursor.fetchone() is None:
                    raise RuntimeError(
                        f"Updated row not found: "
                        f"{item['message_id']} / {item['index']}"
                    )

                update_count += 1

            else:

                insert_values = (
                    item["channel_id"],
                    item["message_id"],
                    item["index"],
                ) + tuple(values[column] for column in DATA_COLUMNS)

                cursor.execute(insert_sql, insert_values)
                insert_count += 1

        # --------------------------------------------------
        # 5. Verify database totals before committing.
        # --------------------------------------------------

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM jobs
            WHERE telegram_channel_id = %s
            """,
            (CHANNEL_ID,)
        )

        final_total = cursor.fetchone()["total"]

        expected_total = 105

        if final_total != expected_total:
            raise RuntimeError(
                f"Expected {expected_total} rows, found {final_total}."
            )

        cursor.execute(
            """
            SELECT decision, COUNT(*) AS total
            FROM jobs
            WHERE telegram_channel_id = %s
            GROUP BY decision
            """,
            (CHANNEL_ID,)
        )

        final_distribution = {
            row["decision"]: row["total"]
            for row in cursor.fetchall()
        }

        # All writes are committed together.
        connection.commit()

        print("\n" + "=" * 65)
        print("MIGRATION SUCCESSFUL")
        print("=" * 65)
        print("Existing rows updated:", update_count)
        print("New rows inserted:", insert_count)
        print("Final job count:", final_total)
        print("\nFinal classification:")

        for decision, count in sorted(final_distribution.items()):
            print(f"{decision}: {count}")

        print("\nBackup table jobs_backup_20261217 was not modified.")
        print("Applications table was not modified.")
        print("No application emails were sent.")
        print("=" * 65)

    except Exception as error:

        connection.rollback()

        print("\n" + "=" * 65)
        print("MIGRATION FAILED — TRANSACTION ROLLED BACK")
        print("=" * 65)
        print(error)
        print("No partial migration was committed.")
        print("=" * 65)

    finally:

        if cursor:
            cursor.close()

        connection.close()


if __name__ == "__main__":
    main()
