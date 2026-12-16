"""AI-Based Autism Support Web Application - main file: settings, page groups and starting the server.

Start with:   python app.py        (or double-click start.bat on Windows)
Then open:    http://127.0.0.1:5000 on this computer, or the Wi-Fi address shown, on a tablet or phone.
"""
import secrets
import socket
import sys
import threading
import webbrowser
from datetime import timedelta
from pathlib import Path

from flask import Flask, render_template

# All Python files of the application are in the python/ folder.
sys.path.insert(0, str(Path(__file__).resolve().parent / "python"))
import database  # noqa: E402
import games  # noqa: E402
import learner_pages  # noqa: E402
import parent_pages  # noqa: E402
import texts  # noqa: E402
from security import check_csrf, csrf_token  # noqa: E402

PORT = 5000


def load_secret_key():
    """A random key that signs the session cookie. Created once and kept in instance/."""
    key_file = database.BASE_DIR / "instance" / "secret_key.txt"
    key_file.parent.mkdir(exist_ok=True)
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32), encoding="utf-8")
    return key_file.read_text(encoding="utf-8").strip()


def create_app(settings=None):
    # website/ holds the HTML pages; each page has its own CSS and script inside
    app = Flask(__name__, template_folder="website", static_folder="website")
    app.config.update(
        SECRET_KEY=load_secret_key(),
        DATABASE=str(database.DATABASE_PATH),
        DEMO_DATA=True,                          # the child's profile, picture cards and games on the first run
        CSRF_ENABLED=True,
        SESSION_COOKIE_HTTPONLY=True,            # the session cookie is hidden from JavaScript
        SESSION_COOKIE_SAMESITE="Lax",           # and is not sent from other websites
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    )
    app.config.update(settings or {})
    database.setup_database(app.config["DATABASE"], app.config["DEMO_DATA"])
    database.backup_database(app.config["DATABASE"])

    app.teardown_appcontext(database.close_db)
    app.before_request(check_csrf)
    app.register_blueprint(learner_pages.bp)
    app.register_blueprint(parent_pages.bp)
    app.jinja_env.globals.update(csrf_token=csrf_token, t=texts.t, picture=games.picture, levels_of=games.levels_of, pick=texts.pick, SKILL_TITLES=texts.SKILL_TITLES,
                                 SKILL_NAMES=texts.SKILL_NAMES, CATEGORY_NAMES=texts.CATEGORY_NAMES,
                                 digits=texts.arabic_digits)

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("11_error_page.html", code=404, lang="en", message="This page does not exist."), 404

    return app


def wifi_address():
    """The address that tablets and phones on the same Wi-Fi use to open the application."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # no data is sent; this only finds the local network address
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


if __name__ == "__main__":
    application = create_app()
    print(f"\n  On this computer:  http://127.0.0.1:{PORT}")
    print(f"  On a tablet/phone: http://{wifi_address()}:{PORT}  (same Wi-Fi)")
    print("  Parent area:       the Parent button on the home screen, password: admin\n")
    if "--open-browser" in sys.argv:
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}")).start()
    application.run(host="0.0.0.0", port=PORT, debug=False)
