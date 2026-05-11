# OpenGov Pulse (OGP)

A comprehensive government transparency platform providing real-time visibility into government operations across Executive, Legislative, and Judicial arms.

## Features

### Executive Arm (Budget Service)
- Budget allocation tracking by ministry and sector
- Real-time spending monitoring
- Procurement/tender tracking
- Vendor directory and performance metrics

### Legislative Arm (Legislative Service)
- Bill lifecycle tracking
- MP profiles with attendance and voting records
- Vote analytics and party alignment
- Public comments on bills

### Judicial Arm (Judicial Service)
- Court directory with jurisdiction info
- Case tracking and status
- Performance metrics (disposal rates, pending cases)
- Ruling search with precedent flagging

### Citizen Engagement (Citizen Service)
- Grievance submission and tracking
- Citizen feedback surveys
- Encrypted whistleblower channel (RSA-4096 + AES-256-GCM)
- Agency scorecards

### AI-Powered Anomaly Detection (Anomaly Service)
- Statistical detection (IsolationForest, Local Outlier Factor)
- Rule-based detection (single bidder, value overrun, etc.)
- LLM-powered explanations via Claude API
- Alert management dashboard

### Open Data Portal (Data Service)
- Dataset catalog with metadata
- Export in CSV, JSON, and Parquet formats
- Cross-domain search
- API access for researchers and journalists

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              FRONTEND (Next.js + Tailwind)                       │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ │
│  │ Budget   │ │ Bills &  │ │ Courts   │ │ Sectors  │ │ Citizen  │ │ Whistle- │ │
│  │ Dashboard│ │ Voting   │ │ Dashboard│ │ Overview │ │ Feedback │ │ blower   │ │
│  └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘ │
└───────┼────────────┼────────────┼────────────┼────────────┼────────────┼───────┘
        │            │            │            │            │            │
        ▼            ▼            ▼            ▼            ▼            ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              API GATEWAY (Traefik)                               │
│                    Rate Limiting │ Auth │ Load Balancing                        │
└─────────────────────────────────────────────────────────────────────────────────┘
        │            │            │            │            │            │
        ▼            ▼            ▼            ▼            ▼            ▼
┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐
│  Budget    │ │ Legislative│ │  Judicial  │ │  Citizen   │ │  Anomaly   │ │   Data     │
│  Service   │ │  Service   │ │  Service   │ │  Service   │ │  Service   │ │  Service   │
│  (FastAPI) │ │  (FastAPI) │ │  (FastAPI) │ │  (FastAPI) │ │  (FastAPI) │ │  (FastAPI) │
└─────┬──────┘ └─────┬──────┘ └─────┬──────┘ └─────┬──────┘ └─────┬──────┘ └─────┬──────┘
      │              │              │              │              │              │
      └──────────────┴──────────────┴──────────────┴──────────────┴──────────────┘
                                    │
                     ┌──────────────┼──────────────┐
                     ▼              ▼              ▼
              ┌────────────┐ ┌────────────┐ ┌────────────┐
              │ PostgreSQL │ │   Neo4j    │ │   Redis    │
              │ (Primary)  │ │ (Graphs)   │ │  (Cache)   │
              └────────────┘ └────────────┘ └────────────┘
                                    │
                                    ▼
                             ┌────────────┐
                             │   Kafka    │
                             │  (Events)  │
                             └────────────┘
```

## Quick Start

### Prerequisites
- Docker and Docker Compose
- 8GB+ RAM recommended

### Running the Platform

1. Clone the repository:
```bash
git clone https://github.com/your-org/opengov-pulse.git
cd opengov-pulse
```

2. Copy environment variables:
```bash
cp .env.example .env
# Edit .env with your settings (especially JWT_SECRET_KEY and ANTHROPIC_API_KEY)
```

3. Start all services:
```bash
docker-compose up -d
```

4. Access the platform:
- Frontend: http://localhost:3000
- API Gateway: http://localhost
- Traefik Dashboard: http://localhost:8080

### Service Endpoints

| Service | Port | API Docs |
|---------|------|----------|
| Budget Service | 8001 | /docs |
| Legislative Service | 8002 | /docs |
| Judicial Service | 8003 | /docs |
| Citizen Service | 8004 | /docs |
| Anomaly Service | 8005 | /docs |
| Data Service | 8006 | /docs |

## API Examples

### Get Budget Summary
```bash
curl http://localhost/api/v1/budget/budgets/summary?fiscal_year=2024
```

### Submit Grievance
```bash
curl -X POST http://localhost/api/v1/citizen/grievances \
  -H "Content-Type: application/json" \
  -d '{
    "agency_code": "WORKS",
    "category": "SERVICE_DELAY",
    "description": "Road repair delayed for 6 months",
    "region": "Lagos"
  }'
```

### Search Open Data
```bash
curl "http://localhost/api/v1/data/search?q=procurement"
```

### Download Dataset
```bash
curl "http://localhost/api/v1/data/datasets/budgets/download?format=csv" -o budgets.csv
```

## Development

### Running Services Individually

```bash
# Start infrastructure only
docker-compose up -d postgres redis kafka neo4j

# Run a specific service
cd services/budget-service
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

### Running Tests

```bash
# Run all tests
docker-compose exec budget-service pytest

# Run with coverage
docker-compose exec budget-service pytest --cov=app
```

## Security

- **Authentication**: JWT tokens for user sessions, API keys for programmatic access
- **Authorization**: Role-based access control (PUBLIC, JOURNALIST, RESEARCHER, ADMIN, AUDITOR)
- **Encryption**: AES-256-GCM for whistleblower content
- **Audit Trail**: Hash-linked audit log for tamper evidence

## License

Open Government License - see LICENSE file for details.

## Contributing

See CONTRIBUTING.md for guidelines.
