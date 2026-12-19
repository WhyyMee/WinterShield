"""Local-only static Next export plus authenticated FastAPI, one isolated run per selector."""

import html, json
from threading import Lock
from uuid import UUID
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.exceptions import HTTPException
from starlette.staticfiles import StaticFiles
from backend.wintershield.api import create_app
from backend.wintershield.auth import DevTokens, InvalidToken
from backend.wintershield.planning import ROOT
from backend.wintershield.repository import InMemoryRepository
from backend.wintershield.web import WebService
from scripts.seed_demo import seed, COORD, volunteer


class Demo:
    def __init__(self, root=None):
        self.root = root or ROOT / "frontend/out"
        self.files = StaticFiles(directory=self.root, check_dir=False)
        self.tokens = DevTokens()
        self.lock = Lock()
        self.apps = {}

    def select(self, key):
        with self.lock:
            if key not in self.apps:
                if len(self.apps) >= 64:
                    return None
                svc = WebService(InMemoryRepository(), key[1], key[2])
                seed(svc, key[1])
                self.apps[key] = create_app(service=svc, verifier=self.tokens)
            return self.apps[key]

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            while True:
                msg = await receive()
                if msg["type"] == "lifespan.shutdown":
                    await send({"type": "lifespan.shutdown.complete"})
                    return
                await send({"type": "lifespan.startup.complete"})
        path = scope["path"]
        if path in ("/", "/index.html"):
            actors = [COORD, volunteer("V01"), volunteer("V04")]
            tokens = {a.user_id: self.tokens.issue(a) for a in actors}
            tag = (
                '<meta name="wintershield-dev" content="'
                + html.escape(json.dumps(tokens), quote=True)
                + '">'
            )
            markup = (
                (self.root / "index.html")
                .read_text()
                .replace("</head>", tag + "</head>")
            )
            app = HTMLResponse(
                markup, headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"}
            )
        elif path in ("/design", "/design/"):
            app = HTMLResponse((self.root / "design.html").read_text())
        elif path.startswith("/v1/") or path in ("/health", "/openapi.json", "/docs"):
            h = Headers(scope=scope)
            run = h.get("x-demo-run", "initial")
            item = h.get("x-demo-item", "blanket")
            weather = h.get("x-demo-weather") == "open"
            try:
                if run != "initial":
                    UUID(run)
                if item not in ("blanket", "jacket"):
                    raise ValueError()
                if path.startswith("/v1/"):
                    identity = self.tokens.verify(
                        h.get("authorization", "").removeprefix("Bearer ")
                    )
                    if (
                        weather
                        and identity.role != "coordinator"
                        and (run, item, weather) not in self.apps
                    ):
                        raise InvalidToken()
                app = await run_in_threadpool(self.select, (run, item, weather))
                if app is None:
                    app = JSONResponse(
                        {"detail": "Demo run limit reached. Restart locally."}, 409
                    )
            except InvalidToken:
                app = JSONResponse(
                    {"detail": "Reload the local page to refresh your token."}, 401
                )
            except ValueError:
                app = JSONResponse({"detail": "Invalid demo selection"}, 422)
        else:
            app = self.files
        try:
            await app(scope, receive, send)
        except HTTPException as exc:
            await Response(status_code=exc.status_code)(scope, receive, send)


def application():
    return TrustedHostMiddleware(
        Demo(), allowed_hosts=["127.0.0.1", "localhost", "test"]
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(application(), host="127.0.0.1", port=8000)
