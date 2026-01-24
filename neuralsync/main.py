import streamlit as st
import os
import json
from dotenv import load_dotenv
import pandas as pd
from datetime import datetime

# Import local modules
from src.database import (
    init_db, save_meeting, get_open_actions, mark_action_completed,
    get_meetings_this_week, get_total_open_items_count
)
from src.ai_engine import analyze_meeting, generate_agenda
from src.email_ingest import fetch_zoom_transcripts

# Load environment variables
load_dotenv()

# Page Config
st.set_page_config(page_title="NeuralSync", page_icon="🧠", layout="wide")

# Initialize DB
try:
    init_db()
except Exception as e:
    st.error(f"Database initialization failed: {e}")

# Sidebar
st.sidebar.title("NeuralSync 🧠")
page = st.sidebar.radio("Navigation", ["Action Center", "Ingest & Process", "Settings"])

# --- AI Configuration Helper ---
def get_llm_config():
    if 'llm_provider' not in st.session_state:
        st.session_state.llm_provider = 'google'

    config = {'provider': st.session_state.llm_provider}
    if st.session_state.llm_provider == 'litellm':
        config['base_url'] = st.session_state.get('litellm_base_url', '')
        config['api_key'] = st.session_state.get('litellm_api_key', '')
        config['model'] = st.session_state.get('litellm_model', 'gpt-3.5-turbo')
    return config

# --- Page 1: Action Center ---
if page == "Action Center":
    st.title("Action Center 🚀")

    # Metrics
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Total Open Items", get_total_open_items_count())
    with col2:
        st.metric("Meetings This Week", get_meetings_this_week())

    st.divider()

    # The Tracker
    st.subheader("Task Tracker")
    open_actions = get_open_actions()

    if not open_actions:
        st.info("No open action items. You're all caught up!")
    else:
        for action in open_actions:
            col_check, col_task, col_owner, col_due = st.columns([1, 6, 2, 2])
            with col_check:
                if st.checkbox("", key=f"check_{action['id']}"):
                    mark_action_completed(action['id'])
                    st.success("Completed!")
                    st.rerun()
            with col_task:
                st.write(f"**{action['task_desc']}**")
                if action['original_context']:
                    with st.expander("Context"):
                        st.write(action['original_context'])
            with col_owner:
                st.caption(f"Owner: {action['owner']}")
            with col_due:
                st.caption(f"Due: {action['due_date']}")
            st.markdown("---")

    # Generator
    st.divider()
    st.subheader("Agenda Generator")
    if st.button("Generate Next Agenda"):
        if not open_actions:
            st.warning("No open items to generate an agenda from.")
        else:
            with st.spinner("Drafting agenda..."):
                agenda_text = generate_agenda(open_actions, get_llm_config())
                st.text_area("Email Draft", value=agenda_text, height=300)

