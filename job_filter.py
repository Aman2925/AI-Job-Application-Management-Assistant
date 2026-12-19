import json
import re
import requests


OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "llama3.2:3b"

CANDIDATE = {
    "graduation_year": 2026,
    "skills": [
        "SQL", "Python", "Pandas", "NumPy", "Excel",
        "Power BI", "Tableau", "Data Analytics",
        "MySQL", "PostgreSQL", "Data Visualization",
        "Power Query", "DAX", "ETL", "Data Warehousing",
        "PySpark", "Apache Spark", "Databricks",
        "Azure", "Microsoft Fabric", "Azure Data Factory",
        "Data Pipelines", "Statistics", "Reporting",
        "Business Intelligence"
    ],
    "primary_roles": [
        "Data Analyst", "BI Analyst", "Business Analyst",
        "Data Engineer", "SQL Developer"
    ],
    "secondary_roles": [
        "Operations Analyst", "Reporting Analyst",
        "Python Developer", "Product Analyst",
        "ERP Functional Analyst", "Operations Intern"
    ],
    "location_preference": "Mumbai preferred; anywhere in India acceptable"
}

IRRELEVANT_ROLE_PATTERNS = [
    r"\brecruiter\b", r"\brecruitment\b", r"\btalent acquisition\b",
    r"\bhr intern\b", r"\bhr associate\b", r"\bsales executive\b",
    r"\bsales representative\b", r"\bsales development\b",
    r"\bbusiness development intern\b", r"\bbusiness development executive\b",
    r"\bcustomer support\b", r"\bqa intern\b", r"\bqa engineer\b",
    r"\bquality assurance\b", r"\bsoftware testing\b", r"\btest engineer\b",
    r"\bfrontend developer\b", r"\bfront[- ]end developer\b",
    r"\bbackend developer\b", r"\bback[- ]end developer\b",
    r"\bfull[- ]stack developer\b", r"\bjava developer\b",
    r"\bmern developer\b", r"\bdevops engineer\b", r"\bdevops intern\b",
    r"\bdsa instructor\b", r"\bjava instructor\b"
]

AI_ML_ROLE_PATTERNS = [
    r"\bmachine learning engineer\b", r"\bml engineer\b",
    r"\bai engineer\b", r"\bdeep learning engineer\b",
    r"\bcomputer vision engineer\b", r"\bnlp engineer\b",
    r"\bgenai engineer\b", r"\bgenerative ai engineer\b"
]

SKILL_ALIASES = {
    "SQL": ["sql", "structured query language"],
    "Python": ["python"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Excel": ["excel", "microsoft excel", "ms excel"],
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    "Data Analytics": ["data analytics", "data analysis", "analytics"],
    "MySQL": ["mysql"],
    "PostgreSQL": ["postgresql", "postgres"],
    "Data Visualization": ["data visualization", "data visualisation"],
    "Power Query": ["power query"],
    "DAX": ["dax"],
    "ETL": ["etl", "extract transform load"],
    "Data Warehousing": ["data warehousing", "data warehouse"],
    "PySpark": ["pyspark"],
    "Apache Spark": ["apache spark", "spark sql", "pyspark"],
    "Databricks": ["databricks"],
    "Azure": ["microsoft azure", "azure"],
    "Microsoft Fabric": ["microsoft fabric", "ms fabric"],
    "Azure Data Factory": ["azure data factory", "adf"],
    "Data Pipelines": ["data pipeline", "data pipelines"],
    "Statistics": ["statistics", "statistical analysis"],
    "Reporting": ["reporting", "reports", "mis reporting"],
    "Business Intelligence": ["business intelligence", "bi reporting"]
}

DATA_WORK_PATTERNS = [
    r"\bdata analysis\b", r"\banalysing data\b", r"\banalyzing data\b",
    r"\bdata analytics\b", r"\bbuild dashboards?\b",
    r"\bdashboard development\b", r"\bpower bi\b", r"\btableau\b",
    r"\bwrite sql\b", r"\bsql queries\b", r"\bquery databases?\b",
    r"\bdata pipelines?\b", r"\betl\b", r"\bdata warehouse\b",
    r"\bdata warehousing\b", r"\bdata visualization\b",
    r"\bdata visualisation\b", r"\bprepare reports?\b",
    r"\bmanagement reporting\b", r"\bbusiness intelligence\b",
    r"\bextracting data\b", r"\bcleaning data\b", r"\bdata cleaning\b",
    r"\bdata modelling\b", r"\bdata modeling\b", r"\bstatistical analysis\b"
]


def normalise_text(value):
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).lower()).strip()


