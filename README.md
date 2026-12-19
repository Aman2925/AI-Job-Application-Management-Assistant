# AI Job Application Management Assistant

An AI-powered job discovery and application management system that automates job collection, relevance screening, notifications, and application tracking using Python, local LLMs, MySQL, and n8n.

## Overview

Searching for relevant job opportunities across multiple referral channels can be time-consuming. This project automates the discovery and initial screening process, helping candidates identify opportunities aligned with their skills and career preferences.

The system scans Telegram referral channels, extracts job information, evaluates role relevance using a locally hosted LLM, stores structured records in MySQL, and sends eligible opportunities to Telegram for human review.

Applications are sent through Gmail only after user approval. When a recruiter email is unavailable, the system can identify application URLs for manual submission.

## Key Features

- **Automated Job Discovery:** Scans Telegram referral channels using Telethon.
- **AI-Powered Job Extraction:** Uses Ollama with Llama 3.2 for local job information extraction and classification.
- **Candidate-Role Matching:** Evaluates job opportunities against predefined role and skill preferences.
- **Duplicate Prevention:** Uses MySQL constraints and message identifiers to avoid processing the same opportunity repeatedly.
- **Notification Automation:** Integrates Flask APIs and n8n to deliver job notifications.
- **Human-in-the-Loop Approval:** Allows the user to review and approve or reject opportunities before email applications are sent.
- **Email Application Workflow:** Sends approved applications through Gmail with a resume attachment.
- **Application Link Discovery:** Extracts application URLs from individual job opportunity records.
- **Application Tracking:** Stores notification and application statuses in MySQL.

## Technology Stack

| Category             | Technologies               |
| -------------------- | -------------------------- |
| Programming          | Python                     |
| AI / LLM             | Ollama, Llama 3.2          |
| Database             | MySQL                      |
| Automation           | n8n                        |
| API Development      | Flask                      |
| Telegram Integration | Telethon, Telegram Bot API |
| Email Integration    | Gmail                      |
| HTTP Requests        | Requests                   |
| Configuration        | Python Dotenv              |

## Project Structure

## System Architecture

The system follows a modular, event-driven architecture that connects Telegram job discovery, local AI processing, database management and human-approved application workflows.

```mermaid
flowchart TD
    A["Telegram Referral Groups"] --> B["Telethon Job Scanner"]

    B --> C["Ollama - Llama 3.2"]
    C --> D["Job Extraction & Classification"]
    D --> E["Candidate-Job Matching"]

    E --> F[("MySQL Database")]

    F --> G["n8n Cloud Workflow"]

    G --> H["Telegram Job Notification"]
    H --> I{"User Decision"}

    I -->|Approve| J["Application Processing"]
    I -->|Reject| K["Record Rejection in MySQL"]

    J --> L{"Recruiter Email Available?"}

    L -->|Yes| M["Gmail Application"]
    L -->|No| N["Application URL Discovery"]

    M --> O["Update Application Status"]
    N --> P["Manual Application Submission"]

    O --> F
    K --> F

    Q["Flask Notification API"] <-->|HTTP Requests| G
    R["Cloudflare Quick Tunnel"] <--> Q
    S["Local Mac Environment"] --- B
    S --- C
    S --- F
    S --- Q
```

### Architecture Components

| Component                    | Responsibility                                                                 |
| ---------------------------- | ------------------------------------------------------------------------------ |
| Telethon                     | Retrieves Telegram job posts                                                   |
| Ollama                       | Extracts structured job information locally                                    |
| Python Classification Engine | Matches opportunities against candidate criteria                               |
| MySQL                        | Stores jobs, classifications and application records                           |
| n8n Cloud                    | Orchestrates notifications and approval workflows                              |
| Telegram Bot                 | Delivers job notifications and collects decisions                              |
| Flask API                    | Handles authenticated notification and application-status requests             |
| Cloudflare Tunnel            | Exposes the local Flask API to n8n Cloud                                       |
| Gmail                        | Sends approved application emails when recruiter contact details are available |

**Human-in-the-loop:** Applications requiring an email are sent only after user approval. Opportunities containing application URLs can be reviewed and submitted manually.

```text
AI-Job-Application-Management-Assistant/
│
├── database.py
├── job_filter.py
├── telegram_job_scanner.py
├── notification_api.py
├── notification_worker.py
├── prepare_applications.py
├── reclassify_jobs.py
├── review_jobs.py
├── migrate_historical_jobs.py
│
├── start_flask_tunnel.sh
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/AI-Job-Application-Management-Assistant.git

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

The complete schema and setup instructions will be documented separately.

### 6. Configure Ollama

Install Ollama and download the model:

```bash
ollama pull llama3.2:3b
```

Ensure the local Ollama service is running before starting the scanner.

### 7. Configure External Integrations

The complete workflow also requires:

- Telegram API credentials and an authorized Telegram session.
- A Telegram bot for notifications and approval interactions.
- An n8n workflow configured with the required webhook and HTTP endpoints.
- Gmail credentials and a resume attachment configured in the workflow.
- Flask API access through a secure tunnel when using n8n Cloud.

External integrations must be configured independently; credentials and production workflow exports are not included in this repository.

## Workflow Screenshots

### Telegram Email Approval Preview

The system generates an application email preview and sends it to Telegram, where the user can review and approve or decline before proceeding

![Telegram Email Approval Preview](./screenshots/telegram-email-approval-preview.jpg)

## Application Workflow

1. The scanner retrieves messages from configured Telegram referral channels.
2. The LLM extracts and classifies individual job opportunities.
3. Python filtering evaluates role relevance and candidate compatibility.
4. MySQL stores new opportunities and prevents duplicate processing.
5. Eligible jobs are sent to n8n for Telegram notification.
6. The user reviews each opportunity and approves or rejects it.
7. Approved opportunities with recruiter email addresses can proceed through Gmail.
8. Application URLs can be extracted for opportunities without recruiter email addresses.
9. Application and notification statuses are tracked in MySQL.

## Cost Considerations

The AI processing component uses a locally hosted Ollama model rather than a paid LLM API.

The project is designed around locally hosted components and existing automation services. External service subscriptions, hosting, and account limits may introduce costs depending on deployment choices.

## Security

- Credentials are loaded through environment variables.
- `.env` files are excluded through `.gitignore`.
- Telegram session files are excluded from version control.
- Local database credentials and API secrets are not stored in source code.
- Production integrations must use appropriately secured credentials.

## Current Scope and Limitations

- Telegram scanning and job classification are automated.
- Human approval is required before email applications are sent.
- Gmail application delivery is supported through the configured n8n workflow.
- Application link extraction is available; completing external application forms remains a manual step.
- The n8n workflow and service credentials must be configured separately.

## Future Enhancements

- Automated application-link detection and notifications.
- Improved job relevance scoring.
- Application analytics dashboard.
- Interview and application progress tracking.
- Enhanced retry handling and monitoring.

## Author

**Aman Shah**

GitHub: [YOUR GITHUB PROFILE](https://github.com/YOUR_USERNAME)

LinkedIn: [YOUR LINKEDIN PROFILE](https://www.linkedin.com/)

---

_Built as a practical project exploring AI-assisted job discovery, data processing, database management, and workflow automation._
