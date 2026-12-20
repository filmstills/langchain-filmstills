from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

KEY = "fs_secret_test_key"
SHOT_ID = "1RNJ47E65GH2BH8VGS9ZM5H3BV"


def shot(**changes: Any) -> dict[str, Any]:
    return {
        "id": SHOT_ID, "score": 0.34, "time": 8762.2, "timecode": "02:26:02", "episode": None,
        "width": 1920, "height": 804, "aspect": 2.39, "shot": "medium", "light": "low_key",
        "colors": ["orange", "brown"], "faces": 3, "has_preview": True,
        "url": f"https://filmstills.io/frame/{SHOT_ID}",
        "thumbnail_url": "https://filmstills.io/i/480.webp?verify=1",
        "preview_url": "https://filmstills.io/p/1.mp4?verify=1", "shot_seconds": None, "clip_seconds": None,
        "film": {
            "id": "1044", "slug": "blade-runner-2049-2017", "title": "Blade Runner 2049",
            "original_title": "Blade Runner 2049", "year": 2017, "directors": ["Denis Villeneuve"],
            "cinematographers": ["Roger Deakins"], "url": "https://filmstills.io/film/blade-runner-2049-2017",
        },
        **changes,
    }  # fmt: skip


def clip(status: str, **changes: Any) -> dict[str, Any]:
    done = status == "done"
    return {
        "clip": {
            "id": "clp_1", "frame_id": SHOT_ID, "format": "mp4", "status": status, "start": None, "end": None,
            "duration": 2.1 if done else None, "has_audio": True if done else None, "size": None,
            "url": "https://filmstills.io/c/clp_1.mp4?signature=1" if done else None,
            "expires_at": "2026-12-20T12:00:00Z" if done else None,
            "error": "Cut failed." if status == "failed" else None, **changes,
        }
    }  # fmt: skip


def refusal(code: str, message: str, **details: Any) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details}}


class Api:
    """Plays the API over real HTTP: gives the prepared answers in turn (the last one again and again)."""

    def __init__(self) -> None:
        self.answers: list[tuple[int, Any, dict[str, str]]] = []
        self.requests: list[dict[str, Any]] = []
        self.url = ""

    def answer(self, body: Any, status: int = 200, **headers: str) -> None:
        self.answers.append(
            (status, body, {name.replace("_", "-"): value for name, value in headers.items()})
        )


@pytest.fixture
def api() -> Iterator[Api]:
    state = Api()

    class Handler(BaseHTTPRequestHandler):
        def respond(self) -> None:
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            state.requests.append(
                {
                    "method": self.command,
                    "path": self.path,
                    "headers": dict(self.headers),
                    "json": json.loads(body) if body else None,
                }
            )
            status, answer, headers = state.answers.pop(0) if len(state.answers) > 1 else state.answers[0]
            content = json.dumps(answer).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(content)))
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(content)

        do_GET = do_POST = respond

        def log_message(self, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    state.url = f"http://127.0.0.1:{server.server_address[1]}"
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    yield state
    server.shutdown()
    server.server_close()
