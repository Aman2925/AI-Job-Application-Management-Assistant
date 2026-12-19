# AI Job Application Management Assistant

An AI-powered job discovery and application management system that automates job collection, relevance screening, notifications, and application tracking using Python, locally hosted LLMs, MySQL, and n8n.

## Overview

Searching for relevant job opportunities across multiple referral channels can be time-consuming. This project automates job discovery and initial screening, helping candidates identify opportunities aligned with their skills, experience, and career preferences.

The system scans Telegram referral channels, extracts individual job opportunities, evaluates their relevance using a locally hosted LLM, stores structured records in MySQL, and sends eligible opportunities to Telegram for human review.

Applications can proceed through Gmail only after user approval. When recruiter email addresses are unavailable, the system can extract application URLs for manual submission.

## Key Features

- **Automated Job Discovery:** Scans Telegram referral channels using Telethon.
- **AI-Powered Job Extraction:** Uses Ollama with Llama 3.2 for local job information extraction.
- **Candidate-Role Matching:** Evaluates opportunities against predefined role and skill preferences.
- **Job Classification:** Categorises opportunities into ACCEPT, REVIEW, and REJECT decisions.
- **Duplicate Prevention:** Uses MySQL records and Telegram message identifiers to avoid repeated processing.
- **Notification Automation:** Integrates Python, Flask APIs, and n8n to deliver job notifications.
- **Human-in-the-Loop Approval:** Allows users to review and approve or reject opportunities before application processing.
- **Email Application Workflow:** Sends approved applications through Gmail with a resume attachment.
- **Application Link Discovery:** Extracts application URLs for opportunities without recruiter email addresses.
- **Application Tracking:** Maintains notification and application statuses in MySQL.

## Technology Stack

| Category             | Technologies               |
| -------------------- | -------------------------- |
| Programming          | Python                     |
| AI / LLM             | Ollama, Llama 3.2          |
| Database             | MySQL                      |
| Workflow Automation  | n8n Cloud                  |
| API Development      | Flask                      |
| Telegram Integration | Telethon, Telegram Bot API |
| Email Integration    | Gmail                      |
| HTTP Requests        | Requests                   |
| Configuration        | Python Dotenv              |
| Version Control      | Git, GitHub                |

## System Architecture

The system follows a modular architecture connecting Telegram job discovery, local AI processing, database management, workflow automation, and human-approved application processing.

```mermaid
flowchart TD
    A["Telegram Referral Groups"] --> B["Telethon Job Scanner"]

    B --> C["Ollama - Llama 3.2"]
    C --> D["Job Extraction"]
    D --> E["Python Classification & Matching"]

    E --> F[("MySQL Database")]

    B --> G["n8n Cloud Webhook"]
    F --> G

    G --> H["Telegram Job Notification"]
    H --> I{"User Decision"}

    I -->|Approve| J["Application Processing"]
    I -->|Reject| K["Record Rejection"]

    J --> L{"Recruiter Email Available?"}

    L -->|Yes| M["Gmail Application"]
    L -->|No| N["Application URL Discovery"]

    M --> O["Application Status Update"]
    N --> P["Manual Application Submission"]

    O --> F
    K --> F

    Q["Flask Notification API"] <-->|HTTP Requests| G
    R["Cloudflare Quick Tunnel"] <--> Q
```

### Architecture Components

| Component                    | Responsibility                                                                 |
| ---------------------------- | ------------------------------------------------------------------------------ |
| Telethon                     | Retrieves Telegram job posts                                                   |
| Ollama                       | Extracts structured job information locally                                    |
| Python Classification Engine | Matches opportunities against candidate criteria                               |
| MySQL                        | Stores jobs, classifications, and application records                          |
| n8n Cloud                    | Orchestrates notifications and approval workflows                              |
| Telegram Bot                 | Delivers job notifications and collects decisions                              |
| Flask API                    | Handles authenticated notification and application-status requests             |
| Cloudflare Tunnel            | Exposes the local Flask API to n8n Cloud                                       |
| Gmail                        | Sends approved application emails when recruiter contact details are available |

**Human-in-the-loop:** Applications requiring an email are sent only after user approval. Opportunities containing application URLs can be reviewed and submitted manually.

## Project Structure