# --- Page 2: Ingest & Process ---
elif page == "Ingest & Process":
    st.title("Ingest & Process 📥")

    # Session State Initialization
    if 'fetched_emails' not in st.session_state:
        st.session_state.fetched_emails = []
    if 'selected_transcript' not in st.session_state:
        st.session_state.selected_transcript = None # Will hold dict with text, date, title
    if 'analysis_result' not in st.session_state:
        st.session_state.analysis_result = None

    # Two Input Methods
    col_gmail, col_upload = st.columns(2)

    with col_gmail:
        st.subheader("Fetch from Gmail")
        if st.button("Search Zoom Transcripts"):
            try:
                with st.spinner("Searching Gmail..."):
                    emails = fetch_zoom_transcripts()
                    st.session_state.fetched_emails = emails
                    if not emails:
                        st.warning("No emails found with subject 'Audio Transcript' from Zoom.")
                    else:
                        st.success(f"Found {len(emails)} emails.")
            except Exception as e:
                st.error(f"Error fetching emails: {e}")

    with col_upload:
        st.subheader("Upload File")
        uploaded_file = st.file_uploader("Upload .vtt or .txt", type=['vtt', 'txt'])

    st.divider()

    # Display Found Emails
    if st.session_state.fetched_emails:
        st.subheader("Select an Email")
        for i, email_data in enumerate(st.session_state.fetched_emails):
            with st.expander(f"{email_data['date']} - {email_data['subject']}"):
                st.text(email_data['transcript'][:500] + "...")
                if st.button("Select for Processing", key=f"select_{i}"):
                    st.session_state.selected_transcript = {
                        "text": email_data['transcript'],
                        "date": email_data['date'],
                        "title": email_data['subject']
                    }
                    st.session_state.analysis_result = None # Reset analysis
                    st.rerun()

    # Handle Uploaded File Selection
    if uploaded_file is not None:
        if st.button("Use Uploaded File"):
             st.session_state.selected_transcript = {
                 "text": uploaded_file.getvalue().decode("utf-8", errors="ignore"),
                 "date": datetime.now().isoformat(),
                 "title": uploaded_file.name
             }
             st.session_state.analysis_result = None
             st.rerun()

    # The Review Loop
    if st.session_state.selected_transcript:
        st.subheader("Review & Process")

        transcript_data = st.session_state.selected_transcript

        st.info(f"Selected: {transcript_data['title']} ({transcript_data['date']})")

        with st.expander("View Transcript", expanded=False):
            st.text(transcript_data['text'])

        if st.button("Run AI Analysis"):
            with st.spinner("Analyzing meeting context and actions..."):
                open_actions = get_open_actions()
                result = analyze_meeting(transcript_data['text'], open_actions, get_llm_config())
                st.session_state.analysis_result = result

        if st.session_state.analysis_result:
            st.subheader("AI Analysis Result")

            res = st.session_state.analysis_result

            new_title = st.text_input("Meeting Title", value=res.get("meeting_title", transcript_data['title']))

            st.markdown("### Summary")
            st.markdown(res.get("summary_markdown", ""))

            st.markdown("### New Action Items")
            new_actions = res.get("new_actions", [])
            if new_actions:
                st.table(pd.DataFrame(new_actions))
            else:
                st.info("No new actions detected.")

            st.markdown("### Resolved Action IDs")
            st.write(res.get("resolved_action_ids", []))

            if st.button("Commit to DB"):
                try:
                    save_meeting(
                        date=transcript_data.get("date"),
                        title=new_title,
                        summary_md=res.get("summary_markdown", ""),
                        raw_transcript=transcript_data['text'],
                        new_actions=new_actions,
                        resolved_ids=res.get("resolved_action_ids", [])
                    )
                    st.success("Meeting saved and actions updated successfully!")
                    st.session_state.selected_transcript = None
                    st.session_state.analysis_result = None
                    st.rerun()
                except Exception as e:
                    st.error(f"Error saving to DB: {e}")

# --- Page 3: Settings ---
elif page == "Settings":
    st.title("Settings ⚙️")

    st.subheader("AI Provider")

    # Provider Selection
    if 'llm_provider' not in st.session_state:
        st.session_state.llm_provider = 'google'

    provider = st.radio(
        "Select Provider",
        options=['google', 'litellm'],
        index=0 if st.session_state.llm_provider == 'google' else 1,
        format_func=lambda x: "Google Gemini (Native)" if x == 'google' else "LiteLLM (Generic/Proxy)"
    )
    st.session_state.llm_provider = provider

    st.divider()

    if provider == 'google':
        st.info("Using Google Gemini via `google-generativeai` SDK. Ensure `GOOGLE_API_KEY` is in `.env`.")

    elif provider == 'litellm':
        st.warning("Using LiteLLM. Ensure the backend supports JSON Output if possible.")

        # Initialize session state for litellm settings if not present
        if 'litellm_base_url' not in st.session_state:
            st.session_state.litellm_base_url = "http://localhost:4000"
        if 'litellm_api_key' not in st.session_state:
            st.session_state.litellm_api_key = "sk-1234"
        if 'litellm_model' not in st.session_state:
            st.session_state.litellm_model = "gpt-3.5-turbo"

        st.text_input("Base URL", key='litellm_base_url')
        st.text_input("API Key", key='litellm_api_key', type="password")
        st.text_input("Model Name", key='litellm_model', help="e.g. gpt-4, claude-3, or custom model name")
