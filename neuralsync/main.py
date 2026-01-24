import streamlit as st
import os
import json
from dotenv import load_dotenv
from datetime import datetime

# Import local modules
from src.database import (
    init_db, save_meeting, get_open_actions, mark_action_completed,
    get_meetings_this_week, get_total_open_items_count, get_all_actions,
    update_action_item, get_all_projects, get_meetings_by_project
)
from src.ai_engine import analyze_meeting, generate_agenda, fetch_available_models
from src.email_ingest import fetch_zoom_transcripts

# Load environment variables
load_dotenv()

# Page Config
st.set_page_config(page_title="NeuralSync", page_icon="🧠", layout="wide")

CONFIG_FILE = "user_config.json"

# Initialize DB
try:
    init_db()
except Exception as e:
    st.error(f"Database initialization failed: {e}")

# Sidebar
st.sidebar.title("NeuralSync 🧠")
page = st.sidebar.radio("Navigation", ["Action Center", "Project Hub", "Ingest & Process", "Settings"])

# --- AI Configuration Helper ---
def load_user_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_user_config(config):
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=4)

def initialize_session_state():
    config = load_user_config()

    if 'llm_provider' not in st.session_state:
        st.session_state.llm_provider = config.get('provider', 'google')
    if 'litellm_base_url' not in st.session_state:
        st.session_state.litellm_base_url = config.get('litellm_base_url', 'http://localhost:4000')
    if 'litellm_api_key' not in st.session_state:
        st.session_state.litellm_api_key = config.get('litellm_api_key', 'sk-1234')
    if 'litellm_model' not in st.session_state:
        st.session_state.litellm_model = config.get('litellm_model', 'gpt-3.5-turbo')
    if 'available_models' not in st.session_state:
        st.session_state.available_models = []

initialize_session_state()

def get_llm_config():
    config = {'provider': st.session_state.llm_provider}
    if st.session_state.llm_provider == 'litellm':
        config['base_url'] = st.session_state.litellm_base_url
        config['api_key'] = st.session_state.litellm_api_key
        config['model'] = st.session_state.litellm_model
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

    # Filtering
    st.subheader("Filter Actions")
    f_col1, f_col2, f_col3 = st.columns(3)
    with f_col1:
        f_status = st.selectbox("Status", ["Open", "Completed", "All"])
    with f_col2:
        # Fetch dynamic projects
        all_projects = get_all_projects()
        f_project = st.selectbox("Project", ["All"] + all_projects)
    with f_col3:
        # Simple assignee text filter for now (or could be selectbox if we query distinct)
        f_assignee = st.text_input("Assignee (Exact Name)")

    filters = {}
    if f_status != "All":
        filters['status'] = f_status
    if f_project != "All":
        filters['project'] = f_project
    if f_assignee:
        filters['assignee'] = f_assignee

    # The Tracker
    st.subheader("Task Tracker")
    actions = get_all_actions(filters)

    if not actions:
        st.info("No action items match your filters.")
    else:
        for action in actions:
            # Display logic
            # Use different columns for display
            c1, c2, c3, c4, c5 = st.columns([0.5, 4, 1.5, 1.5, 1.5])

            with c1:
                is_checked = action['status'] == 'Completed'
                if st.checkbox("", value=is_checked, key=f"check_{action['id']}"):
                    if not is_checked: # Only trigger if changing from Open to Completed
                        mark_action_completed(action['id'])
                        st.success("Completed!")
                        st.rerun()

            with c2:
                st.write(f"**{action['task_desc']}**")
                # Metadata line
                tags_display = ""
                try:
                    t_list = json.loads(action['tags']) if action['tags'] else []
                    if t_list: tags_display = f"🏷️ {', '.join(t_list)}"
                except:
                    tags_display = str(action['tags'])

                st.caption(f"📁 {action['project']} | 👤 {action['assignee']} | {tags_display}")

            with c3:
                st.caption(f"Due: {action['due_date']}")

            with c4:
                # Edit functionality via expander or popover
                with st.popover("Edit"):
                    new_proj = st.text_input("Project", value=action['project'], key=f"proj_{action['id']}")
                    new_assignee = st.text_input("Assignee", value=action['assignee'], key=f"asn_{action['id']}")
                    new_tags = st.text_input("Tags (comma sep)", value=",".join(json.loads(action['tags'])) if action['tags'] and '[' in action['tags'] else "", key=f"tag_{action['id']}")

                    if st.button("Save", key=f"save_{action['id']}"):
                        t_list = [t.strip() for t in new_tags.split(",") if t.strip()]
                        update_action_item(action['id'], {
                            'project': new_proj,
                            'assignee': new_assignee,
                            'tags': json.dumps(t_list)
                        })
                        st.rerun()

    # Generator
    st.divider()
    st.subheader("Agenda Generator")
    if st.button("Generate Next Agenda"):
        open_items = [a for a in actions if a['status'] != 'Completed']
        if not open_items:
            st.warning("No open items (in current filter) to generate an agenda from.")
        else:
            with st.spinner("Drafting agenda..."):
                agenda_text = generate_agenda(open_items, get_llm_config())
                st.text_area("Email Draft", value=agenda_text, height=300)

