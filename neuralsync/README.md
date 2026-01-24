# NeuralSync 🧠

A local, privacy-focused Meeting Knowledge System.

## Features

- **Action Center**:
  - Track open items with filters (Status, Project, Assignee).
  - Search tasks and tags.
  - Interactive status toggles (Complete/Re-open).
  - Delete unwanted tasks.
  - Generate email-ready agendas.
- **Project Hub**:
  - View meeting history timeline grouped by project.
- **Ingest & Process**:
  - Fetch transcripts from Gmail (Zoom).
  - Upload .vtt, .txt, or .json files.
  - Paste notes directly.
  - **Human-in-the-Loop Review**: Edit summaries, actions, tags, and projects before saving.
- **AI Intelligence**:
  - Uses Google Gemini 1.5 Pro or LiteLLM (Local LLMs, OpenAI, etc.).
  - Extracts actions, owners, assignees, tags, and projects.
- **Customizable UI**:
  - Theme Switcher (System / Light / Dark).
  - Material-inspired minimalist design.
- **Local Persistence**:
  - All data stored in `neural_sync.db` (SQLite).
  - Settings persisted in `user_config.json`.

## Setup Guide

### 1. Get the Keys
* **Gemini API:** [Google AI Studio](https://aistudio.google.com/) -> "Get API Key".
* **Gmail App Password:** Google Account -> Security -> 2-Step Verification -> App Passwords. Name it "NeuralSync".

### 2. Install & Run
1.  Navigate to the `neuralsync` folder.
2.  Create a `.env` file:
    ```env
    GOOGLE_API_KEY=your_key_here
    EMAIL_USER=your_email@gmail.com
    EMAIL_APP_PASSWORD=your_app_password
    ```
3.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
4.  Run the application:
    ```bash
    streamlit run main.py
    ```

### 3. Usage
- **Settings**: Configure your AI provider (Google or LiteLLM) and Theme.
- **Ingest**: Choose "Gmail", "Upload", or "Paste". Review the AI analysis, edit if needed, and commit.
- **Action Center**: Manage your tasks. Use checkboxes to complete items.

## Architecture
See [ARCHITECTURE.md](ARCHITECTURE.md) for a system diagram.
See [AGENTS.md](AGENTS.md) for developer details.
