# NeuralSync - Agent & Developer Guide

## Core Architecture

NeuralSync is a **local-first**, privacy-focused application built on the **Streamlit** framework. It leverages **SQLite** for persistence and supports multiple AI backends (**Google Gemini** and **LiteLLM**).

### Tech Stack

-   **Frontend/App Logic:** Streamlit (Python)
-   **Database:** SQLite (`neural_sync.db`)
-   **AI Providers:**
    -   `google-generativeai`: Native integration for Gemini 1.5 Pro.
    -   `litellm`: Proxy/Wrapper for generic OpenAI-compatible endpoints (LocalLLMs, vLLM, Ollama, etc.).
-   **Ingestion:**
    -   IMAP (`imaplib`) for Gmail/Zoom transcripts.
    -   Direct File Uploads (.vtt, .txt, .json).
    -   Direct Text Input.

### Directory Structure

```text
neuralsync/
├── main.py                # Application Entry Point & UI Logic
├── requirements.txt       # Python Dependencies
├── .env                   # Secrets (API Keys, App Passwords)
├── user_config.json       # Persisted User Settings (Provider, Theme, etc.)
├── db/
│   └── schema.sql         # Initial Schema & Migrations Reference
└── src/
    ├── database.py        # SQLite Context Manager, CRUD, Migrations
    ├── ai_engine.py       # AI Logic, Prompt Engineering, JSON Cleaning
    └── email_ingest.py    # IMAP Logic
```

## Prompt Engineering

The core AI logic resides in `src/ai_engine.py`.

### System Prompt
The system prompt establishes the persona of a "Technical Program Manager" and strictly enforces a JSON output schema.

**Key Constraints:**
-   **Contextual Awareness:** The AI receives `open_actions_context` to identify if previously open items are resolved in the current transcript.
-   **Metadata Extraction:** The AI is instructed to extract `tags` (list), `project` (string), and `assignee` (string).
-   **JSON Purity:** The output must be valid JSON. The codebase includes `clean_json_response` to strip Markdown fences (e.g., ` ```json ... ``` `) which LLMs frequently add.

### Handling LLM Quirks
-   **LiteLLM Provider:** When using a custom `base_url`, the app forces `custom_llm_provider="openai"` to ensure LiteLLM treats the endpoint correctly.
-   **Key Normalization:** `normalize_keys` recursively lowercases JSON keys to handle variations (e.g., "Meeting Title" vs "meeting_title").

## Database Schema

The SQLite database (`neural_sync.db`) contains three main tables:

1.  **meetings**:
    -   `id`, `date`, `title`, `summary_md`, `raw_transcript`, `project`
2.  **action_items**:
    -   `id`, `meeting_id`, `task_desc`, `owner`, `assignee`, `due_date`, `status` ('New'/'Completed'), `tags` (JSON string), `project`
3.  **people** (Placeholder for future expansion):
    -   `id`, `display_name`, `email`

**Migrations:**
The `init_db()` function in `src/database.py` checks for the existence of columns (`tags`, `project`, `assignee`) and runs `ALTER TABLE` statements if they are missing. This ensures backward compatibility.

## Developer Workflows

### Running Locally
```bash
pip install -r requirements.txt
streamlit run main.py
```

### Adding a New Feature
1.  **Database:** If new data is needed, update `schema.sql` (for reference) and add migration logic in `src/database.py`'s `init_db`.
2.  **Logic:** Implement helper functions in `src/`.
3.  **UI:** Update `main.py`. Use `st.session_state` to manage interactivity (e.g., editing forms before saving).

### Theme Customization
Themes are handled via CSS injection in `main.py`. We override CSS variables for `:root` based on the user's selection stored in `user_config.json`.
