"""Optional local preview server for the describe -> generate -> see loop.

    python -m fixture_gen.preview --dir output --port 8765

Serves the viewer at /viewer/ and one output directory at /files/, on
127.0.0.1 only. Open the printed URL; with watch=1 the viewer reloads
whenever the STL is regenerated. The viewer also works without this server
(open viewer/index.html and pick the files), so this is a convenience only.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import socketserver
from pathlib import Path

VIEWER_DIR = Path(__file__).resolve().parent.parent / "viewer"


class _Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, files_dir: Path, **kwargs):
        self.files_dir = files_dir
        super().__init__(*args, **kwargs)

    def translate_path(self, path: str) -> str:
        path = path.split("?", 1)[0].split("#", 1)[0]
        for prefix, base in (("/viewer/", VIEWER_DIR), ("/files/", self.files_dir)):
            if path.startswith(prefix):
                # SimpleHTTPRequestHandler normalises and blocks ".." for us
                # when we hand it a directory-relative path.
                self.directory = str(base)
                return super().translate_path("/" + path[len(prefix):])
        return str(VIEWER_DIR / "__not_found__")

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):  # keep the agent's terminal quiet
        pass


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="fixture_gen.preview", description=__doc__.splitlines()[0])
    ap.add_argument("--dir", type=Path, default=Path("output"), help="directory holding the STL files")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--stl", default="rack.stl", help="STL file name to open in the printed URL")
    args = ap.parse_args(argv)

    files_dir = args.dir.resolve()
    files_dir.mkdir(parents=True, exist_ok=True)
    handler = functools.partial(_Handler, files_dir=files_dir)
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", args.port), handler) as httpd:
        print(f"Serving {files_dir}")
        print(f"Open: http://127.0.0.1:{args.port}/viewer/index.html?stl=/files/{args.stl}&watch=1", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
