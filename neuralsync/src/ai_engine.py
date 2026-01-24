import os
import json
import requests
import google.generativeai as genai
from dotenv import load_dotenv
from litellm import completion
import re

load_dotenv()

# Configure the API key for Google Native
api_key = os.environ.get("GOOGLE_API_KEY")
if api_key:
    genai.configure(api_key=api_key)

def fetch_available_models(base_url, api_key):
    """
    Fetches available models from an OpenAI-compatible endpoint.
    """
    if not base_url:
        return []

    # Ensure base_url doesn't end with slash
    base_url = base_url.rstrip('/')

    # Try generic OpenAI structure
    url = f"{base_url}/models"
    headers = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    try:
        response = requests.get(url, headers=headers, timeout=5)
        if response.status_code == 200:
            data = response.json()
            # Standard OpenAI response has 'data' list of objects with 'id'
            if 'data' in data:
                return [model['id'] for model in data['data']]
            return []
        else:
            print(f"Failed to fetch models: {response.status_code} - {response.text}")
            return []
    except Exception as e:
        print(f"Error fetching models: {e}")
        return []

def clean_json_response(content):
    """
    Cleans the raw response content to ensure it is valid JSON.
    Handles Markdown code blocks and whitespace.
    """
    content = content.strip()
    # Remove markdown code blocks if present
    if content.startswith("```json"):
        content = content[7:]
    elif content.startswith("```"):
        content = content[3:]

    if content.endswith("```"):
        content = content[:-3]

    content = content.strip()
    return content

def normalize_keys(data):
    """
    Recursively lowercases keys in a dictionary to handle LLM inconsistencies.
    Also maps specific variations to expected keys.
    """
    if isinstance(data, list):
        return [normalize_keys(item) for item in data]
    elif isinstance(data, dict):
        new_data = {}
        for k, v in data.items():
            new_key = k.lower().replace(" ", "_")
            # Map specific variations if needed
            if new_key == "summary":
                new_key = "summary_markdown"
            elif new_key == "title":
                new_key = "meeting_title"
            elif new_key == "actions":
                new_key = "new_actions"
            elif new_key == "resolved_ids":
                new_key = "resolved_action_ids"

            new_data[new_key] = normalize_keys(v)
        return new_data
    else:
        return data

def analyze_meeting(transcript, open_actions_context, llm_config=None):
    """
    Analyzes a meeting transcript to extract information and check status of open actions.

    Args:
        transcript (str): The raw meeting transcript.
        open_actions_context (list): List of dicts representing open action items.
        llm_config (dict, optional): Configuration for LLM.
                                     e.g. {'provider': 'litellm', 'model': '...', 'base_url': '...', 'api_key': '...'}
                                     Defaults to Google Native if None or provider is 'google'.

    Returns:
        dict: JSON response from the model containing meeting summary, new actions, and resolved IDs.
    """

    system_prompt = """You are a Technical Program Manager processing a meeting transcript.

INPUTS:
    1. Current Transcript.
    2. open_actions_context: A list of incomplete tasks from previous meetings.

LOGIC:
    - Context Check: If an item in open_actions_context is discussed and finished, add it to resolved_ids list.
    - Extraction: Extract NEW action items. Map 'Owner' to the person's first name.
    - Tags/Project: Identify relevant 'tags' (list of strings) and 'project' (string) for each action. If not clear, use 'General'.
    - Assignee: Identify 'assignee' (string). If not clear, use 'Unassigned'.

OUTPUT JSON SCHEMA:
{
    "meeting_title": "String",
    "summary_markdown": "String (Bullet points)",
    "new_actions": [
        {
            "task": "String",
            "owner": "String",
            "due_date": "YYYY-MM-DD",
            "tags": ["String"],
            "project": "String",
            "assignee": "String"
        }
    ],
    "resolved_action_ids": [Integer]
}

IMPORTANT: output ONLY valid JSON. Do not include any conversational text.
"""

    user_message = f"""
    TRANSCRIPT:
    {transcript}

    OPEN ACTIONS CONTEXT:
    {json.dumps(open_actions_context, default=str)}
    """

    provider = llm_config.get('provider', 'google') if llm_config else 'google'

    response_dict = {}

    if provider == 'google':
        model = genai.GenerativeModel(
            model_name="gemini-1.5-pro-latest",
            system_instruction=system_prompt,
            generation_config={
                "response_mime_type": "application/json"
            }
        )

        try:
            response = model.generate_content(user_message)
            response_dict = json.loads(response.text)
        except Exception as e:
            print(f"Error in Google AI processing: {e}")
            return _error_response(e)

    elif provider == 'litellm':
        try:
            model_name = llm_config.get('model', 'gpt-3.5-turbo')
            api_base = llm_config.get('base_url')
            api_key = llm_config.get('api_key')

            # Use extra arguments to help LiteLLM if base_url is provided
            extra_args = {}
            if api_base:
                extra_args["custom_llm_provider"] = "openai"

            # LiteLLM call
            print(f"DEBUG: Calling LiteLLM with model={model_name}, base={api_base}")
            response = completion(
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ],
                api_base=api_base,
                api_key=api_key,
                response_format={"type": "json_object"},
                **extra_args
            )

            content = response.choices[0].message.content
            print(f"DEBUG: Raw response content: {content}")

            cleaned_content = clean_json_response(content)
            response_dict = json.loads(cleaned_content)

        except Exception as e:
            print(f"Error in LiteLLM processing: {e}")
            # Try to return a partial success if possible, or just error
            return _error_response(e)
    else:
        return _error_response("Unknown provider")

    # Normalize keys before returning
    return normalize_keys(response_dict)

def generate_agenda(open_items, llm_config=None):
    """
    Generates an email-ready agenda summarizing open items.
    """
    prompt = f"""
    You are an efficient assistant.
    Summarize the following open action items into a professional, email-ready meeting agenda for the next meeting.
    Group them logically if possible.

    OPEN ITEMS:
    {json.dumps(open_items, default=str)}

    Output only the email body text.
    """

    provider = llm_config.get('provider', 'google') if llm_config else 'google'

    if provider == 'google':
        model = genai.GenerativeModel(model_name="gemini-1.5-pro-latest")
        try:
            response = model.generate_content(prompt)
            return response.text
        except Exception as e:
            return f"Error generating agenda: {e}"

    elif provider == 'litellm':
        try:
            model_name = llm_config.get('model', 'gpt-3.5-turbo')
            api_base = llm_config.get('base_url')
            api_key = llm_config.get('api_key')

            # Use extra arguments to help LiteLLM if base_url is provided
            extra_args = {}
            if api_base:
                extra_args["custom_llm_provider"] = "openai"

            response = completion(
                model=model_name,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant."},
                    {"role": "user", "content": prompt}
                ],
                api_base=api_base,
                api_key=api_key,
                **extra_args
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"Error generating agenda via LiteLLM: {e}"

def _error_response(error):
    return {
        "meeting_title": "Error Processing Meeting",
        "summary_markdown": f"An error occurred: {error}",
        "new_actions": [],
        "resolved_action_ids": []
    }
