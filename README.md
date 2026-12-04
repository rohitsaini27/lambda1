# AI Customer Support Agent

AI-powered customer support platform. Customers will submit complaints, and later phases will categorize them, judge priority and sentiment, suggest replies, and trigger automation.

This repository currently contains complaint analysis plus a split between the customer and the agent. The public page only submits a complaint. The agent desk lists the queue, High priority first, and an approved reply is what the customer sees when they check their complaint id. A filled-in `N8N_WEBHOOK_URL` notifies n8n. A filled-in Gmail SMTP setting also emails that reply.

MongoDB is used when `backend/.env` has a connection string. Groq is used only when `GROQ_API_KEY` is set.

## Technology stack

| Area | Choice |
| --- | --- |
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI, Pydantic |
| Database | MongoDB Atlas via PyMongo’s async API |

## Folder structure

```text
ai-support-agent/
├── backend/
│   ├── app/
│   │   ├── api/routes/     # HTTP endpoints
│   │   ├── core/           # settings and error handlers
│   │   ├── db/             # MongoDB connection
│   │   ├── models/         # MongoDB document shapes
│   │   ├── schemas/        # request and response models
│   │   ├── services/       # logic used by the routes
│   │   └── main.py         # FastAPI app
│   ├── .env.example
│   ├── .gitignore
│   └── requirements.txt
├── frontend/
│   ├── src/                # dashboard pages and API calls
│   ├── .env.example
│   ├── package.json
│   └── index.html
└── README.md
```

The project root in this workspace is the folder that contains `backend/` and `frontend/`.

## Environment variables

Copy the example file and edit the placeholders. Do not put real passwords in git.

```text
cd backend
copy .env.example .env
```

| Variable | Purpose |
| --- | --- |
| `MONGODB_URI` | MongoDB Atlas connection string. Leave blank until you have one. |
| `DATABASE_NAME` | Database name inside the cluster. Leave blank until you have one. |
| `GROQ_API_KEY` | Groq API key. Leave blank to skip analysis. |
| `GROQ_MODEL` | Groq model name. Defaults to `openai/gpt-oss-20b`. |
| `AGENT_KEY` | Passphrase for the agent desk. The public form does not use it. |
| `N8N_WEBHOOK_URL` | Local n8n webhook. Leave blank to skip the notification. |
| `SMTP_USER` | Gmail address that sends the approved reply. Leave blank to skip email. |
| `SMTP_PASSWORD` | Gmail app password. Leave blank to skip email. |

`.env` is listed in `backend/.gitignore`.

The API starts with both values empty. When you have Atlas, paste the connection string and database name into `backend/.env` and restart the server. No code change is required.

## Install dependencies

Use Python 3.11 or newer. From the `backend` folder:

```text
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

On macOS or Linux, activate with `source .venv/bin/activate`.

`requirements.txt` installs three packages: FastAPI, Uvicorn, and PyMongo. FastAPI brings in Pydantic.

## Start the API

From the `backend` folder, with the virtual environment active:

```text
uvicorn app.main:app --reload
```

The server listens on `http://127.0.0.1:8000`. Interactive docs are at `http://127.0.0.1:8000/docs`.

With an empty connection string, startup does not create a MongoDB client. The database check runs only when you call `GET /health/db`.

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Reports that the API process is running. Does not contact the database. |
| `GET` | `/health/db` | Pings MongoDB when it is configured. Returns `200` with `not_configured` while the connection string is empty, `200` when the ping succeeds, and `503` when a configured database does not answer. |
| `POST` | `/tickets` | Stores a complaint. Analyzes it when `GROQ_API_KEY` is set. |
| `POST` | `/tickets/{id}/analyze` | Runs Groq on a saved complaint. |
| `GET` | `/tickets` | Lists the newest tickets. Optional `limit` query, from 1 to 100. |
| `GET` | `/tickets/{id}` | Returns one ticket. |
| `PATCH` | `/tickets/{id}` | Changes any of name, email, message, and status. |
| `DELETE` | `/tickets/{id}` | Removes one ticket. |

A ticket body that fails validation returns HTTP 422 even when the database is not configured. A valid create or list call returns HTTP 503 until `MONGODB_URI` and `DATABASE_NAME` are set. An id that is not 24 hex characters returns HTTP 400. A well-formed id that is not in the database returns HTTP 404.

The dashboard on `http://localhost:5173` and `http://127.0.0.1:5173` is allowed by CORS.

## Start the dashboard

Use Node.js 20 or newer. In a second terminal:

```text
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` while the API is running on port 8000. The page shows whether the API and database are reachable, and it calls `/tickets` for the complaint list.

## Check the endpoints

With the server running:

```text
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/health/db
```

You can also open those URLs in a browser.

`/health` returns `{"status":"ok"}` when the process is up.

`/health/db` returns `{"status":"skipped","database":"not_configured"}` while `MONGODB_URI` or `DATABASE_NAME` is empty.