def matches_any_pattern(text, patterns):
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _normalise_for_match(value):
    """Normalise whitespace and case while retaining punctuation."""
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def _source_excerpt_is_valid(excerpt, source):
    """
    Require the opportunity text to be a verbatim source excerpt after
    whitespace/case normalisation. This prevents invented or merged evidence.
    """
    excerpt_norm = _normalise_for_match(excerpt)
    source_norm = _normalise_for_match(source)
    return bool(excerpt_norm) and excerpt_norm in source_norm


def _split_opportunity_segments(job_post):
    """
    Split a Telegram post into original, untouched vacancy segments.

    Recognises repeated Company headings such as:
        1) Company - Snabbit
        2) Company - Wadhwani AI
    Also recognises unnumbered repeated `Company -` headings.

    If no reliable boundaries are found, the entire post is treated as one
    segment rather than guessing where vacancies begin and end.
    """
    if not isinstance(job_post, str) or not job_post.strip():
        return []

    header_pattern = re.compile(
        r"(?im)^[ \t]*(?:\d+[.)][ \t]*)?Company[ \t]*[-:][ \t]*"
    )
    matches = list(header_pattern.finditer(job_post))

    if len(matches) >= 2:
        segments = []
        for index, match in enumerate(matches):
            segment_end = (
                matches[index + 1].start()
                if index + 1 < len(matches)
                else len(job_post)
            )
            segment = job_post[match.start():segment_end].strip()
            if segment:
                segments.append(segment)
        return segments

    # One vacancy, or a post whose layout does not provide reliable boundaries.
    return [job_post.strip()]


def _extract_label_value(text, label_pattern):
    """Return the value on a labelled line, without rewriting source text."""
    match = re.search(
        rf"(?im)^[ \t]*(?:\d+[.)][ \t]*)?{label_pattern}[ \t]*[-:][ \t]*(.+?)[ \t]*$",
        text
    )
    return match.group(1).strip() if match else None


def _extract_explicit_batches(text):
    """Read graduation years only from lines explicitly labelled as batch/eligibility."""
    years = set()
    for line in text.splitlines():
        if re.search(r"\b(batch|eligible batches|graduation year|passing year)\b", line, re.I):
            years.update(int(value) for value in re.findall(r"\b(20\d{2})\b", line))
    return sorted(years)


