import os
import json
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

# Configure the API key
api_key = os.environ.get("GOOGLE_API_KEY")
if api_key:
    genai.configure(api_key=api_key)

def analyze_meeting(transcript, open_actions_context):
    """
    Analyzes a meeting transcript to extract information and check status of open actions.

    Args:
        transcript (str): The raw meeting transcript.
        open_actions_context (list): List of dicts representing open action items.

    Returns:
        dict: JSON response from the model containing meeting summary, new actions, and resolved IDs.
    """

    model = genai.GenerativeModel(
        model_name="gemini-1.5-pro-latest",
        generation_config={
            "response_mime_type": "application/json"
        }
    )

    system_prompt = """You are a Technical Program Manager. You are processing a meeting transcript.

INPUTS:
    Current Transcript.
    open_actions_context: A list of incomplete tasks from previous meetings.

LOGIC:
    Context Check: If an item in open_actions_context is discussed and finished, add it to resolved_ids list.
    Extraction: Extract NEW action items. Map 'Owner' to the person's first name.

OUTPUT JSON SCHEMA:
{
    "meeting_title": "String",
    "summary_markdown": "String (Bullet points)",
    "new_actions": [
        {"task": "String", "owner": "String", "due_date": "YYYY-MM-DD"}
    ],
    "resolved_action_ids": [Integer]
}
"""

    user_message = f"""
    TRANSCRIPT:
    {transcript}

    OPEN ACTIONS CONTEXT:
    {json.dumps(open_actions_context, default=str)}
    """

    # We can combine system prompt and user message or use system_instruction if supported,
    # but prepending system prompt to user message is a common pattern if system_instruction isn't strictly enforced by the library version.
    # gemini-1.5-pro supports system_instruction.

    model = genai.GenerativeModel(
        model_name="gemini-1.5-pro-latest",
        system_instruction=system_prompt,
        generation_config={
            "response_mime_type": "application/json"
        }
    )

    try:
        response = model.generate_content(user_message)
        return json.loads(response.text)
    except Exception as e:
        # Fallback or error handling
        print(f"Error in AI processing: {e}")
        # Return a safe empty structure or re-raise
        return {
            "meeting_title": "Error Processing Meeting",
            "summary_markdown": f"An error occurred: {e}",
            "new_actions": [],
            "resolved_action_ids": []
        }

def generate_agenda(open_items):
    """
    Generates an email-ready agenda summarizing open items.
    """
    model = genai.GenerativeModel(model_name="gemini-1.5-pro-latest")

    prompt = f"""
    You are an efficient assistant.
    Summarize the following open action items into a professional, email-ready meeting agenda for the next meeting.
    Group them logically if possible.

    OPEN ITEMS:
    {json.dumps(open_items, default=str)}

    Output only the email body text.
    """

    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return f"Error generating agenda: {e}"
