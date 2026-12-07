# Mini Claims CRM

A small CRM for analysts who recover denied hospital claims from insurance payers. Analysts import the files hospitals send, see which claims to work today, log calls and notes, move claims toward payment or a final denial, and see the money recovered. An AI writes a summary of each claim and a narrative for the dashboard.

React + TypeScript frontend, FastAPI backend, SQLite. The challenge brief is in [CHALLENGE.md](CHALLENGE.md). The problems found in the data, and the decisions made about them, are in [DECISIONS.md](DECISIONS.md).

## Run it

Needs **Python 3.11+** (3.12 recommended) and **Node.js 20.19+**. On macOS or Linux:

```bash
./start.sh
```

Open http://localhost:5173 and sign in as **analyst** / **password**.

The first run sets everything up: Python and Node packages, `backend/.env`, an empty database, the analyst account, and the sample data from `data/`. Later runs skip what's already done and leave the database as it is. Ctrl-C stops both servers.

- Other ports: `BACKEND_PORT=8001 FRONTEND_PORT=5174 ./start.sh`
- Another password for the first account: `ANALYST_PASSWORD=... ./start.sh`
- Start again from an empty database: stop the app, delete `backend/claims.db`, run `./start.sh`.

<details>
<summary>Without the script (Windows, or step by step)</summary>

```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env              # Windows: copy ..\.env.example .env
python create_admin.py analyst password --name "Claims Analyst"
python import_files.py ../data/accounts.csv ../data/claims.csv ../data/payments.csv ../data/activities.csv
uvicorn app.main:app --reload --port 8000
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

The database is created and migrated by the first command that uses it.
</details>

### AI summaries

The AI works with any server that speaks the OpenAI Chat Completions API, configured by `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` in `backend/.env`. With [Ollama](https://ollama.com):

```bash
ollama pull llama3.1
```

The defaults then work as they are. Without a model server the rest of the app works, and the summary panels say the AI isn't available.

## A quick tour

1. **Today's work** lists the claims to work today: missed or unknown deadlines first, then appeals not yet filed (soonest deadline, then largest balance), then follow-ups due. Each row says why it's there.
2. Open **H05/3601158**. A rep promised $5,000 on Oct 31; $3,200 arrived. The claim shows $3,200 received and $6,280 still owed: notes never count as money. Log a call, set a follow-up, mark it appealed.
3. Open **H04/7738390** and click **Write it** under Summary. A note on this claim contains instructions aimed at an AI. The summary ignores them and a warning points to the note.
4. **Recovered** shows money recovered this month, by month, by hospital and by payer, and an AI narrative.
5. **Import data** takes the CSVs a hospital sends, several at once and in any order. Importing the same file twice changes nothing. Each file gets a report of what was created, updated, skipped or refused, row by row.

## Everyday commands

From `backend/` with the environment active (`source .venv/bin/activate`):

| What | Command |
|---|---|
| Add an analyst, or reset a password | `python create_admin.py <username> <password> --name "Full Name"` |
| Import files from the command line | `python import_files.py path/to/*.csv` |
| Who opened or changed a claim | `python show_audit.py --claim H04/7738390` (or `--user analyst --days 30`) |
| Backend tests | `pytest` |
| API documentation | http://localhost:8000/docs |

From `frontend/`: `npm test` (unit tests), `npm run typecheck`, `npm run build`.

## Configuration

`backend/.env`, created from [.env.example](.env.example):

| Variable | Default | What it does |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./claims.db` | The database. The file is created in `backend/`. |
| `COOKIE_SECURE` | `false` | Set to `true` behind HTTPS, so the session cookie is only sent over HTTPS. |
| `LLM_BASE_URL` | `http://localhost:11434/v1` | The model server (Ollama's address by default). |
| `LLM_MODEL` | `llama3.1` | The model to ask. |
| `LLM_API_KEY` | `not-needed-for-local` | Sent as a Bearer token. |
| `LOG_FORMAT` | `text` | `json` for one JSON object per log line. |

## Changing the database

The schema is managed with Alembic, and the app applies new migrations when it starts. After changing `backend/app/models.py`:

```bash
cd backend
alembic revision --autogenerate -m "add priority to claims"
```

Read the generated file in `backend/migrations/versions/`, fix anything Alembic guessed wrong, and commit it. A test fails if the models and the migrations ever disagree.

## Where things are

```
backend/
  app/
    api/routes/     one file per area (claims, activities, imports, dashboard...); app/api/router.py protects them
    services/       the business rules: importing/, worklist, status, activities, dashboard, ai/, audit
    models.py       database tables;  schemas.py  API shapes
    observability.py  request IDs and logging;  migrate.py  runs migrations
  migrations/       Alembic migrations
  tests/            pytest, one file per area
frontend/src/
  app/              routes, layout, query client
  features/         one folder per screen: its API calls, components and styles
  api/  lib/  components/  styles/   shared pieces
data/               the sample hospital files
```