def _extract_segment_metadata(segment):
    """
    Ask Ollama for structured metadata only.

    The original segment is never reconstructed by the model. Labelled source
    fields and contact emails are extracted deterministically where possible.
    """
    prompt = f"""
Extract structured job metadata from this ONE job vacancy.

Use only information explicitly present in the vacancy. Do not infer missing
details. Return valid JSON only, with exactly these keys:
{{
  "company": null,
  "role": null,
  "location": null,
  "work_mode": null,
  "contact_email": null,
  "required_skills": [],
  "preferred_skills": [],
  "responsibilities": [],
  "experience_level": "Unknown",
  "role_category": "Unknown",
  "reasoning": ""
}}

Rules:
- Do not classify whether the candidate should apply.
- Do not copy or rewrite the source text.
- Skills must be explicitly named in this vacancy.
- Keep responsibilities concise and source-supported.
- If a field is missing or ambiguous, use null, an empty list, or "Unknown".

SOURCE VACANCY:
{segment}
"""

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You extract factual job metadata from one vacancy. "
                        "Never invent details. Return valid JSON only."
                    )
                },
                {"role": "user", "content": prompt}
            ],
            "stream": False,
            "format": "json"
        },
        timeout=240
    )
    response.raise_for_status()
    content = response.json()["message"]["content"]
    data = json.loads(content)

    if not isinstance(data, dict):
        raise ValueError("Ollama metadata response must be a JSON object.")

    # Prefer explicit labelled source fields over model-generated values.
    labelled_company = _extract_label_value(segment, r"Company")
    labelled_role = _extract_label_value(segment, r"Role")
    labelled_location = _extract_label_value(segment, r"Location")
    labelled_email = re.search(
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        segment,
        re.IGNORECASE
    )

    data["company"] = labelled_company or data.get("company")
    data["role"] = labelled_role or data.get("role")
    data["location"] = labelled_location or data.get("location")
    data["contact_email"] = (
        labelled_email.group(0) if labelled_email else data.get("contact_email")
    )

    # Batch years are taken from the original segment, never trusted from Ollama.
    data["eligible_batches"] = _extract_explicit_batches(segment)

    for field in (
        "required_skills", "preferred_skills", "responsibilities"
    ):
        data[field] = _as_list(data.get(field))

    for field in (
        "company", "role", "location", "work_mode", "contact_email",
        "experience_level", "role_category", "reasoning"
    ):
        if data.get(field) is None:
            data[field] = "Unknown" if field in (
                "experience_level", "role_category"
            ) else None

    return data


def extract_jobs(job_post):
    """
    Extract distinct vacancies while preserving each original source segment.

    Python identifies vacancy boundaries and retains the exact original text.
    Ollama extracts metadata only; it is never asked to reproduce the source.
    """
    if not isinstance(job_post, str) or not job_post.strip():
        return []

    segments = _split_opportunity_segments(job_post)
    if not segments:
        return []

    if len(segments) == 1 and not re.search(
        r"(?im)^[ \t]*(?:\d+[.)][ \t]*)?Company[ \t]*[-:]", job_post
    ):
        print(
            "No repeated Company headings found; treating the Telegram post "
            "as one vacancy. Multi-vacancy posts with other layouts need "
            "a segmentation rule before they can be safely split."
        )

    results = []
    for index, segment in enumerate(segments, start=1):
        try:
            item = _extract_segment_metadata(segment)
        except (
            requests.RequestException, KeyError, TypeError,
            json.JSONDecodeError, ValueError
        ) as error:
            print(
                f"Metadata extraction failed for opportunity {index}: {error}"
            )
            # Do not discard the original vacancy. Preserve it for later review.
            item = {
                "company": _extract_label_value(segment, r"Company"),
                "role": _extract_label_value(segment, r"Role"),
                "location": _extract_label_value(segment, r"Location"),
                "work_mode": None,
                "contact_email": None,
                "eligible_batches": _extract_explicit_batches(segment),
                "required_skills": [],
                "preferred_skills": [],
                "responsibilities": [],
                "experience_level": "Unknown",
                "role_category": "Unknown",
                "reasoning": "Metadata extraction failed; manual review required."
            }

        # Crucial: source text is assigned directly from Python's original slice.
        # It is never supplied back by Ollama and therefore cannot be corrupted.
        item["opportunity_text"] = segment
        item["opportunity_index"] = index
        results.append(item)

    return results

def analyse_job(job_post):
    """
    Backward-compatible helper for single-vacancy tests/older callers.
    New scanner code must use extract_jobs() and process every returned item.
    """
    opportunities = extract_jobs(job_post)
    return opportunities[0] if opportunities else None


def _find_explicit_candidate_skills(opportunity_text):
    """Match candidate skills only against this opportunity's source excerpt."""
    source = normalise_text(opportunity_text)
    matched = []

    for candidate_skill in CANDIDATE["skills"]:
        aliases = SKILL_ALIASES.get(candidate_skill, [candidate_skill.lower()])
        if any(
            re.search(
                r"(?<![a-z0-9])" + re.escape(normalise_text(alias)) + r"(?![a-z0-9])",
                source
            )
            for alias in aliases
        ):
            matched.append(candidate_skill)

    return matched


