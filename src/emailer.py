"""Step 7, piece 3: write and send the interview / rejection emails.
Only Python's built-in email tools are used (no new packages). The Gmail address and app password
come from .streamlit/secrets.toml, never from this code."""
import smtplib                                                # sends email (built into Python)
import uuid                                                   # a unique id for each calendar event
from datetime import datetime, timedelta, timezone            # start/end times of the interview
from email.message import EmailMessage                        # builds an email, with attachments

SMTP_HOST, SMTP_PORT = "smtp.gmail.com", 465                  # Gmail's server; 465 = encrypted (SSL) from the start

# Default texts. HR can edit them in the app. {words} in curly brackets are filled in per candidate.
SUBJECTS = {"invite": "Interview invitation: {job_title}",
            "reject": "Your application: {job_title}"}
BODIES = {
    "invite": """Dear {name},

Thank you for applying for the {job_title} position. We were impressed by your application and would like to invite you to an interview.

Please reply to this email with the time that suits you best:
{slots}

{details}

The first time slot is attached as a calendar file (interview.ics).

Kind regards,
{hr_name}""",
    "reject": """Dear {name},

Thank you for your interest in the {job_title} position and for the time you took to apply.

After careful review, we have decided to move forward with other candidates whose experience more closely matches the needs of this role. This was not an easy decision.

We wish you every success in your job search.

Kind regards,
{hr_name}""",
}


def fill(template, values):
    """Put the candidate's values into the {placeholders}. Unknown {words} are simply left as they are
    (plain replace, not str.format, so a typo by HR can't crash the app)."""
    for key, value in values.items():
        template = template.replace("{" + key + "}", value)
    return template


def ics_text(text):
    """Calendar files need a backslash before \\ ; and , (rule of the .ics format)."""
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def make_ics(start, minutes, title, place):
    """A tiny calendar file for one interview. Opening it adds the event to Google/Outlook/Apple calendar.
    The time has no time zone, so calendars read it as the reader's local time (fine for Kigali)."""
    end = start + timedelta(minutes=minutes)                  # when the interview finishes
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//HireLens//EN", "METHOD:PUBLISH",
             "BEGIN:VEVENT",
             f"UID:{uuid.uuid4()}@hirelens",                  # unique id, so two invites never clash
             f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",   # when the file was made (UTC)
             f"DTSTART:{start:%Y%m%dT%H%M%S}",                # start, e.g. 20261207T100000
             f"DTEND:{end:%Y%m%dT%H%M%S}",
             f"SUMMARY:{ics_text(title)}",                    # event name in the calendar
             f"LOCATION:{ics_text(place)}",                   # address or meeting link
             "END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(lines) + "\r\n"                        # the .ics format wants Windows-style line ends


def build_message(sender, to, subject, body, ics=None):
    """One email. If ics is given, it is attached as interview.ics."""
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, to, subject
    msg.set_content(body)                                     # plain text body
    if ics:
        msg.add_attachment(ics.encode("utf-8"), maintype="text", subtype="calendar",
                           filename="interview.ics")
    return msg


def send_all(messages, address, app_password):
    """Send many emails over ONE Gmail connection. messages = list of (key, EmailMessage).
    Returns a log: list of (key, ok, error text). A wrong password raises an error before anything is sent."""
    log = []
    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=30) as server:   # 'with' closes the connection
        server.login(address, app_password)                   # Gmail app password, not the normal one
        for key, msg in messages:
            try:
                server.send_message(msg)
                log.append((key, True, ""))
            except Exception as error:                        # e.g. an invalid address: keep going
                log.append((key, False, str(error)))
    return log
