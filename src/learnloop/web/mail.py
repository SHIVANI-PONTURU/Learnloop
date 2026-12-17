"""Outbound mail, Resend HTTP API with a console fallback."""
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from ..config import Settings

logger = logging.getLogger(__name__)

_RESEND_URL = "https://api.resend.com/emails"


class ConsoleMailer:
    name = "console"

    def __init__(self, sender: str):
        self.sender = sender

    def send(self, *, to: str, subject: str, html: str, text: str = "") -> bool:
        logger.info("[console-mail] from=%s to=%s subject=%r\n%s",
                    self.sender, to, subject, text or html)
        print(f"\n=== LearnLoop mail (no RESEND_API_KEY set; not actually sent) ===\n"
              f"To: {to}\nSubject: {subject}\n\n{text or html}\n"
              f"=================================================================\n")
        return True


class ResendMailer:
    name = "resend"

    def __init__(self, api_key: str, sender: str):
        self.api_key = api_key
        self.sender = sender

    def send(self, *, to: str, subject: str, html: str, text: str = "") -> bool:
        body = json.dumps({
            "from": self.sender, "to": [to], "subject": subject,
            "html": html, **({"text": text} if text else {}),
        }).encode("utf-8")
        req = urllib.request.Request(
            _RESEND_URL, data=body, method="POST",
            headers={"Authorization": f"Bearer {self.api_key}",
                     "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                ok = 200 <= resp.status < 300
                if not ok:
                    logger.warning("resend returned status %s", resp.status)
                return ok
        except urllib.error.URLError as exc:
            logger.warning("resend send failed: %s", exc)
            return False


def get_mailer(settings: Settings):
    if settings.resend_api_key:
        return ResendMailer(settings.resend_api_key, settings.mail_from)
    return ConsoleMailer(settings.mail_from)


def _esc(s: str) -> str:
    """Minimal HTML escape: names and project titles are learner-supplied."""
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def invite_email(*, inviter: str, title: str, join_url: str, focus: str = "",
                 join_code: str = "") -> tuple[str, str, str]:
    """(subject, html, text) for a group project invitation."""
    who = (inviter or "A teammate").strip()
    proj = (title or "a group project").strip()
    subject = f"{who} invited you to {proj} on LearnLoop"
    focus_line = (f"\nThey suggested you take on: {focus}\n" if focus else "")
    code_line = (f"\nIf the link does not work, sign in and enter this join code: {join_code}\n"
                 if join_code else "")
    text = (f"Hi,\n\n{who} has invited you to work on \"{proj}\" in LearnLoop.\n"
            f"{focus_line}\nOpen this link to join. You will be added automatically, "
            f"there is no code to type:\n\n{join_url}\n{code_line}\n"
            "If you were not expecting this, you can ignore this email.")
    html = (
        f"<div style='font-family:sans-serif;max-width:520px'>"
        f"<h2>You have been invited to a project</h2>"
        f"<p><b>{_esc(who)}</b> has invited you to work on "
        f"<b>{_esc(proj)}</b> in LearnLoop.</p>"
        + (f"<p>They suggested you take on: {_esc(focus)}</p>" if focus else "")
        + f"<p><a href='{_esc(join_url)}' style='background:#7c3aed;color:#fff;padding:10px 18px;"
        f"border-radius:8px;text-decoration:none'>Join the project</a></p>"
        f"<p style='color:#888;font-size:12px'>You will be added automatically, there is "
        f"no code to enter.</p>"
        + (f"<p style='color:#888;font-size:12px'>If the button does not work, sign in and "
           f"use the join code <b>{_esc(join_code)}</b>.</p>" if join_code else "")
        + "<p style='color:#888;font-size:12px'>If you were not expecting this, ignore "
          "this email.</p></div>")
    return subject, html, text


def reset_email(name: str, reset_url: str) -> tuple[str, str, str]:
    """(subject, html, text) for a password reset."""
    subject = "Reset your LearnLoop password"
    text = (f"Hi {name or 'there'},\n\nOpen this link to choose a new password:\n\n"
            f"{reset_url}\n\nThe link expires in 2 hours. "
            "If you didn't ask for this, you can ignore this email.")
    html = (
        f"<div style='font-family:sans-serif;max-width:520px'>"
        f"<h2>Reset your password</h2>"
        f"<p>Hi {name or 'there'}, choose a new password with the link below.</p>"
        f"<p><a href='{reset_url}' style='background:#7c3aed;color:#fff;padding:10px 18px;"
        f"border-radius:8px;text-decoration:none'>Set a new password</a></p>"
        f"<p style='color:#888;font-size:12px'>Expires in 2 hours. "
        f"If you didn't ask for this, ignore this email.</p></div>")
    return subject, html, text
