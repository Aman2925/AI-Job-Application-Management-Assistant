# AI Job Application Management Assistant

<p align="center">
  <strong>An AI-powered job discovery, screening, and application automation system.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.x-blue?logo=python" alt="Python">
  <img src="https://img.shields.io/badge/LLM-Ollama-black?logo=ollama" alt="Ollama">
  <img src="https://img.shields.io/badge/Database-MySQL-blue?logo=mysql" alt="MySQL">
  <img src="https://img.shields.io/badge/Automation-n8n-orange?logo=n8n" alt="n8n">
  <img src="https://img.shields.io/badge/Integration-Telegram-26A5E4?logo=telegram" alt="Telegram">
  <img src="https://img.shields.io/badge/Status-Portfolio%20Project-success" alt="Project Status">
</p>

<p align="center">
  <a href="https://github.com/Aman2925/AI-Job-Application-Management-Assistant">Repository</a> •
  <a href="#system-architecture">Architecture</a> •
  <a href="#workflow-demonstration">Screenshots</a> •
  <a href="#installation-and-setup">Setup</a>
</p>

---

## Overview

Finding relevant job opportunities across multiple Telegram referral groups can be repetitive and time-consuming. Manually reviewing every post, identifying suitable roles, tracking applications, and preparing recruiter emails adds further effort to the process.

The **AI Job Application Management Assistant** addresses this problem through an automated pipeline that collects job opportunities, extracts structured information using a locally hosted Large Language Model (LLM), evaluates candidate-job compatibility, and manages notifications and application workflows.

The system combines Python automation, Ollama, MySQL, Telegram, Flask, and n8n to create a practical human-in-the-loop job application management solution.

### What the system does

- Collects job posts from configured Telegram referral channels.
- Extracts individual job opportunities and relevant details using a local LLM.
- Evaluates opportunities against predefined candidate preferences and skills.
- Classifies opportunities as `ACCEPT`, `REVIEW`, or `REJECT`.
- Stores structured job records in MySQL and prevents duplicate processing.
- Sends relevant opportunities to Telegram for review.
- Supports approval-based recruiter email applications through Gmail.
- Identifies application URLs when recruiter email addresses are unavailable.

## Key Features

| Feature                           | Description                                                                       |
| --------------------------------- | --------------------------------------------------------------------------------- |
| Automated Job Discovery           | Retrieves job posts from configured Telegram referral groups using Telethon.      |
| AI-Powered Information Extraction | Uses Ollama with Llama 3.2 to extract structured job information.                 |
| Candidate-Job Matching            | Evaluates roles against predefined candidate preferences and relevant skills.     |
| Intelligent Classification        | Categorizes opportunities into ACCEPT, REVIEW, and REJECT.                        |
| Multiple Opportunity Extraction   | Processes individual opportunities within a single referral post.                 |
| Duplicate Prevention              | Uses Telegram message identifiers and MySQL records to avoid repeated processing. |
| Workflow Automation               | Connects Python services with n8n through webhooks and HTTP endpoints.            |
| Human Approval                    | Allows the user to approve or reject opportunities through Telegram.              |
| Email Application                 | Supports approved recruiter applications through Gmail.                           |
| Application Link Discovery        | Extracts application URLs for opportunities without recruiter email addresses.    |
| Status Management                 | Tracks notification and application-related statuses in MySQL.                    |

## Technology Stack

| Category                 | Technology                 |
| ------------------------ | -------------------------- |
| Programming Language     | Python                     |
| Local AI / LLM           | Ollama, Llama 3.2          |
| Database                 | MySQL                      |
| Workflow Automation      | n8n Cloud                  |
| API Development          | Flask                      |
| Telegram Integration     | Telethon, Telegram Bot API |
| Email Integration        | Gmail                      |
| HTTP Communication       | Requests, REST APIs        |
| Configuration Management | Python Dotenv              |
| Version Control          | Git, GitHub                |

## System Architecture

The application follows a modular architecture that separates job discovery, AI-powered extraction, deterministic classification, database management, and workflow orchestration.