# --- Page 2: Project Hub ---
elif page == "Project Hub":
    st.title("Project Hub 📂")

    all_projects = get_all_projects()
    selected_project = st.selectbox("Select Project", all_projects)

    if selected_project:
        st.subheader(f"History: {selected_project}")

        meetings = get_meetings_by_project(selected_project)

        if not meetings:
            st.info("No meetings recorded for this project yet.")
        else:
            # Timeline view
            for meeting in meetings:
                with st.expander(f"{meeting['date']} - {meeting['title']}"):
                    st.markdown(meeting['summary_md'])
                    if st.button("View Full Transcript", key=f"trans_{meeting['id']}"):
                        st.text_area("Transcript", meeting['raw_transcript'], height=200)

# --- Page 3: Ingest & Process ---
elif page == "Ingest & Process":
    st.title("Ingest & Process 📥")

    # Help Guide
    with st.expander("❓ How to Connect Gmail for Zoom Transcripts"):
        st.markdown("""
        1. **Enable 2FA**: Go to your Google Account > Security > 2-Step Verification.
        2. **App Password**: At the bottom of 2-Step Verification, select 'App passwords'.
        3. **Create**: Name it 'NeuralSync' and copy the 16-character code.
        4. **Setup**: Add this code as `EMAIL_APP_PASSWORD` in your `.env` file along with your `EMAIL_USER`.
        5. **Zoom**: Ensure your Zoom cloud recordings send email notifications with "Audio Transcript" in the subject.
        """)

    # Session State Initialization
    if 'fetched_emails' not in st.session_state:
        st.session_state.fetched_emails = []
    if 'selected_transcript' not in st.session_state:
        st.session_state.selected_transcript = None # Will hold dict with text, date, title
    if 'analysis_result' not in st.session_state:
        st.session_state.analysis_result = None

    # Input Methods
    st.subheader("Source")
    tab1, tab2, tab3 = st.tabs(["Gmail (Zoom)", "Upload File", "Paste Notes"])

    with tab1:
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

        # Display Found Emails
        if st.session_state.fetched_emails:
            st.write("Select an Email:")
            for i, email_data in enumerate(st.session_state.fetched_emails):
                with st.expander(f"{email_data['date']} - {email_data['subject']}"):
                    st.text(email_data['transcript'][:500] + "...")
                    if st.button("Select", key=f"select_{i}"):
                        st.session_state.selected_transcript = {
                            "text": email_data['transcript'],
                            "date": email_data['date'],
                            "title": email_data['subject'],
                            "source_type": "email"
                        }
                        st.session_state.analysis_result = None
                        st.rerun()

    with tab2:
        uploaded_file = st.file_uploader("Upload .vtt, .txt, or .json", type=['vtt', 'txt', 'json'])
        if uploaded_file is not None:
            if st.button("Use Uploaded File"):
                 content = uploaded_file.getvalue().decode("utf-8", errors="ignore")
                 # Check if JSON
                 if uploaded_file.name.endswith('.json'):
                     try:
                         # Try to parse if it's structured, else just treat as text
                         json_content = json.loads(content)
                         # If it's a simple list or dict, dump it back to string for analysis
                         content = json.dumps(json_content, indent=2)
                     except:
                         pass

                 st.session_state.selected_transcript = {
                     "text": content,
                     "date": datetime.now().isoformat(),
                     "title": uploaded_file.name,
                     "source_type": "upload"
                 }
                 st.session_state.analysis_result = None
                 st.rerun()

    with tab3:
        notes_text = st.text_area("Paste notes or todo list here", height=200)
        notes_title = st.text_input("Title for these notes", "My Todo List")
        if st.button("Process Notes"):
            if notes_text:
                st.session_state.selected_transcript = {
                    "text": notes_text,
                    "date": datetime.now().isoformat(),
                    "title": notes_title,
                    "source_type": "paste"
                }
                st.session_state.analysis_result = None
                st.rerun()

    st.divider()

    # The Review Loop
    if st.session_state.selected_transcript:
        st.subheader("Review & Process")

        transcript_data = st.session_state.selected_transcript

        st.info(f"Selected: {transcript_data['title']} ({transcript_data['date']})")

        with st.expander("View Content", expanded=False):
            st.text(transcript_data['text'])

        if st.button("Run AI Analysis"):
            with st.spinner("Analyzing..."):
                open_actions = get_open_actions() # Context for AI
                result = analyze_meeting(transcript_data['text'], open_actions, get_llm_config())
                st.session_state.analysis_result = result

        if st.session_state.analysis_result:
            st.subheader("AI Analysis Result")
            res = st.session_state.analysis_result

            col_meta1, col_meta2 = st.columns(2)
            with col_meta1:
                new_title = st.text_input("Meeting Title", value=res.get("meeting_title", transcript_data['title']))
            with col_meta2:
                # Default Project for the meeting
                project_suggestion = "General"
                # Try to infer from first action item if available
                new_actions = res.get("new_actions", [])
                if new_actions and 'project' in new_actions[0]:
                    project_suggestion = new_actions[0]['project']

                meeting_project = st.text_input("Project Scope", value=project_suggestion)

            st.markdown("### Summary")
            st.markdown(res.get("summary_markdown", ""))

            st.markdown("### New Action Items")

            # Interactive Editor for Action Items
            if new_actions:
                updated_actions = []
                for idx, action in enumerate(new_actions):
                    with st.container(border=True):
                        c1, c2, c3 = st.columns([3, 2, 2])
                        with c1:
                            t_desc = st.text_input(f"Task #{idx+1}", value=action.get('task'), key=f"t_desc_{idx}")
                        with c2:
                            t_owner = st.text_input("Owner", value=action.get('owner'), key=f"t_own_{idx}")
                            t_assignee = st.text_input("Assignee", value=action.get('assignee', 'Unassigned'), key=f"t_asn_{idx}")
                        with c3:
                            t_project = st.text_input("Project", value=action.get('project', 'General'), key=f"t_prj_{idx}")
                            # Tags as comma sep string
                            curr_tags = action.get('tags', [])
                            if isinstance(curr_tags, list): curr_tags = ", ".join(curr_tags)
                            t_tags = st.text_input("Tags", value=curr_tags, key=f"t_tag_{idx}")

                        updated_actions.append({
                            "task": t_desc,
                            "owner": t_owner,
                            "assignee": t_assignee,
                            "project": t_project,
                            "tags": [t.strip() for t in t_tags.split(",") if t.strip()],
                            "due_date": action.get('due_date')
                        })

                # Replace the result's actions with updated ones for saving
                res['new_actions'] = updated_actions

            st.markdown("### Resolved Action IDs")
            st.write(res.get("resolved_action_ids", []))

            if st.button("Commit to DB"):
                try:
                    save_meeting(
                        date=transcript_data.get("date"),
                        title=new_title,
                        summary_md=res.get("summary_markdown", ""),
                        raw_transcript=transcript_data['text'],
                        new_actions=res['new_actions'],
                        resolved_ids=res.get("resolved_action_ids", []),
                        project=meeting_project
                    )
                    st.success("Meeting saved and actions updated successfully!")
                    st.session_state.selected_transcript = None
                    st.session_state.analysis_result = None
                    st.rerun()
                except Exception as e:
                    st.error(f"Error saving to DB: {e}")

