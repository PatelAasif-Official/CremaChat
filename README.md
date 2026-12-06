# CremaChat

CremaChat is an AI chat assistant built with FastAPI and Gradio. It is the stand-alone
version of the CremaChat page in the Frappe app `crema`. Chats are saved in MySQL, and
you can use a local model (Ollama) or a cloud model (Gemini, OpenAI, OpenRouter,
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
- **Provider and model:** pick the provider and the model above the chat.
  - A provider is listed when its API key is in `.env`. Ollama is always listed.
  - The model list comes from the provider. You can also type a model name that is
    not listed.
  - Your browser remembers the last choice.
- **Personality:** Crema is snarky and funny, like a clever friend who helps you while
  rolling their eyes.
  - It always gives the full, correct answer first, with one or two jokes at most.
  - It makes jokes about the situation, never about the user.
  - When the user is stressed or the topic is serious, it stops the jokes and is kind.
- **History:** each chat is saved in MySQL, like the Crema Assistant DocType in Frappe.
  With each new message, the model gets the last 20 messages (`MAX_HISTORY`).
- **Look:** the page uses the `harsh8001/skymist` Gradio theme, and Gradio's footer is
  hidden.
- **REST API** (`/api`, documented at `/docs`): list providers, create and open chats,
  and send messages.

## Requirements

- Python 3.12 or newer, and [uv](https://docs.astral.sh/uv/).
- MariaDB or MySQL. The app creates its own database.
- At least one LLM: [Ollama](https://ollama.com) running locally, or an API key for a
  cloud provider.
- Internet on start, to download the theme. Without it, the app uses Gradio's Glass
  theme.

## Setup

1. Install the packages:
   ```bash
   uv sync
   ```
2. Copy `.env.example` to `.env`, and set `MYSQL_PASS`.
3. Set up at least one LLM provider in `.env` (see [Settings](#settings)). For Ollama,
   start it and download a model:
   ```bash
   ollama pull llama3.2
   ```

## Run

```bash
uv run uvicorn crema_chat:app --reload --port 8100 --timeout-graceful-shutdown 3
```

Open http://127.0.0.1:8100/chat.

- On the first start, the app creates the `crema_chat` database (utf8mb4) and the
  `chat_sessions` table.
- `--timeout-graceful-shutdown 3` stops a reload from hanging while a chat tab is open.
- Port 8100 keeps the app clear of the Frappe bench, which uses port 8000.
- `--reload` restarts the server when a `.py` file changes. After you change `.env`,
  restart the server yourself.

## Settings

All settings are in `.env`. Only `MYSQL_PASS` is required.

| Setting | Default | Purpose |
| --- | --- | --- |
| `MYSQL_PASS` | (required) | The MySQL/MariaDB password. |
| `MYSQL_USER` | `root` | The MySQL user. |
| `MYSQL_HOST` | `127.0.0.1` | The MySQL server. |
| `MYSQL_PORT` | `3306` | The MySQL port. |
| `MYSQL_DB` | `crema_chat` | The database. It is created when it does not exist. |
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` | The Ollama server. |
| `OLLAMA_MODEL` | `llama3.2` | The Ollama model selected first. |
| `GEMINI_API_KEY` | (empty) | Turns on Gemini. `GOOGLE_API_KEY` also works. |
| `GEMINI_MODEL` | (empty) | The Gemini model selected first. |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | (empty) | Turns on OpenAI, and its first model. |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | (empty) | Turns on OpenRouter, and its first model. |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | (empty) | Turns on Anthropic, and its first model. |
| `DEFAULT_PROVIDER` | `Ollama` | The provider selected in a new browser. |
| `SYSTEM_PROMPT` | the Crema personality | Replaces the prompt in `backend/prompts.py`. |
| `MAX_HISTORY` | `20` | How many earlier messages the model gets. |
| `DEFAULT_USER` | `guest` | The owner of the chats while there is no login. |

When a provider's model setting is empty, the first model in its list is selected.

## Database

Table `chat_sessions`:

| Column | Type | Purpose |
| --- | --- | --- |
| `id` | varchar(64) | The chat id, for example `chat-3f9a…` |
| `user` | varchar(140) | The owner. `guest` (`DEFAULT_USER`) until there is a login. |
| `title` | varchar(140) | The first message, shortened. "New chat" until then. |
| `session_started` | datetime | When the chat was created. |
| `updated_at` | datetime | The time of the last message. The chat list is sorted by it. |
| `chat_memory` | JSON | The messages: `[{"role": "user" or "assistant", "content": "..."}]` |

The system prompt is not saved in the chat. It is added each time the model is called,
so a changed prompt applies to old chats too.

## API

| Method | Path | Does |
| --- | --- | --- |
| GET | `/api/providers` | The providers set up in `.env`, with their default models. |
| GET | `/api/sessions` | The chats, most recently used first. |
| POST | `/api/sessions` | Create a new chat. |
| GET | `/api/sessions/{id}` | One chat with its messages. |
| POST | `/api/sessions/{id}/messages` | Send a message and save it with the reply. |

The body for a message is `{"message": "...", "provider": "Gemini", "model": "..."}`.
`provider` and `model` are optional; without them, `DEFAULT_PROVIDER` and its first
model answer. The response is `{"reply": "..."}`.

Example:

```bash
curl -X POST http://127.0.0.1:8100/api/sessions/<id>/messages \
  -H "Content-Type: application/json" \
  -d '{"message": "Tell me a joke", "provider": "Ollama", "model": "llama3.2:latest"}'
```

## Project layout

```
crema_chat.py              FastAPI app: API under /api, Gradio page at /chat, theme
backend/config.py          Settings from .env
backend/prompts.py         The assistant's personality (system prompt)
backend/database.py        MySQL connection, the chat_sessions table, database setup
backend/chat_store.py      Create, list, open and save chat sessions
backend/providers.py       The LLM providers from .env, their clients and model lists
backend/llm.py             Calls the selected model and streams the reply
backend/api.py             REST API routes
frontend/crema_chat.py     The Gradio chat page and its styles
frontend/model_picker.py   The Provider and Model dropdowns
```

## Troubleshooting

| Problem | Cause and fix |
| --- | --- |
| The page does not load. | The code has an error. Look at the uvicorn terminal for a traceback, fix the file, and save. |
| "Cannot reach Ollama" | Ollama is not running. Start it, or check `OLLAMA_BASE_URL`. |
| "… does not know this model" | The model name is wrong, or the model is not downloaded (`ollama pull <model>`). |
| A provider is missing from the list | Its API key is not in `.env`, or the server was not restarted after the change. |
| Warning: theme created for another Gradio version | The skymist theme was made for an older Gradio. It works, but some styles can differ. |

## Limits

- There is no login yet, so all chats belong to `guest`. With Gradio login
  (`auth=` in `gr.mount_gradio_app`), the page uses the logged-in user name. The REST
  API still uses `guest`.
- Keep the server on `127.0.0.1`. Anyone who can reach it can read the chats.
- The app connects to MySQL as `root` by default. A separate MySQL user with access to
  the `crema_chat` database only is safer.