```mermaid
flowchart TD
    A["Telegram Referral Groups"] --> B["Python Job Scanner"]

    B --> C["Ollama - Llama 3.2"]
    C --> D["Job Information Extraction"]
    D --> E["Python Classification Engine"]

    E --> F[("MySQL Database")]

    B --> G["n8n Webhook"]
    F --> G

    G --> H["Telegram Notifications"]
    H --> I{"User Decision"}

    I -->|Approve| J["Application Processing"]
    I -->|Reject| K["Record Rejection"]

    J --> L{"Recruiter Email Available?"}

    L -->|Yes| M["Gmail Application"]
    L -->|No| N["Application URL Discovery"]

    M --> O["Application Status Update"]
    N --> P["Manual Application Submission"]

    K --> Q["Flask Notification API"]
    O --> Q

    Q --> F
    R["Cloudflare Quick Tunnel"] <--> Q
```

### Architecture Components

| Component                    | Responsibility                                                              |
| ---------------------------- | --------------------------------------------------------------------------- |
| Telethon Scanner             | Collects job posts from Telegram referral channels.                         |
| Ollama                       | Performs local LLM-based job information extraction.                        |
| Python Classification Engine | Evaluates candidate-job compatibility and assigns classification decisions. |
| MySQL                        | Stores job records, decisions, and application-related information.         |
| n8n Cloud                    | Coordinates notifications, approval handling, and application workflows.    |
| Telegram Bot                 | Delivers opportunities and collects user decisions.                         |
| Flask API                    | Handles authenticated notification and application-status requests.         |
| Cloudflare Quick Tunnel      | Provides connectivity between n8n Cloud and the locally hosted Flask API.   |
| Gmail                        | Sends approved recruiter application emails when configured.                |

**Human-in-the-loop design:** Email applications require explicit user approval before sending. Opportunities with external application links can be reviewed and submitted manually.

## Workflow Demonstration

The following screenshots demonstrate the main components of the implemented application.

### 1. Telegram Application Approval

The system sends an application preview to Telegram, allowing the user to review the recruiter email and application details before approving or declining.

![Telegram Email Approval Preview](./screenshots/telegram-email-approval-preview.jpg)

### 2. n8n Automation Workflow

The n8n workflow coordinates job processing, Telegram notifications, approval handling, application processing, Gmail integration, and application-status updates.

![n8n Automation Workflow](./screenshots/n8n-automation-workflow.png)

### 3. Job Classification

The classification engine evaluates extracted opportunities against candidate role preferences, skills, and available eligibility information.

Opportunities are categorized into three decisions:

- **ACCEPT:** Sufficient evidence of a relevant opportunity.
- **REVIEW:** Potentially relevant opportunity requiring additional verification.
- **REJECT:** Insufficient match with the defined candidate criteria.

![Job Classification](./screenshots/Job_classification.png)

### 4. MySQL Job Records

MySQL provides persistent storage for collected opportunities, classification decisions, and associated job information. Telegram message identifiers help prevent duplicate processing.

![MySQL Job Records](./screenshots/my-sql-job-records.png)

## Application Workflow

1. The scanner retrieves recent messages from configured Telegram referral channels.
2. The local LLM extracts individual job opportunities and relevant information.
3. Python evaluates each opportunity against predefined candidate criteria.
4. Each opportunity receives an ACCEPT, REVIEW, or REJECT decision.
5. New job records are stored in MySQL, with duplicate prevention.
6. Eligible opportunities are forwarded to the n8n workflow.
7. n8n sends job notifications to Telegram.
8. The user reviews each opportunity and approves or rejects it.
9. Approved opportunities with recruiter email addresses can proceed through Gmail.
10. When recruiter email details are unavailable, application URLs can be extracted for manual submission.
11. Notification and application-related status updates are recorded through the database and Flask API.

## Project Structure

```text
AI-Job-Application-Management-Assistant/
│
├── database.py
├── fetch_groups.py
├── job_filter.py
├── telegram_job_scanner.py
│
├── notification_api.py
├── notification_worker.py
│
├── prepare_applications.py
├── review_jobs.py
├── migrate_historical_jobs.py
│
├── start_flask_tunnel.sh
│
├── screenshots/
│   ├── telegram-email-approval-preview.jpg
│   ├── n8n-automation-workflow.png
│   ├── Job_classification.png
│   └── my-sql-job-records.png
│
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

### Important Python Modules

| File                         | Purpose                                                                                        |
| ---------------------------- | ---------------------------------------------------------------------------------------------- |
| `telegram_job_scanner.py`    | Retrieves Telegram posts, processes opportunities, stores results, and triggers notifications. |
| `job_filter.py`              | Extracts job information and evaluates candidate-job compatibility.                            |
| `database.py`                | Handles MySQL connections and database operations.                                             |
| `notification_api.py`        | Provides authenticated Flask endpoints for notification and application-status operations.     |
| `notification_worker.py`     | Provides an optional worker for processing pending notification outbox records.                |
| `prepare_applications.py`    | Identifies application URLs for approved opportunities requiring manual submission.            |
| `review_jobs.py`             | Provides a command-line utility for reviewing job decisions.                                   |
| `fetch_groups.py`            | Helps retrieve Telegram group and channel information.                                         |
| `migrate_historical_jobs.py` | Supports migration of previously collected job records.                                        |
| `start_flask_tunnel.sh`      | Starts a Cloudflare Quick Tunnel for the local Flask API.                                      |

## Installation and Setup

### Prerequisites

Install and configure the following:

- Python 3.x
- MySQL Server
- Ollama
- Telegram API credentials
- A Telegram bot
- An n8n Cloud account or compatible n8n deployment
- Gmail integration configured in n8n

### 1. Clone the Repository

```bash
git clone https://github.com/Aman2925/AI-Job-Application-Management-Assistant.git