def _verified_extracted_skills(skills, opportunity_text):
    """Keep only extracted skills explicitly present in this opportunity."""
    source = normalise_text(opportunity_text)
    verified = []

    for skill in _as_list(skills):
        skill_text = normalise_text(skill)
        if not skill_text:
            continue

        aliases = SKILL_ALIASES.get(skill, [skill_text])
        if any(
            re.search(
                r"(?<![a-z0-9])" + re.escape(normalise_text(alias)) + r"(?![a-z0-9])",
                source
            )
            for alias in aliases
        ):
            verified.append(skill)

    return verified


def _batch_years(values):
    years = []
    for value in _as_list(values):
        match = re.search(r"\b(20\d{2})\b", str(value))
        if match:
            years.append(int(match.group(1)))
    return sorted(set(years))


def validate_result(job_data, opportunity_text):
    """
    Classify one opportunity using only its own source excerpt.

    ACCEPT requires a primary target role, explicit 2026 batch eligibility,
    adequate source-supported skill evidence and a score >= 70.
    Adjacent roles and AI/ML roles with genuine data responsibilities go
    to REVIEW. Irrelevant roles are rejected.
    """
    if not isinstance(job_data, dict) or not opportunity_text:
        return None

    job_data = job_data.copy()
    role = normalise_text(job_data.get("role"))
    source = normalise_text(opportunity_text)

    job_data["required_skills"] = _verified_extracted_skills(
        job_data.get("required_skills"), opportunity_text
    )
    job_data["preferred_skills"] = _verified_extracted_skills(
        job_data.get("preferred_skills"), opportunity_text
    )

    matched_skills = _find_explicit_candidate_skills(opportunity_text)
    job_data["skills_match"] = matched_skills

    valid_batches = _batch_years(job_data.get("eligible_batches"))
    job_data["eligible_batches"] = valid_batches
    graduation_confirmed = CANDIDATE["graduation_year"] in valid_batches

    primary_role_patterns = [
        r"\bdata analyst\b", r"\bbi analyst\b",
        r"\bbusiness analyst\b", r"\bdata engineer\b",
        r"\bsql developer\b"
    ]
    secondary_role_patterns = [
        r"\boperations analyst\b", r"\breporting analyst\b",
        r"\bpython developer\b", r"\bproduct analyst\b",
        r"\berp functional analyst\b", r"\boperations intern\b"
    ]

    is_primary = matches_any_pattern(role, primary_role_patterns)
    is_secondary = matches_any_pattern(role, secondary_role_patterns)
    is_ai_ml = matches_any_pattern(role, AI_ML_ROLE_PATTERNS)
    is_irrelevant = matches_any_pattern(role, IRRELEVANT_ROLE_PATTERNS)

    data_work_evidence = [
        pattern for pattern in DATA_WORK_PATTERNS
        if re.search(pattern, source, re.IGNORECASE)
    ]
    has_data_work = bool(data_work_evidence)

    skill_score = min(40, len(matched_skills) * 5)

    if is_primary:
        role_score, role_match = 25, "PRIMARY"
    elif is_secondary:
        role_score, role_match = 20, "SECONDARY"
    elif has_data_work:
        role_score, role_match = 15, "ADJACENT"
    else:
        role_score, role_match = 0, "UNRELATED_OR_UNKNOWN"

    if graduation_confirmed:
        graduation_score = 20
    elif valid_batches:
        graduation_score = 0
    else:
        graduation_score = 8

    experience = normalise_text(job_data.get("experience_level"))
    if any(term in experience for term in [
        "fresher", "intern", "entry-level", "entry level", "graduate"
    ]):
        experience_score = 10
    elif not experience or experience == "unknown":
        experience_score = 5
    else:
        experience_score = 0

    location = normalise_text(job_data.get("location"))
    if any(term in location for term in ["mumbai", "remote", "pan india", "india"]):
        location_score = 5
    elif location:
        location_score = 4
    else:
        location_score = 2

    total_score = (
        skill_score + role_score + graduation_score
        + experience_score + location_score
    )

    job_data["role_match"] = role_match
    job_data["match_score"] = total_score
    job_data["score_breakdown"] = {
        "skills": skill_score,
        "role_relevance": role_score,
        "graduation": graduation_score,
        "experience": experience_score,
        "location": location_score
    }

    if is_irrelevant:
        job_data["decision"] = "REJECT"
        job_data["reason"] = "The job title identifies an unrelated job function."
        return job_data

    if is_ai_ml:
        if has_data_work:
            job_data["decision"] = "REVIEW"
            job_data["reason"] = (
                "AI/ML role contains explicit data-related work; "
                "manual review is required."
            )
        else:
            job_data["decision"] = "REJECT"
            job_data["reason"] = (
                "Primarily an AI/ML engineering role without clear "
                "data analytics or data engineering responsibilities."
            )
        return job_data

    if valid_batches and not graduation_confirmed:
        job_data["decision"] = "REJECT"
        job_data["reason"] = (
            "The explicitly listed eligible batches do not include 2026."
        )
        return job_data

    if is_primary and total_score >= 70 and graduation_confirmed:
        job_data["decision"] = "ACCEPT"
        job_data["reason"] = (
            "Primary target role, source-supported skill match, "
            "and 2026 batch eligibility confirmed."
        )
        return job_data

    if (is_secondary or has_data_work) and total_score >= 40:
        job_data["decision"] = "REVIEW"
        job_data["reason"] = (
            "Potentially relevant responsibilities or adjacent role; "
            "manual review required before applying."
        )
        return job_data

    if is_primary:
        job_data["decision"] = "REVIEW"
        job_data["reason"] = (
            "Relevant target role, but eligibility or source-supported "
            "match evidence is incomplete."
        )
        return job_data

    job_data["decision"] = "REJECT"
    job_data["reason"] = (
        "No sufficiently clear match to the target job families "
        "or data-related responsibilities."
    )
    return job_data