```text
AI-Job-Application-Management-Assistant/
│
├── screenshots/
│   ├── Job_classification.png
│   ├── my-sql-job-records.png
│   ├── telegram-email-approval-preview.jpg
│   └── n8n-automation-workflow.png
│
├── database.py
├── fetch_groups.py
├── job_filter.py
├── migrate_historical_jobs.py
├── notification_api.py
├── notification_worker.py
├── prepare_applications.py
├── review_jobs.py
├── start_flask_tunnel.sh
├── telegram_job_scanner.py
│
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Workflow Screenshots

### 1. Telegram Email Approval Preview

The system sends an application email preview to Telegram, allowing the user to review and approve or decline before proceeding.

![Telegram Email Approval Preview](./screenshots/telegram-email-approval-preview.jpg)

### 2. n8n Automation Workflow

The n8n workflow coordinates job processing, Telegram notifications, approval handling, application processing, Gmail integration, and application-status updates.

![n8n Automation Workflow](./screenshots/n8n-automation-workflow.png)

### 3. Job Classification Results

The Python classification engine evaluates job opportunities against predefined candidate roles, eligibility criteria, and skill requirements. Opportunities are categorised as ACCEPT, REVIEW, or REJECT.

![Job Classification Results](./screenshots/Job_classification.png)

### 4. MySQL Job Records

MySQL stores extracted job opportunities, classification decisions, and application-related records, providing persistent storage and duplicate prevention.

![MySQL Job Records](./screenshots/my-sql-job-records.png)

## Installation and Setup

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

Create a `.env` file using the provided example:

```bash
cp .env.example .env
```

Update the configuration with your own credentials:

- MySQL connection details
- Telegram API credentials
- n8n webhook URL and authentication secret
- Flask notification API secret

Never commit your actual `.env` file or Telegram session files.

### 5. Configure MySQL

Create a MySQL database and configure the required tables.

The database layer manages job records, application statuses, and notification delivery tracking.

Configure the database connection using the environment variables provided in `.env.example`.

### 6. Configure Ollama

Install Ollama and download the model:

```bash
ollama pull llama3.2:3b
```

Ensure the local Ollama service is running before starting the scanner.

### 7. Configure External Integrations

The complete workflow also requires:

- Telegram API credentials and an authorised Telegram session.
- A Telegram bot for notifications and approval interactions.
- An n8n workflow configured with the required webhook and HTTP endpoints.
- Gmail credentials and a resume attachment configured in the workflow.
- Flask API access through a secure tunnel when using n8n Cloud.

External integrations must be configured independently. Credentials and production workflow exports are not included in this repository.

## Application Workflow

1. The scanner retrieves messages from configured Telegram referral channels.
2. The local LLM extracts individual job opportunities and relevant information.
3. Python classification evaluates role relevance and candidate compatibility.
4. MySQL stores new opportunities and prevents duplicate processing.
5. Eligible opportunities are sent to n8n for Telegram notification.
6. The user reviews each opportunity and approves or rejects it.
7. Approved opportunities with recruiter email addresses can proceed through Gmail.
8. Application URLs can be extracted for opportunities without recruiter email addresses.
9. Notification and application statuses are tracked through MySQL and the Flask API.

## Cost Considerations

The AI processing component uses a locally hosted Ollama model instead of a paid LLM API.

The project uses locally hosted components and existing automation services. External service subscriptions, hosting, and account limits may introduce costs depending on deployment choices.

## Security

- Credentials are loaded through environment variables.
- `.env` files are excluded through `.gitignore`.
- Telegram session files are excluded from version control.
- Database credentials and API secrets are not stored in source code.
- Production integrations should use appropriately secured credentials.
- Human approval is required before email applications are sent.

## Current Scope and Limitations

- Telegram scanning and job classification are automated.
- Human approval is required before email applications are sent.
- Gmail application delivery is supported through the configured n8n workflow.
- Application link extraction is available; completing external application forms remains a manual step.
- The n8n workflow and external service credentials must be configured separately.
- The local scanner and Ollama components require the local machine to be running.
- The Cloudflare Quick Tunnel must be running when n8n Cloud needs to access the local Flask API.

## Future Enhancements

- Improved job relevance scoring and classification.
- Application analytics dashboard.
- Interview and application progress tracking.
- Enhanced notification retry handling and monitoring.
- Improved application-link processing.

## Author

**Aman Shah**

- GitHub: [Aman2925](https://github.com/Aman2925)
- Project Repository: [AI Job Application Management Assistant](https://github.com/Aman2925/AI-Job-Application-Management-Assistant)

---

_Built as a practical project exploring AI-assisted job discovery, Python automation, database management, and human-in-the-loop workflow orchestration._
