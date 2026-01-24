# NeuralSync 🧠

A local, privacy-focused Meeting Knowledge System.

## Features

- **Action Center**: Track open items, metrics, and generate email agendas.
- **Ingest & Process**: Fetch transcripts from Gmail (Zoom) or upload .vtt/.txt files.
- **AI Intelligence**: Uses Google Gemini 1.5 Pro to analyze transcripts, extract actions, and resolve completed tasks.
- **Local Database**: All data stored in `neural_sync.db` (SQLite).

## Setup Guide

### 1. Get the Keys
* **Gemini API:** Go to [Google AI Studio](https://aistudio.google.com/) -> "Get API Key".
* **Gmail App Password:** Go to Google Account -> Security -> 2-Step Verification -> App Passwords. Create one named "MeetingBot". (Do *not* use your real Gmail password).

### 2. Install & Run
1.  Navigate to the `neuralsync` folder.
2.  Create a `.env` file with your credentials:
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
- Open `http://localhost:8501`.
- Go to "Ingest & Process" to add meetings.
- Go to "Action Center" to manage tasks.
