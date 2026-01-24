import streamlit as st
import os
import json
from dotenv import load_dotenv
from datetime import datetime
import textwrap

# Import local modules
from src.database import (
    init_db, save_meeting, get_open_actions, mark_action_completed, mark_action_open,
    delete_action, get_meetings_this_week, get_total_open_items_count,
    update_action_item, get_all_projects, get_actions_paginated, get_meetings_paginated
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

# --- Styles Injection ---
def inject_custom_css():
    # Modern Minimalist CSS leveraging Streamlit's variables
    # We use var(--secondary-background-color) for cards which adapts to light/dark automatically.
    css = """
    <style>
    /* Global Clean Font */
    .stApp {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
    }

    /* Remove excessive top padding */
    .stMainBlockContainer {
        padding-top: 2rem !important;
        padding-bottom: 2rem !important;
    }

    /* Modern Card Style for Containers */
    /* Targeting border=True containers specifically */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: var(--secondary-background-color);
        border: 1px solid rgba(128, 128, 128, 0.1);
        border-radius: 16px;
        padding: 20px;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }

    div[data-testid="stVerticalBlockBorderWrapper"]:hover {
        box-shadow: 0 6px 16px rgba(0, 0, 0, 0.08);
        border-color: var(--primary-color);
    }

    /* Metric Cards styling */
    div[data-testid="stMetric"] {
        background-color: var(--secondary-background-color);
        border-radius: 12px;
        padding: 15px;
        border: 1px solid rgba(128, 128, 128, 0.1);
        text-align: center;
    }

    /* Expander styling */
    div[data-testid="stExpander"] {
        border-radius: 12px;
        border: 1px solid rgba(128, 128, 128, 0.2);
        background-color: transparent;
    }

    /* Button refinement */
    button[kind="secondary"] {
        border-radius: 10px;
        border: 1px solid rgba(128, 128, 128, 0.2);
    }
    button[kind="primary"] {
        border-radius: 10px;
    }

    /* Input field polish */
    .stTextInput input, .stSelectbox div[data-baseweb="select"] {
        border-radius: 10px;
    }
    </style>
    """
    st.markdown(textwrap.dedent(css), unsafe_allow_html=True)

inject_custom_css()

# --- Page 1: Action Center ---
if page == "Action Center":
    st.title("Action Center 🚀")

    # Metrics
    # Wrap metrics in columns to let CSS style them
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Total Open Items", get_total_open_items_count())
    with col2:
        st.metric("Meetings This Week", get_meetings_this_week())

    st.divider()

    # Filtering & Search
    st.subheader("Filter Actions")
    f_col1, f_col2, f_col3, f_col4 = st.columns(4)
    with f_col1:
        f_status = st.selectbox("Status", ["Open", "Completed", "All"], index=0)
    with f_col2:
        all_projects = get_all_projects()
        f_project = st.selectbox("Project", ["All"] + all_projects)
    with f_col3:
        f_assignee = st.text_input("Assignee (Exact Name)")
    with f_col4:
        f_search = st.text_input("Search Tasks/Tags")

    filters = {}
    if f_project != "All":
        filters['project'] = f_project
    if f_assignee:
        filters['assignee'] = f_assignee

    # Pagination
    if 'ac_page' not in st.session_state:
        st.session_state.ac_page = 0

    limit = 10
    offset = st.session_state.ac_page * limit

    result = get_actions_paginated(limit=limit, offset=offset, search_query=f_search, filters=filters, status_filter=f_status)
    actions = result['actions']
    total_count = result['total_count']

    # Pagination Controls
    p_col1, p_col2, p_col3 = st.columns([1, 2, 1])
    with p_col1:
        if st.session_state.ac_page > 0:
            if st.button("Previous"):
                st.session_state.ac_page -= 1
                st.rerun()
    with p_col2:
        st.caption(f"Showing {offset+1}-{min(offset+limit, total_count)} of {total_count}")
    with p_col3:
        if offset + limit < total_count:
            if st.button("Next"):
                st.session_state.ac_page += 1
                st.rerun()

    st.markdown("<br>", unsafe_allow_html=True) # Spacer

    if not actions:
        st.info("No action items match your filters.")
    else:
        for action in actions:
            with st.container(border=True):
                # Layout: Checkbox | Task Info | Due Date | Actions
                c1, c2, c3, c4 = st.columns([0.5, 4, 1.5, 2])

                with c1:
                    # Vertical alignment hack using padding if needed, but native is usually fine
                    is_checked = action['status'] == 'Completed'
                    new_checked = st.checkbox("", value=is_checked, key=f"check_{action['id']}")
                    if new_checked != is_checked:
                        if new_checked:
                            mark_action_completed(action['id'])
                            st.toast(f"Task {action['id']} Completed!")
                        else:
                            mark_action_open(action['id'])
                            st.toast(f"Task {action['id']} Re-opened!")
                        st.rerun()

                with c2:
                    task_style = "text-decoration: line-through; opacity: 0.6;" if is_checked else "font-weight: 500;"
                    st.markdown(f"<span style='{task_style}'>{action['task_desc']}</span>", unsafe_allow_html=True)

                    # Badges
                    tags = []
                    try:
                        tags = json.loads(action['tags']) if action['tags'] else []
                    except:
                        pass

                    badges_html = ""
                    if action['project']:
                        badges_html += f"<span style='background-color:rgba(128,128,128,0.2); padding:2px 8px; border-radius:10px; font-size:0.8em; margin-right:5px;'>📁 {action['project']}</span>"
                    if action['assignee'] and action['assignee'] != 'Unassigned':
                        badges_html += f"<span style='background-color:rgba(128,128,128,0.2); padding:2px 8px; border-radius:10px; font-size:0.8em; margin-right:5px;'>👤 {action['assignee']}</span>"
                    for tag in tags:
                        badges_html += f"<span style='background-color:rgba(128,128,128,0.2); padding:2px 8px; border-radius:10px; font-size:0.8em; margin-right:5px;'>🏷️ {tag}</span>"

                    st.markdown(badges_html, unsafe_allow_html=True)

                with c3:
                    if action['due_date']:
                        st.caption(f"📅 {action['due_date']}")
                    else:
                        st.caption("")

                with c4:
                    col_edit, col_del = st.columns([1, 1])
                    with col_edit:
                        with st.popover("✏️ Edit"):
                            new_proj = st.text_input("Project", value=action['project'], key=f"proj_{action['id']}")
                            new_assignee = st.text_input("Assignee", value=action['assignee'], key=f"asn_{action['id']}")

                            current_tags_str = ""
                            try:
                                t_l = json.loads(action['tags'])
                                if t_l: current_tags_str = ", ".join(t_l)
                            except:
                                current_tags_str = str(action['tags'])

                            new_tags = st.text_input("Tags (comma sep)", value=current_tags_str, key=f"tag_{action['id']}")

                            if st.button("Save", key=f"save_{action['id']}"):
                                t_list = [t.strip() for t in new_tags.split(",") if t.strip()]
                                update_action_item(action['id'], {
                                    'project': new_proj,
                                    'assignee': new_assignee,
                                    'tags': json.dumps(t_list)
                                })
                                st.rerun()
                    with col_del:
                        if st.button("🗑️", key=f"del_{action['id']}", help="Delete Task"):
                            delete_action(action['id'])
                            st.rerun()

    # Generator
    st.divider()
    st.subheader("Agenda Generator")
    if st.button("Generate Next Agenda"):
        all_open = get_open_actions()
        if not all_open:
            st.warning("No open items to generate an agenda from.")
        else:
            with st.spinner("Drafting agenda..."):
                agenda_text = generate_agenda(all_open, get_llm_config())
                st.text_area("Email Draft", value=agenda_text, height=300)

# --- Page 2: Project Hub ---
elif page == "Project Hub":
    st.title("Project Hub 📂")

    all_projects = get_all_projects()
    if not all_projects:
        st.info("No projects found.")
    else:
        selected_project = st.selectbox("Select Project", all_projects)

        if selected_project:
            st.subheader(f"History: {selected_project}")

            if 'ph_page' not in st.session_state:
                st.session_state.ph_page = 0

            limit = 5
            offset = st.session_state.ph_page * limit

            m_result = get_meetings_paginated(limit=limit, offset=offset, project_filter=selected_project)
            meetings = m_result['meetings']
            total_count = m_result['total_count']

            if not meetings:
                st.info("No meetings recorded for this project yet.")
            else:
                for meeting in meetings:
                    with st.container(border=True):
                        st.markdown(f"**{meeting['date']} - {meeting['title']}**")
                        with st.expander("Summary", expanded=True):
                            st.markdown(meeting['summary_md'])
                        if st.button("View Transcript", key=f"trans_{meeting['id']}"):
                            st.text_area("Transcript", meeting['raw_transcript'], height=200)

                # Controls
                ph_c1, ph_c2, ph_c3 = st.columns([1, 2, 1])
                with ph_c1:
                    if st.session_state.ph_page > 0:
                        if st.button("Previous"):
                            st.session_state.ph_page -= 1
                            st.rerun()
                with ph_c2:
                    st.caption(f"Showing {offset+1}-{min(offset+limit, total_count)} of {total_count}")
                with ph_c3:
                    if offset + limit < total_count:
                        if st.button("Next"):
                            st.session_state.ph_page += 1
                            st.rerun()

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
        st.session_state.selected_transcript = None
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
                with st.container(border=True):
                    st.markdown(f"**{email_data['date']}** - {email_data['subject']}")
                    st.caption(email_data['transcript'][:150] + "...")
                    if st.button("Process", key=f"select_{i}"):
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
                         json_content = json.loads(content)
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

            with st.expander("Debug: Raw Result"):
                st.json(res)

            with st.container(border=True):
                col_meta1, col_meta2 = st.columns(2)
                with col_meta1:
                    new_title = st.text_input("Meeting Title", value=res.get("meeting_title", transcript_data['title']))
                with col_meta2:
                    project_suggestion = "General"
                    new_actions = res.get("new_actions", [])
                    if new_actions and 'project' in new_actions[0]:
                        project_suggestion = new_actions[0]['project']
                    meeting_project = st.text_input("Project Scope", value=project_suggestion)

                st.markdown("### Summary")
                summary_content = st.text_area("Summary Markdown", value=res.get("summary_markdown", ""), height=200)
                res["summary_markdown"] = summary_content

            st.markdown("### New Action Items")

            if "actions_editor" not in st.session_state:
                st.session_state.actions_editor = res.get("new_actions", [])
            else:
                pass

            new_actions = res.get("new_actions", [])

            if st.button("Add Action Item"):
                new_actions.append({
                    "task": "New Task",
                    "owner": "Owner",
                    "assignee": "Unassigned",
                    "project": meeting_project,
                    "tags": [],
                    "due_date": ""
                })

            updated_actions = []
            if new_actions:
                for idx, action in enumerate(new_actions):
                    with st.container(border=True):
                        c1, c2, c3, c4 = st.columns([0.2, 3, 2, 2])
                        with c1:
                            st.write(f"#{idx+1}")
                        with c2:
                            t_desc = st.text_input("Task", value=action.get('task', ''), key=f"t_desc_{idx}")
                        with c3:
                            t_owner = st.text_input("Owner", value=action.get('owner', ''), key=f"t_own_{idx}")
                            t_assignee = st.text_input("Assignee", value=action.get('assignee', 'Unassigned'), key=f"t_asn_{idx}")
                        with c4:
                            t_project = st.text_input("Project", value=action.get('project', 'General'), key=f"t_prj_{idx}")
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

                res['new_actions'] = updated_actions

            st.markdown("### Resolved Action IDs")
            open_actions = get_open_actions()
            open_options = {a['id']: f"{a['id']}: {a['task_desc']}" for a in open_actions}

            current_resolved = res.get("resolved_action_ids", [])
            valid_resolved = [rid for rid in current_resolved if rid in open_options]

            selected_resolved = st.multiselect(
                "Select Resolved Actions",
                options=list(open_options.keys()),
                default=valid_resolved,
                format_func=lambda x: open_options[x]
            )
            res['resolved_action_ids'] = selected_resolved

            if st.button("Commit to DB", type="primary"):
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
                    if "actions_editor" in st.session_state:
                        del st.session_state.actions_editor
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
    if st.button("Save Settings", type="primary"):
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