# --- Page 4: Settings ---
elif page == "Settings":
    st.title("Settings ⚙️")

    st.subheader("AI Provider")

    # Provider Selection
    provider = st.radio(
        "Select Provider",
        options=['google', 'litellm'],
        index=0 if st.session_state.llm_provider == 'google' else 1,
        format_func=lambda x: "Google Gemini (Native)" if x == 'google' else "LiteLLM (Generic/Proxy)",
        key="provider_radio"
    )
    st.session_state.llm_provider = provider

    st.divider()

    if provider == 'google':
        st.info("Using Google Gemini via `google-generativeai` SDK. Ensure `GOOGLE_API_KEY` is in `.env`.")

    elif provider == 'litellm':
        st.warning("Using LiteLLM. Ensure the backend supports JSON Output if possible.")

        # Inputs
        col_base, col_key = st.columns(2)
        with col_base:
            new_base_url = st.text_input("Base URL", value=st.session_state.litellm_base_url, key='input_base_url')
        with col_key:
            new_api_key = st.text_input("API Key", value=st.session_state.litellm_api_key, type="password", key='input_api_key')

        st.session_state.litellm_base_url = new_base_url
        st.session_state.litellm_api_key = new_api_key

        # Fetch Models Button
        if st.button("Fetch Available Models"):
            with st.spinner("Fetching models from base URL..."):
                models = fetch_available_models(st.session_state.litellm_base_url, st.session_state.litellm_api_key)
                if models:
                    st.session_state.available_models = models
                    st.success(f"Fetched {len(models)} models.")
                else:
                    st.error("Could not fetch models. Check URL/Key or ensure endpoint supports `/models`.")

        # Model Selection
        if st.session_state.available_models:
            index = 0
            if st.session_state.litellm_model in st.session_state.available_models:
                index = st.session_state.available_models.index(st.session_state.litellm_model)

            selected_model = st.selectbox(
                "Select Model",
                options=st.session_state.available_models,
                index=index
            )
            st.session_state.litellm_model = selected_model
        else:
            new_model = st.text_input(
                "Model Name",
                value=st.session_state.litellm_model,
                help="e.g. gpt-4, claude-3, or custom model name"
            )
            st.session_state.litellm_model = new_model

    st.divider()

    # Save Button
    if st.button("Save Settings"):
        config_to_save = {
            "provider": st.session_state.llm_provider,
            "litellm_base_url": st.session_state.get('litellm_base_url', ''),
            "litellm_api_key": st.session_state.get('litellm_api_key', ''),
            "litellm_model": st.session_state.get('litellm_model', '')
        }
        try:
            save_user_config(config_to_save)
            st.success("Settings saved successfully! Configuration will persist on restart.")
        except Exception as e:
            st.error(f"Failed to save settings: {e}")
