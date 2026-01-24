import imaplib
import email
from email.header import decode_header
import os
from dotenv import load_dotenv

load_dotenv()

IMAP_SERVER = "imap.gmail.com"

def fetch_zoom_transcripts(limit=5):
    """
    Connects to Gmail and searches for Zoom Audio Transcripts.
    Returns a list of dictionaries with email details and transcript content.
    """
    email_user = os.environ.get("EMAIL_USER")
    email_pass = os.environ.get("EMAIL_APP_PASSWORD")

    if not email_user or not email_pass:
        raise ValueError("Email credentials not found in .env")

    try:
        # Connect to IMAP
        mail = imaplib.IMAP4_SSL(IMAP_SERVER)
        mail.login(email_user, email_pass)
        mail.select("inbox")

        # Search for Zoom transcripts
        # Adjust search criteria as needed.
        # The prompt specified: from:no-reply@zoom.us AND subject:"Audio Transcript"
        status, messages = mail.search(None, '(FROM "no-reply@zoom.us" SUBJECT "Audio Transcript")')

        if status != "OK" or not messages[0]:
            mail.logout()
            return []

        email_ids = messages[0].split()
        # Get latest first
        email_ids = email_ids[::-1][:limit]

        results = []

        for eid in email_ids:
            res, msg_data = mail.fetch(eid, "(RFC822)")
            for response in msg_data:
                if isinstance(response, tuple):
                    msg = email.message_from_bytes(response[1])
                    subject, encoding = decode_header(msg["Subject"])[0]
                    if isinstance(subject, bytes):
                        subject = subject.decode(encoding if encoding else "utf-8")

                    date_str = msg.get("Date")

                    transcript_content = ""

                    # 1. Try to find an attachment (txt or vtt)
                    found_attachment = False
                    if msg.is_multipart():
                        for part in msg.walk():
                            if part.get_content_maintype() == 'multipart':
                                continue
                            if part.get('Content-Disposition') is None:
                                continue

                            filename = part.get_filename()
                            if filename:
                                if filename.endswith('.txt') or filename.endswith('.vtt'):
                                    payload = part.get_payload(decode=True)
                                    if payload:
                                        transcript_content = payload.decode(errors='ignore')
                                        found_attachment = True
                                        break

                    # 2. If no attachment, use the email body
                    if not found_attachment:
                        if msg.is_multipart():
                            for part in msg.walk():
                                if part.get_content_type() == "text/plain":
                                    payload = part.get_payload(decode=True)
                                    if payload:
                                        transcript_content = payload.decode(errors='ignore')
                                        break
                        else:
                            payload = msg.get_payload(decode=True)
                            if payload:
                                transcript_content = payload.decode(errors='ignore')

                    results.append({
                        "id": eid.decode(),
                        "subject": subject,
                        "date": date_str,
                        "transcript": transcript_content
                    })

        mail.logout()
        return results

    except Exception as e:
        # In a real app we might log this, but for now re-raise or return error
        # The prompt says: "If Gmail fails (e.g., bad credentials), show a friendly st.error but do not crash the app."
        # So we should probably let the UI handle the exception or return a specific error object.
        # I'll let it raise and catch it in main.py
        raise e
