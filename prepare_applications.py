
import re
from database import get_connection


URL_PATTERN = re.compile(r'https?://[^\s<>"\']+')


def extract_urls(text):
    if not text:
        return []

    urls = URL_PATTERN.findall(text)

    # Remove common trailing punctuation.
    return list(dict.fromkeys(
        url.rstrip(".,;:!?)\u005d}") for url in urls
    ))


def fetch_approved_jobs():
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
                j.opportunity_text,
                j.original_post,
                a.approval_status,
                a.application_status
            FROM jobs j
            INNER JOIN applications a
                ON j.id = a.job_id
            WHERE a.approval_status = 'APPROVED'
              AND a.application_status = 'NOT_SENT'
            ORDER BY j.id
        """

        cursor.execute(query)
        return cursor.fetchall()

    finally:
        if cursor:
            cursor.close()
        connection.close()


def main():
    jobs = fetch_approved_jobs()

    print("\n" + "=" * 75)
    print("          APPROVED JOB APPLICATION DISCOVERY")
    print("=" * 75)

    print(f"\nApproved jobs awaiting application: {len(jobs)}")

    for index, job in enumerate(jobs, start=1):
        # Use only the individual opportunity segment.
        # Do not scan the full Telegram post because it may contain
        # application links belonging to other companies.
        source_text = job["opportunity_text"] or ""

        urls = extract_urls(source_text)

        print("\n" + "-" * 75)
        print(f"JOB {index} | Database ID: {job['id']}")
        print("-" * 75)

        print(f"Company       : {job['company']}")
        print(f"Role          : {job['role']}")
        print(f"Location      : {job['location']}")
        print(f"Work Mode     : {job['work_mode']}")
        print(f"Contact Email : {job['contact_email'] or 'Not found'}")

        print("\nApplication URLs:")

        if urls:
            for url in urls:
                print(f"- {url}")
        else:
            print("No URL found in the opportunity text.")

    print("\n" + "=" * 75)
    print("DISCOVERY COMPLETE — NO EMAILS WERE SENT.")
    print("=" * 75)


if __name__ == "__main__":
    main()