def test_classification():
    """Regression tests, including a cross-opportunity evidence-isolation test."""
    tests = [
        ("Data Analyst with explicit skills and 2026 batch",
         {"role": "Data Analyst Intern", "required_skills": ["SQL", "Excel", "Power BI"],
          "preferred_skills": ["Python"], "eligible_batches": [2026],
          "experience_level": "Intern", "location": "Mumbai"},
         "Data Analyst Intern. Eligible batches: 2025 and 2026. Skills: SQL, Excel, Power BI, Python. Responsibilities include data analysis and building dashboards.",
         "ACCEPT"),
        ("Operations Intern with analytics responsibilities",
         {"role": "Operations Intern", "required_skills": ["SQL", "Excel"],
          "preferred_skills": ["Power BI"], "eligible_batches": [2026],
          "experience_level": "Intern", "location": "Bengaluru"},
         "Operations Intern for 2026 batch. Skills: SQL and Excel. Responsibilities include data analysis and reporting.",
         "REVIEW"),
        ("Data Analyst without batch details",
         {"role": "Data Analyst", "required_skills": ["SQL", "Excel"],
          "preferred_skills": ["Python"], "eligible_batches": [],
          "experience_level": "Intern", "location": "Remote"},
         "Data Analyst Intern. Skills: SQL, Excel and Python. The role involves data analysis.",
         "REVIEW"),
        ("QA Intern",
         {"role": "QA Intern", "required_skills": ["Excel"], "eligible_batches": [2026],
          "experience_level": "Intern", "location": "Remote"},
         "QA Intern for 2026 batch. Work includes software testing.",
         "REJECT"),
        ("AI Engineer with data pipeline responsibilities",
         {"role": "AI Engineer", "required_skills": ["Python", "SQL"],
          "eligible_batches": [2026], "experience_level": "Fresher",
          "location": "India"},
         "AI Engineer for 2026 batch. Responsibilities include building data pipelines and SQL processing.",
         "REVIEW"),
        ("Pure ML Engineer",
         {"role": "Machine Learning Engineer", "required_skills": ["Python"],
          "eligible_batches": [2026], "experience_level": "Fresher",
          "location": "India"},
         "Machine Learning Engineer for 2026 batch. Work includes training machine learning models.",
         "REJECT"),
        ("Technical Recruiter",
         {"role": "Technical Recruiter", "required_skills": ["Excel"],
          "eligible_batches": [2026], "experience_level": "Fresher",
          "location": "Noida"},
         "Technical Recruiter for 2026 batch. Candidate sourcing.",
         "REJECT"),
        ("CRM Intern Growth Team",
         {"role": "CRM Intern (Growth Team)", "required_skills": ["SQL", "Excel", "Power BI"],
          "preferred_skills": ["Python"], "eligible_batches": [2026],
          "experience_level": "Intern", "location": "Bengaluru"},
         "CRM Intern - Growth Team, 2026 batch. Work on growth campaigns and customer engagement.",
         "REJECT"),
        ("Software Development Intern",
         {"role": "Software Development Intern", "required_skills": ["Python", "SQL", "Excel"],
          "eligible_batches": [2026], "experience_level": "Intern",
          "location": "Remote"},
         "Software Development Intern for 2026 batch. Develop software applications.",
         "REJECT"),
        ("Manager",
         {"role": "Manager", "required_skills": ["SQL", "Excel", "Power BI"],
          "eligible_batches": [2026], "experience_level": "Experienced",
          "location": "Kerala"},
         "Manager role for 2026 batch. Manage a team.",
         "REJECT"),
        ("Sales Development Intern",
         {"role": "AI Business Growth Intern (Sales Development Intern)",
          "required_skills": ["Python", "SQL"], "preferred_skills": ["Excel"],
          "eligible_batches": [2026], "experience_level": "Intern",
          "location": "Noida"},
         "AI Business Growth Intern (Sales Development Intern), 2026 batch. Lead generation and sales outreach.",
         "REJECT"),
        ("ERP Functional Analyst",
         {"role": "ERP Functional Analyst Intern", "required_skills": ["SQL", "Excel"],
          "eligible_batches": [2026], "experience_level": "Intern",
          "location": "Remote"},
         "ERP Functional Analyst Intern for 2026 batch. Responsibilities include ERP reporting and data analysis. Skills: SQL and Excel.",
         "REVIEW"),
        ("Unsupported hallucinated skills are not matched",
         {"role": "Data Analyst", "required_skills": ["SQL", "Python", "Pandas", "Power BI", "Databricks"],
          "eligible_batches": [2026], "experience_level": "Intern",
          "location": "Remote"},
         "Data Analyst Intern for 2026 batch. Responsibilities include data analysis.",
         "REVIEW")
    ]

    print("\n" + "=" * 78)
    print("EVIDENCE-BASED JOB CLASSIFICATION REGRESSION TESTS")
    print("=" * 78)
    passed = 0

    for name, data, source, expected in tests:
        result = validate_result(data, source)
        actual = result["decision"] if result else "ERROR"
        status = "PASS" if actual == expected else "FAIL"
        passed += status == "PASS"
        print(f"{name:<55} {actual:<8} {status}")

    # Verify that a skill in a different vacancy cannot leak into this one.
    first_opportunity = (
        "Snabbit Business Analyst Intern. Eligible batches: 2026. "
        "Responsibilities include business reporting."
    )
    second_opportunity = (
        "Wadhwani AI Software Engineer. Skills: Python, SQL, Power BI."
    )
    isolated = validate_result(
        {"role": "Business Analyst Intern", "eligible_batches": [2026],
         "experience_level": "Intern", "location": "India"},
        first_opportunity
    )
    leakage_pass = not any(
    skill in isolated["skills_match"]
    for skill in ["Python", "SQL", "Power BI"]
    )
    passed += leakage_pass
    print(
        f"{'Cross-opportunity skill isolation':<55} "
        f"{'PASS' if leakage_pass else 'FAIL':<8} "
        f"{'PASS' if leakage_pass else 'FAIL'}"
    )

    print("-" * 78)
    print(f"TESTS PASSED: {passed}/{len(tests) + 1}")
    print("=" * 78)


if __name__ == "__main__":
    test_classification()
