# Email Automation Dashboard

An AI-powered email processing pipeline with a modern React frontend and a FastAPI backend. The system automatically classifies incoming emails, generates replies, routes them for approval or auto-sends, and generates invoices — all from a single dashboard.

## Features

- **AI Email Classification** — Uses Claude (Anthropic) to categorize emails by intent (payment requests, product queries, general inquiries)
- **Automated Reply Generation** — Deterministic keyword matching + AI-powered reply drafts
- **Approval Workflow** — Emails routed to a manual queue for human review before sending
- **Invoice Generation** — Auto-generates PDF invoices for invoice-related emails
- **Gmail Integration** — Fetch and send emails via Gmail API (OAuth2)
- **Real-time Dashboard** — React SPA with live metrics, filtering, search, and email detail views
- **Compose & Simulate** — Compose outbound emails or simulate inbound ones for testing
- **Pipeline Metrics** — Track auto-sent, manual queue, and failed email counts

## Tech Stack

### Backend
- **FastAPI** — REST API + WebSocket
- **SQLAlchemy** — ORM with SQLite
- **Anthropic Claude** — AI classification and reply generation
- **ReportLab** — PDF invoice generation
- **Gmail API** — Email fetch and send via OAuth2

### Frontend
- **React 18** + TypeScript
- **Vite** — Build tool
- **TailwindCSS** — Styling
- **TanStack React Query** — Data fetching and cache management
- **Zustand** — State management
- **Recharts** — Dashboard charts
- **Lucide React** — Icons

## Project Structure

```
├── app/                    # FastAPI backend
│   ├── main.py             # App entry point, middleware, CORS
│   ├── config.py           # Environment config
│   ├── models/             # SQLAlchemy ORM models
│   ├── routes/
│   │   ├── api.py          # JSON API endpoints
│   │   └── dashboard.py    # Server-rendered dashboard
│   ├── services/
│   │   ├── pipeline.py     # Core email processing pipeline
│   │   ├── email_store.py  # DB operations
│   │   ├── invoice_service.py
│   │   ├── claude_client.py
│   │   └── sender_service.py
│   ├── db/                 # Database setup
│   └── utils/              # Validators, helpers
├── frontend/               # React SPA
│   ├── src/
│   │   ├── components/     # UI components
│   │   ├── hooks/          # React Query hooks
│   │   ├── services/       # API client
│   │   └── store/          # Zustand store
│   └── package.json
├── email_filtering/        # Email filtering tests and validation
├── gmail_service/          # Gmail API integration (fetch + send)
├── scripts/                # Utility and migration scripts
├── .env.example            # Environment template
├── requirements.txt        # Python dependencies
├── run.py                  # Backend entry point
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.10+
- Node.js 18+
- An [Anthropic API key](https://console.anthropic.com/)

### 1. Clone the repository

```bash
git clone https://github.com/Harishram4106/Intelligent-Email-Processing-and-Decision-System.git
cd Intelligent-Email-Processing-and-Decision-System
```

### 2. Set up the backend

```bash
# Create virtual environment
python -m venv venv

# Activate it
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
# Copy the example env file
cp .env.example .env

# Edit .env and add your Anthropic API key
# ANTHROPIC_API_KEY=your_real_key_here
```

### 4. Start the backend

```bash
python run.py
```

The API will be available at `http://127.0.0.1:8000`.

### 5. Set up the frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend will be available at `http://localhost:5173`.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/emails` | List emails (filter, search, paginate) |
| `GET` | `/api/emails/{id}` | Get email detail |
| `POST` | `/api/emails/{id}/approve` | Approve and send a queued email |
| `POST` | `/api/emails/{id}/reject` | Reject an email |
| `POST` | `/api/emails/{id}/retry` | Re-queue a failed email |
| `POST` | `/api/emails/compose` | Compose a new outbound email |
| `POST` | `/api/emails/simulate` | Simulate an inbound email |
| `GET` | `/api/metrics` | Pipeline metrics |
| `GET` | `/api/invoice/{id}` | Download generated invoice PDF |

## Gmail Integration (Optional)

To connect real Gmail accounts:

1. Create OAuth2 credentials in [Google Cloud Console](https://console.cloud.google.com/)
2. Enable the Gmail API
3. Download `credentials.json` and place it in `gmail_service/`
4. Run the app — it will prompt for OAuth2 authorization on first use

## Security

- API key authentication via `x-api-key` header
- Rate limiting (500 requests/minute)
- Input validation and sanitization on all endpoints
- Pre-push secret scanner: `python scripts/pre_push_check.py`
- `.gitignore` excludes `.env`, credentials, databases, and build artifacts

## Scripts

| Script | Description |
|--------|-------------|
| `python run.py` | Start the backend server |
| `python scripts/pre_push_check.py` | Scan for secrets before pushing |
| `python scripts/migrate_routing_type.py` | DB migration for routing_type column |
| `python scripts/demo_pipeline.py` | Run a demo of the email pipeline |
| `python scripts/load_test.py` | Load test the API |
| `python test_runner.py` | Run AI classification tests |

## License

MIT
