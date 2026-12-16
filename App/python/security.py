"""Parent area check and form protection (report Section 5.3.8).

The application runs on the family's own computer, so there are no user accounts. The parent area is opened with
one easy parent password ("admin" unless the PARENT_PASSWORD setting changes it), so that a child does not change
the settings by accident.
"""
import os
import secrets
import time
from functools import wraps

from flask import abort, current_app, redirect, request, session, url_for

PARENT_TIMEOUT_MIN = 30          # the parent area closes after 30 minutes without activity
PARENT_PASSWORD = os.environ.get("PARENT_PASSWORD", "admin")


def csrf_token():
    """A secret number placed in every form; a form without it is refused (stops fake forms from other sites)."""
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def check_csrf():
    if request.method != "POST" or not current_app.config.get("CSRF_ENABLED", True):
        return
    sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
    expected = session.get("csrf", "")
    if not sent or not expected or not secrets.compare_digest(sent, expected):  # empty never counts as a match
        abort(400)


def check_parent_password(typed: str) -> bool:
    """Spaces around the word and capital letters do not matter, so "Admin " also opens the parent area."""
    if not secrets.compare_digest(typed.strip().lower(), PARENT_PASSWORD.lower()):
        return False
    session["parent_since"] = time.time()
    return True


def parent_is_in():
    since = session.get("parent_since")
    if since is None or time.time() - since > PARENT_TIMEOUT_MIN * 60:
        session.pop("parent_since", None)
        return False
    session["parent_since"] = time.time()            # activity keeps the parent area open
    return True


def parent_required(view):
    """Page decorator: parent pages first ask the parent password."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not parent_is_in():
            return redirect(url_for("parent.check", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def close_parent_area():
    session.pop("parent_since", None)
