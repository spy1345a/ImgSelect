import argparse
import logging
import threading
import webbrowser
from importlib.metadata import version

from werkzeug.serving import make_server

from .server import create_app


def main():
    parser = argparse.ArgumentParser(description="Review photos and videos locally and copy picks to selected_photos.")
    parser.add_argument("--version", action="version", version=f"ImgSelect {version('imgselect')}")
    parser.add_argument("--dir", default=".", help="source directory (default: current directory)")
    parser.add_argument("--port", type=int, default=5000, help="preferred port (default: 5000; 0 for automatic)")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    try:
        app = create_app(args.dir)
    except (OSError, RuntimeError) as exc:
        parser.error(str(exc))
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    try:
        server = make_server("127.0.0.1", args.port, app, threaded=True)
    except SystemExit:
        # Werkzeug exits on bind failure. Let the OS assign a free port.
        server = make_server("127.0.0.1", 0, app, threaded=True)
    with server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"ImgSelect: {url} (Ctrl+C to stop)", flush=True)
        threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        server.serve_forever()