cd AI-Job-Application-Management-Assistant
```

### 2. Create a Virtual Environment

```bash
python3 -m venv venv

source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create your local environment file:

```bash
cp .env.example .env
```

Configure the required values in `.env`:

- MySQL connection details
- Telegram API ID and API hash
- n8n webhook URL and authentication secret
- Flask notification API secret

Never commit actual credentials, `.env` files, or Telegram session files.

### 5. Configure MySQL

Create the `job_assistant` database and configure the connection details in `.env`.

Ensure the required database tables are initialized before running the scanner and notification components.

### 6. Configure Ollama

Install Ollama and download the model:

```bash
ollama pull llama3.2:3b
```

Ensure the Ollama service is running before starting the scanner.

### 7. Configure External Integrations

The complete workflow requires:

- An authorized Telegram session.
- A Telegram bot configured for notifications and approval interactions.
- An n8n workflow configured with the required webhook and HTTP endpoints.
- Gmail credentials and a resume attachment configured in the workflow.
- Flask API access through a secure tunnel when using n8n Cloud.

External integrations must be configured independently. Credentials and production workflow exports are not included in this repository.

## Cost and Design Considerations

One of the design goals was to minimize additional infrastructure and AI API expenses.

- **Local LLM:** Ollama runs Llama 3.2 locally instead of relying on a paid hosted LLM API.
- **Local Database:** MySQL stores application data locally.
- **Python Processing:** Candidate matching and classification logic run within the Python application.
- **Workflow Automation:** n8n Cloud is used for workflow orchestration.
- **No Vector Database:** The current extraction and matching requirements are handled without a vector database.

External subscriptions, hosting, account limits, and deployment choices may introduce costs. The project does not claim that every external service is free.

## Security

Security considerations implemented or followed in the project include:

- Credentials are loaded through environment variables.
- `.env` files are excluded through `.gitignore`.
- Telegram session files are excluded from version control.
- Database credentials and API secrets are not hardcoded into source files.
- Flask notification endpoints use an authentication secret.
- Email applications require human approval before sending.

**Important:** Users deploying their own instance must configure credentials, access permissions, and external integrations securely.

## Current Scope and Limitations

The current implementation supports automated Telegram scanning, local AI-based extraction, Python classification, MySQL persistence, Telegram notifications, and approval-based application workflows.

Some operations still require manual configuration or intervention:

- Telegram, Gmail, MySQL, and n8n credentials must be configured separately.
- The local scanner and Ollama components require the local machine to be running.
- The Cloudflare Quick Tunnel must be running when n8n Cloud needs access to the local Flask API.
- External application forms are not submitted automatically; extracted application links are available for manual submission.
- The optional notification outbox worker is available but requires separate execution or scheduling.
- The n8n workflow is configured externally and is not included as an exported workflow file in this repository.

## Future Enhancements

Potential improvements include:

- Advanced job relevance scoring and configurable candidate profiles.
- Application analytics and performance dashboards.
- Interview scheduling and application progress tracking.
- Improved notification retry handling and monitoring.
- Enhanced application-link processing.
- Additional job-source integrations.
- More comprehensive automated testing.

## Author

**Aman Shah**

B.Tech – Electronics and Computer Science

GitHub: [@Aman2925](https://github.com/Aman2925)

Project Repository: [AI Job Application Management Assistant](https://github.com/Aman2925/AI-Job-Application-Management-Assistant)

---

<p align="center">
  <strong>Built to explore practical AI integration, Python automation, database management, and human-in-the-loop workflow orchestration.</strong>
</p>