After you add both values and restart, `/health/db` returns `{"status":"ok","database":"connected"}` when MongoDB answers the ping. A wrong URI or an unreachable cluster returns HTTP 503 and `{"detail":"Database is unavailable"}`. The ping waits up to 5 seconds.

Create a ticket once the database check succeeds:

```text
curl -X POST http://127.0.0.1:8000/tickets ^
  -H "Content-Type: application/json" ^
  -d "{\"customer_name\":\"Asha\",\"customer_email\":\"asha@example.com\",\"message\":\"I paid $65 for my subscription, but my account is still inactive.\"}"
```

On macOS or Linux, use `\` instead of `^` to continue the command.

The response includes an `id` for the agent API and a `reference` such as `CS-K7M4P2` for the customer. Status starts as `open`. A later update can set it to `in_progress` or `resolved`.

A saved complaint with no Groq key has `analysis_status` of `skipped`. The agent desk shows **Analyze complaint** on the review card. After you set `GROQ_API_KEY` and restart the API, that button sends the complaint text to Groq.

The customer page is `http://localhost:5173/`. It has the complaint form and a list of complaints sent from that browser. A new complaint gets a short number such as `CS-K7M4P2` and stays in the list, so the customer can refresh and read the reply without typing the number again. A number from another device can be added once. The page does not link to the agent desk.

**Agent desk** is `http://localhost:5173/desk` and asks for `AGENT_KEY`. It lists every complaint. Unanswered High complaints that have waited the longest are first. The desk can search, filter, assign one agent, and save an internal note. The customer does not see the note or the handling record. Listing, editing, analyzing, and approving require that key. Approving stores the reply, the agent name, and the time, and sets the status to `resolved`. The customer sees that reply in their list. When `SMTP_USER` and `SMTP_PASSWORD` are set, the same reply is emailed to the address on the complaint. A mail failure does not undo the approval.

**Remove from queue** is a soft delete: the complaint leaves the live list and can be restored from **Removed**. **Delete forever** removes it from the database. A removed complaint still opens in the customer's list, with a note that it was removed. A forever-deleted complaint is not found.

## n8n webhook

After a complaint is stored and Groq analysis is `completed`, the API POSTs one JSON event to `N8N_WEBHOOK_URL`. Leave that variable blank and no request is sent. A webhook failure does not fail the saved ticket. Email is sent only when an agent approves a reply.

Priority values are `High`, `Medium`, and `Low`. In the n8n IF node, compare `{{ $json.body.priority }}` to `High`. n8n puts the POST body under `body`.

### Build the workflow in the n8n editor

1. Start n8n yourself and open the editor.
2. Create a workflow. Add a **Webhook** node.
   - HTTP Method: `POST`
   - Path: `support-ticket-created`
   - Respond: **Using 'Respond to Webhook' Node**
3. Add an **IF** node. Connect the Webhook output to the IF input.
   - Value 1: `{{ $json.body.priority }}`
   - Operation: is equal to
   - Value 2: `High`
4. On the IF **true** output, add a **Respond to Webhook** node. Response body:

```json
{"result": "HIGH priority"}
```

5. On the IF **false** output, add another **Respond to Webhook** node. Response body:

```json
{"result": "normal priority"}
```

6. Save the workflow. The Webhook node shows two URLs.
   - **Test URL** works only while you click **Listen for test event**. It contains `/webhook-test/`.
   - **Production URL** works after you set the workflow to **Active**. It contains `/webhook/`.
7. Copy the URL you want into `backend/.env`:

```text
N8N_WEBHOOK_URL=http://localhost:5678/webhook/support-ticket-created
```

8. Restart the API. Settings are read once at startup, so a running server will not see the new URL until it restarts.

### Check it yourself

1. Start n8n and activate the workflow, or open the editor and listen for a test event.
2. Put the matching webhook URL in `backend/.env` and restart FastAPI.
3. Submit a complaint from `http://localhost:5173/`.
4. In n8n, open **Executions**. The payload should look like this:

```json
{
  "event": "ticket.created",
  "ticket_id": "6afc1c47b8707d8da8687073",
  "category": "Billing",
  "priority": "High",
  "sentiment": "Negative",
  "customer_message": "I was charged twice for my 499 rupee plan.",
  "suggested_response": "I am sorry you were charged twice. I will check that payment.",
  "created_at": "2026-11-17T09:20:07+00:00"
}
```

5. `priority` of `High` goes to the true branch and the response body is `{"result": "HIGH priority"}`.
6. `Medium` or `Low` goes to the false branch and the response body is `{"result": "normal priority"}`.
7. If Groq does not finish analysis, the API does not call n8n. The ticket is still saved.

## Email

Approving a reply sends one plain-text email when `SMTP_USER` and `SMTP_PASSWORD` are both set. The message goes to the email stored on that complaint. It contains the complaint number and the approved reply. Leave either value blank and the reply is saved with no email. Restart the API after changing `backend/.env`, because settings are read once at startup.
