# CremaChat

CremaChat is an AI chat assistant built with FastAPI and Gradio. It is the stand-alone
version of the CremaChat page in the Frappe app `crema`. Accounts and chats are saved
in a SQLite file or a PostgreSQL server, and you can use a local model (Ollama) or a cloud model (Gemini, OpenAI, OpenRouter,
Anthropic).

## What it does

- **Chat page** (`/chat`): send a message and see the reply as the model writes it.
  Replies are Markdown.
- **Continue where you left off:** when you open the page, your last chat opens with
  its full history.
- **Chat list:** the list on the right shows your chats, most recently used first.
  Click a chat to open it and continue it. A chat's title is its first message.
- **New chat:** creates a new chat session in the database. If the open chat has no
  messages yet, it is used again, so empty chats do not pile up.
- **Delete a chat:** the bin button above the chat deletes the open chat from the
  database, with all its messages. It cannot be undone.
- **Provider and model:** set in `.env`, not on the page (see [Settings](#settings)).
  All users get the same model.
- **Personality:** Crema is snarky and funny, like a clever friend who helps you while
  rolling their eyes.
  - It always gives the full, correct answer first, with one or two jokes at most.
  - It makes jokes about the situation, never about the user.
  - When the user is stressed or the topic is serious, it stops the jokes and is kind.
- **Hyderabadi mode:** a box in the panel on the left, under **Log out**.
  - When it is on, Crema replies in Hyderabadi (Deccani Hindi-Urdu in Roman letters),
    also when you write in English. Code and technical terms stay in English.
  - Each chat remembers the mode you set last in it (column `hyderabadi`), on any
    device. A new chat starts with the mode the box shows.
- **Provider and model:** the panel on the left shows the provider and the model
  from `.env`, under the Hyderabadi mode box.
- **History:** each chat is saved in SQLite, like the Crema Assistant DocType in Frappe.
  With each new message, the model gets the last 20 messages (`MAX_HISTORY`).
- **Look:** the page uses the `gstaff/sketch` Gradio theme (`THEME` in `crema_chat.py`), with normal text sizes, and Gradio's footer is
  hidden.
- **Sign up, log in, log out:** each user has an account, and sees only their own
  chats.
  - The sign-up page (`/signup`) creates an account: first name, last name,
    user name and password.
  - The chat page shows a login page first, with a **Sign up** button under **Login**.
  - The **Log out** button is in the panel on the left, under your name.
  - The REST API uses JWT access tokens.
- **REST API** (`/api`, documented at `/docs`): create an account, log in, list
  providers, create and open chats, and send messages.

## Requirements

- Python 3.12 or newer, and [uv](https://docs.astral.sh/uv/).
- At least one LLM: [Ollama](https://ollama.com) running locally, or an API key for a
  cloud provider.
- Internet on start, to download the theme. Without it, the app uses Gradio's Glass
  theme.

## Setup

1. Install the packages:
   ```bash
   uv sync
   ```
2. Copy `.env.example` to `.env`.
3. Set up at least one LLM provider in `.env` (see [Settings](#settings)). For Ollama,
   start it and download a model:
   ```bash
   ollama pull llama3.2
   ```

## Run

```bash
uv run uvicorn crema_chat:app --reload --port 8100 --timeout-graceful-shutdown 3
```

Open http://127.0.0.1:8100/chat. On the login page, click **Sign up** to create your
account (or open http://127.0.0.1:8100/signup), then log in.

- On each start, the app runs the database migrations that are new (see
  [Migrations](#migrations)). On the first start, this creates the SQLite file
  `crema_chat.db` in the project folder, with the `users` and `chat_sessions` tables.
- `--timeout-graceful-shutdown 3` stops a reload from hanging while a chat tab is open.
- Port 8100 keeps the app clear of the Frappe bench, which uses port 8000.
- `--reload` restarts the server when a `.py` file changes. After you change `.env`,
  restart the server yourself.

## Settings

All settings are in `.env`. No setting is required.

| Setting | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | (empty) | A PostgreSQL server for the accounts and chats: `postgresql://user:password@host/database?sslmode=require`. When it is empty, the SQLite file is used. |
| `SQLITE_PATH` | `crema_chat.db` | The SQLite file with the chats. A relative path is inside the project folder. The file and its folder are created when they do not exist. |
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` | The Ollama server. |
| `OLLAMA_MODEL` | `llama3.2` | The Ollama model. |
| `GEMINI_API_KEY` | (empty) | Turns on Gemini. `GOOGLE_API_KEY` also works. |
| `GEMINI_MODEL` | (empty) | The Gemini model. |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | (empty) | Turns on OpenAI, and its model. |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | (empty) | Turns on OpenRouter, and its model. |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | (empty) | Turns on Anthropic, and its model. |
| `DEFAULT_PROVIDER` | `Ollama` | The provider that answers the chat page. |
| `SYSTEM_PROMPT` | the Crema personality | Replaces `SNARKY_PROMPT` from `backend/prompts.py`. Hyderabadi mode always uses `HYD_SNARKY_PROMPT`. |
| `MAX_HISTORY` | `20` | How many earlier messages the model gets. |
| `JWT_SECRET` | (random on each start) | Signs the login tokens. At least 32 characters; make one with `openssl rand -hex 32`. When it is empty, API tokens stop working each time the server restarts. |
| `JWT_EXPIRE_MINUTES` | `1440` | How long a login token works. The default is one day. |

The chat page uses `DEFAULT_PROVIDER` and that provider's model setting. A cloud
provider needs both its API key and its model, for example `GEMINI_API_KEY` and
`GEMINI_MODEL`. When `DEFAULT_PROVIDER` is not set up, the first provider that is set
up answers: Ollama.

## Database

By default, the accounts and chats are in one SQLite file (`SQLITE_PATH`). SQLite is part of Python, so there is
no database server to install. To back up the chats, stop the app and copy the file.
To start with no chats, stop the app and delete the file and its `-wal` and `-shm`
files.

### PostgreSQL

On a host without a permanent disk, for example the Render free tier, the SQLite file
is lost on each restart. Use a PostgreSQL server there:

1. Create a database, for example a free one at [Neon](https://neon.tech), and copy
   its connection string.
2. Set `DATABASE_URL` to the connection string: in `.env` on your computer, or in the
   environment variables of the host. Do not commit it; it contains the password.
3. Start the app. It creates the tables (see [Migrations](#migrations)).

The app does not copy data between SQLite and PostgreSQL. A new database starts with
no accounts and no chats.

### Migrations

A migration is a file in `migrations/versions` that changes the layout of the
database, for example adds a column. [Alembic](https://alembic.sqlalchemy.org) runs
them, and keeps the number of the last one in the table `alembic_version`.

- On each start, the app runs the migrations that the database does not have yet. A
  new database gets all of them. You do not have to run a command.
- A database from before the migrations (version 0.3.2 or older) is brought up to
  date on the first start. Its accounts and chats are kept.

| Migration | Does |
| --- | --- |
| `0001_create_tables.py` | Creates `users` and `chat_sessions`, when they do not exist. |
| `0002_add_user_names.py` | Adds `first_name` and `last_name` to `users`. |
| `0003_add_chat_hyderabadi.py` | Adds `hyderabadi` to `chat_sessions`. |

To change a table:

1. Change the class in `backend/database.py`.
2. Create the migration file, and check what it does:
   ```bash
   uv run alembic revision --autogenerate -m "add a column"
   ```
3. Start the app, or run `uv run alembic upgrade head`.

To undo the last migration, run `uv run alembic downgrade -1`.

### Tables

Table `users`:

| Column | Type | Purpose |
| --- | --- | --- |
| `username` | text | The user name: 3 to 40 of `a-z 0-9 _ . -`. |
| `password_hash` | text | The scrypt hash of the password, with its salt. The password itself is not stored. |
| `created_at` | datetime | When the account was created. |
| `first_name` | text | The first name. Empty for accounts from before version 0.4.0. |
| `last_name` | text | The last name. Empty only for accounts made before the names were added. |

Table `chat_sessions`:

| Column | Type | Purpose |
| --- | --- | --- |
| `id` | text | The chat id, for example `chat-3f9a…` |
| `user` | text | The owner: a `username` from `users`. |
| `title` | text | The first message, shortened. "New chat" until then. |
| `session_started` | datetime | When the chat was created. |
| `updated_at` | datetime | The time of the last message. The chat list is sorted by it. |
| `chat_memory` | JSON | The messages: `[{"role": "user" or "assistant", "content": "..."}]` |
| `hyderabadi` | boolean | The Hyderabadi mode set last in this chat. Off for chats from before version 0.5.0. |

The system prompt is not saved in the chat. It is added each time the model is called,
so a changed prompt applies to old chats too.

## API

| Method | Path | Does |
| --- | --- | --- |
| POST | `/api/auth/register` | Create an account. |
| POST | `/api/auth/login` | Log in and get an access token. |
| GET | `/api/auth/me` | The account of the token. |
| GET | `/api/providers` | The providers set up in `.env`, with their default models. |
| GET | `/api/sessions` | Your chats, most recently used first. |
| POST | `/api/sessions` | Create a new chat. |
| GET | `/api/sessions/{id}` | One chat with its messages. |
| POST | `/api/sessions/{id}/messages` | Send a message and save it with the reply. |

All routes except `register` and `login` need the header
`Authorization: Bearer <token>`. Without a valid token, the response is 401. A chat of
another user gives 404.

### Log in

`register` takes JSON:
`{"first_name": "Asif", "last_name": "Patel", "username": "asif", "password": "..."}`.
`first_name` and `last_name` are required. The password must have 8 to 128 characters. A user name that
is taken gives 409.

`login` takes form fields, not JSON, as in the OAuth2 password flow:

```bash
curl -X POST http://127.0.0.1:8100/api/auth/login \
  -d "username=asif" --data-urlencode "password=a long password"
```

The response is `{"access_token": "...", "token_type": "bearer", "expires_in": 86400}`.
The token works for `JWT_EXPIRE_MINUTES`; after that, log in again. In `/docs`, the
**Authorize** button logs in and adds the token to each request.

### Send a message

The body for a message is `{"message": "...", "provider": "Gemini", "model": "..."}`.
`provider` and `model` are optional; without them, `DEFAULT_PROVIDER` and its model
answer, as on the chat page. The response is `{"reply": "..."}`.

```bash
curl -X POST http://127.0.0.1:8100/api/sessions/<id>/messages \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"message": "Tell me a joke", "provider": "Ollama", "model": "llama3.2:latest"}'
```

## Project layout

```
crema_chat.py              FastAPI app: API under /api, Gradio pages at /chat and /signup, theme
backend/config.py          Settings from .env
backend/prompts.py         The assistant's personality: the normal and the Hyderabadi system prompt
backend/database.py        Database connection, the users and chat_sessions tables, database setup
backend/security.py        Password hashes and JWT access tokens
backend/user_store.py      Create users and check their passwords
backend/auth_api.py        REST API routes for accounts and login
backend/chat_store.py      Create, list, open and save chat sessions
backend/providers.py       The LLM providers from .env, their clients and models
backend/llm.py             Calls the model and streams the reply
backend/api.py             REST API routes for chats
frontend/crema_chat.py     The Gradio chat page and its styles
frontend/signup.py         The Gradio sign-up page
alembic.ini                Alembic settings
migrations/env.py          Runs the migrations on the app's database
migrations/versions/       The migrations, in order
```

## Troubleshooting

| Problem | Cause and fix |
| --- | --- |
| The page does not load. | The code has an error. Look at the uvicorn terminal for a traceback, fix the file, and save. |
| "Cannot reach Ollama" | Ollama is not running. Start it, or check `OLLAMA_BASE_URL`. |
| "… does not know this model" | The model name in `.env` is wrong, or the model is not downloaded (`ollama pull <model>`). |
| The API gives 401 after a restart | `JWT_SECRET` is not set, so each start makes a new secret. Set it in `.env`, and log in again. |
| The login page refuses the account | The account does not exist yet (click **Sign up**), or the user name has upper-case letters. |
| "…_MODEL is not set in .env" | `DEFAULT_PROVIDER` is a cloud provider with no model. Set its model, for example `GEMINI_MODEL`. |
| Another provider answers than the one in `DEFAULT_PROVIDER` | Its API key is not in `.env`, the name is spelled differently (`Ollama`, `Gemini`, `OpenAI`, `OpenRouter`, `Anthropic`), or the server was not restarted after the change. |
| Warning: theme created for another Gradio version | The theme was made for an older Gradio. It works, but some styles can differ. |

## Limits

- Anyone who can reach the server can create an account, and then use your LLM API
  keys. On a public server, limit who can reach `/signup` and `/api/auth/register`.
- There is no route to change a password or delete an account.
- A token cannot be cancelled before it expires. To cancel all tokens, change
  `JWT_SECRET`.
- Use HTTPS on a public server. With plain HTTP, passwords and tokens can be read on
  the network.
- SQLite is for one machine. Keep the file on a local disk, and do not share it
  between two servers.
- On a host without a permanent disk, the SQLite file is lost on each deploy or
  restart, and the accounts and chats with it. Use `DATABASE_URL` there (see
  [PostgreSQL](#postgresql)).
