import secrets

from flask import Flask, abort, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from .image_handler import preview
from .scanner import VIDEO
from .session import Session
from .video_handler import video_preview


def create_app(directory="."):
    app = Flask(__name__)
    app.config.update(TRUSTED_HOSTS=["127.0.0.1"], MAX_CONTENT_LENGTH=4096)
    session = Session(directory)
    token = secrets.token_urlsafe()

    @app.after_request
    def protect(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "sandbox; default-src 'none'; style-src 'unsafe-inline'"
            if response.mimetype == "image/svg+xml" else
            "default-src 'self'; img-src 'self' blob:; object-src 'none'; "
            "frame-ancestors 'none'; base-uri 'none'"
        )
        return response

    @app.get("/")
    def index():
        with session.lock:
            return render_template("index.html", token=token, state=session.state())

    @app.get("/preview/<int:revision>")
    def media(revision):
        with session.lock:
            if revision != session.revision or not session.current:
                abort(409)
            try:
                session.check_root()
                if session.current.suffix.lower() in VIDEO:
                    return video_preview(session.current, request.args.get("convert") == "1")
                return preview(session.current)
            except HTTPException:
                raise
            except Exception:
                # Pillow and optional codecs raise different errors for malformed files.
                abort(422, "Preview unavailable")

    @app.post("/action")
    def action():
        origin = request.host_url.rstrip("/")
        if (request.headers.get("X-PhotoSelect") != token
                or request.headers.get("Origin", origin) != origin):
            abort(403)
        data = request.get_json()
        if not isinstance(data, dict) or type(data.get("revision")) is not int:
            abort(400)
        with session.lock:
            name = session.current.name if session.current else None
            if data["revision"] != session.revision or data.get("name") != name:
                return jsonify(error="Review changed. Reload to continue."), 409
            try:
                session.act(data.get("action"))
            except (OSError, ValueError) as exc:
                return jsonify(error=str(exc)), 400
            return jsonify(session.state())

    return app
