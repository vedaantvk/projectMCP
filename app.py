"""Folio backend: local web UI <-> Gemini <-> MCP folder server.

Run with:  uv run python app.py
"""
import asyncio
import json
import os
import secrets
import sys
import threading
import time
import traceback
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path

import keyring
import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import types
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import BaseModel

try:
    from dotenv import load_dotenv

    load_dotenv()  # dev convenience only
except ImportError:
    pass

# A windowed exe has no console, so stdout/stderr can be None.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

APP_NAME = "Folio"
PORT = 8765
DEFAULT_MODEL = "gemini-3.5-flash-lite"
MAX_TOOL_ROUNDS = 10
MAX_TOOL_TEXT = 20000

FROZEN = getattr(sys, "frozen", False)  # True inside the packaged .exe
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
SERVER_PATH = HERE / "server.py"
UI_DIR = HERE / "ui"
DATA_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / APP_NAME
SETTINGS_FILE = DATA_DIR / "settings.json"

# Random per launch. Injected into the served page; every /api call must send it.
TOKEN = secrets.token_urlsafe(32)

SYSTEM_PROMPT = (
    "You help the user explore the files and folders inside one chosen folder. "
    "Use the provided tools to look things up instead of guessing. Folder names "
    "are relative to the chosen folder. You can only read metadata and names, "
    "never file contents, and you cannot change anything. Be concise."
)


# ---------- settings and key storage ----------
def load_settings() -> dict:
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_settings(data: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def get_api_key() -> str | None:
    try:
        key = keyring.get_password(APP_NAME, "gemini_api_key")
    except Exception:
        key = None
    return key or os.environ.get("GEMINI_API_KEY")  # env var = dev fallback


# ---------- MCP bridge ----------
class McpBridge:
    """Owns the MCP server subprocess in one long-lived task.

    The stdio/session context managers must be entered and exited by the same
    task, so they live in _run() and never in a request handler.
    """

    def __init__(self):
        self.session: ClientSession | None = None
        self.declarations: list[types.FunctionDeclaration] = []
        self._task: asyncio.Task | None = None
        self._ready = asyncio.Event()
        self._stop = asyncio.Event()
        self._error: Exception | None = None

    async def _run(self, folder: str):
        try:
            if FROZEN:
                # No Python on the user's PC: the exe starts itself as the server.
                params = StdioServerParameters(
                    command=sys.executable, args=["--mcp-server", folder]
                )
            else:
                params = StdioServerParameters(
                    command=sys.executable, args=[str(SERVER_PATH), folder]
                )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = (await session.list_tools()).tools
                    self.declarations = [
                        types.FunctionDeclaration(
                            name=t.name,
                            description=t.description or "",
                            parameters_json_schema=t.input_schema,
                        )
                        for t in tools
                    ]
                    self.session = session
                    self._ready.set()
                    await self._stop.wait()
        except BaseException as e:
            traceback.print_exc()
            self._error = e
        finally:
            self.session = None
            self._ready.set()

    async def start(self, folder: str):
        await self.stop()
        self._error = None
        self._ready = asyncio.Event()
        self._stop = asyncio.Event()
        self._task = asyncio.create_task(self._run(folder))
        await asyncio.wait_for(self._ready.wait(), timeout=30)
        if self.session is None:
            raise RuntimeError(f"MCP server failed to start: {self._error}")

    async def stop(self):
        if self._task is not None:
            self._stop.set()
            try:
                await asyncio.wait_for(self._task, timeout=10)
            except Exception:
                self._task.cancel()
            self._task = None


bridge = McpBridge()
chat_lock = asyncio.Lock()
history: list[types.Content] = []


# ---------- app ----------
@asynccontextmanager
async def lifespan(_app: FastAPI):
    folder = load_settings().get("folder")
    if folder and Path(folder).is_dir():
        try:
            await bridge.start(folder)
        except Exception as e:
            print("Could not start MCP server:", e, file=sys.stderr)
    yield
    await bridge.stop()


app = FastAPI(lifespan=lifespan)
ALLOWED_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}


@app.middleware("http")
async def check_host(request: Request, call_next):
    # Blocks DNS-rebinding attacks from other websites.
    if request.headers.get("host") not in ALLOWED_HOSTS:
        return JSONResponse({"detail": "Bad host"}, status_code=403)
    return await call_next(request)


def require_token(x_app_token: str | None = Header(default=None)):
    if not x_app_token or not secrets.compare_digest(x_app_token, TOKEN):
        raise HTTPException(401, "Unauthorized")


class KeyIn(BaseModel):
    api_key: str


class FolderIn(BaseModel):
    path: str


class ChatIn(BaseModel):
    message: str


@app.get("/", response_class=HTMLResponse)
async def index():
    page = UI_DIR / "index.html"
    if not page.exists():
        return HTMLResponse("ui/index.html not found", status_code=404)
    return HTMLResponse(page.read_text(encoding="utf-8").replace("__APP_TOKEN__", TOKEN))


@app.get("/api/status", dependencies=[Depends(require_token)])
async def status():
    s = load_settings()
    return {
        "has_key": bool(get_api_key()),
        "folder": s.get("folder"),
        "folder_ready": bridge.session is not None,
        "model": s.get("model", DEFAULT_MODEL),
    }


@app.post("/api/key", dependencies=[Depends(require_token)])
async def set_key(body: KeyIn):
    key = body.api_key.strip()
    if not key:
        raise HTTPException(400, "Empty key")
    keyring.set_password(APP_NAME, "gemini_api_key", key)
    return {"ok": True}


@app.post("/api/folder", dependencies=[Depends(require_token)])
async def set_folder(body: FolderIn):
    path = Path(body.path.strip().strip('"')).expanduser()
    if not path.is_dir():
        raise HTTPException(400, "That is not a folder")
    path = path.resolve()
    try:
        await bridge.start(str(path))
    except Exception as e:
        raise HTTPException(500, str(e))
    s = load_settings()
    s["folder"] = str(path)
    save_settings(s)
    history.clear()
    return {"ok": True, "folder": str(path)}


@app.post("/api/reset", dependencies=[Depends(require_token)])
async def reset():
    history.clear()
    return {"ok": True}


@app.post("/api/chat", dependencies=[Depends(require_token)])
async def chat(body: ChatIn):
    key = get_api_key()
    if not key:
        raise HTTPException(400, "Set your Gemini API key first")
    if bridge.session is None:
        raise HTTPException(400, "Choose a folder first")

    settings = load_settings()
    model = settings.get("model", DEFAULT_MODEL)
    folder = settings.get("folder", "")
    system_prompt = (
        SYSTEM_PROMPT
        + f"\n\nThe chosen folder is: {folder}\n"
        + "Tool folder_name arguments are relative to it. Use '.' as folder_name "
        + "when the user means the chosen folder itself (for example 'this folder'). "
        + "get_folder lists the subfolders of the chosen folder. "
        + "Call only the tools you need, and once you have the results, answer "
        + "the user directly instead of calling more tools."
    )
    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        tools=[types.Tool(function_declarations=bridge.declarations)],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )

    async with chat_lock:
        client = genai.Client(api_key=key)
        # Work on a copy so a failed request never leaves broken history.
        contents = list(history)
        contents.append(
            types.Content(role="user", parts=[types.Part.from_text(text=body.message)])
        )
        used: list[dict] = []

        try:
            for _ in range(MAX_TOOL_ROUNDS):
                response = await client.aio.models.generate_content(
                    model=model, contents=contents, config=config
                )
                calls = response.function_calls
                if response.candidates:
                    contents.append(response.candidates[0].content)

                if not calls:
                    history[:] = contents
                    return {"reply": response.text or "", "tools": used}

                parts = []
                for call in calls:
                    args = dict(call.args or {})
                    used.append({"name": call.name, "args": args})
                    try:
                        result = await bridge.session.call_tool(call.name, args)
                        text = "\n".join(
                            b.text for b in result.content if hasattr(b, "text")
                        )
                        key_name = "error" if result.is_error else "result"
                    except Exception as e:
                        text, key_name = f"{type(e).__name__}: {e}", "error"
                    print(f"[tool] {call.name} {args} -> {text[:200]!r}", flush=True)
                    parts.append(
                        types.Part.from_function_response(
                            name=call.name,
                            response={key_name: text[:MAX_TOOL_TEXT]},
                        )
                    )
                contents.append(types.Content(role="user", parts=parts))
        except Exception as e:
            raise HTTPException(502, f"{type(e).__name__}: {e}")

    raise HTTPException(
        500,
        "Too many tool-call rounds. Tools tried: "
        + ", ".join(u["name"] for u in used[-6:]),
    )


if (UI_DIR / "assets").is_dir():  # a Vite/React build puts its files here
    app.mount("/assets", StaticFiles(directory=UI_DIR / "assets"), name="assets")


def run_mcp_server_mode():
    """Used by the packaged exe: act as the MCP folder server over stdio."""
    folder = sys.argv[2]
    sys.argv = [sys.argv[0], folder]  # server.py reads the folder from argv[1]
    import server

    server.mcp.run(transport="stdio")


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--mcp-server":
        run_mcp_server_mode()
        return

    url = f"http://127.0.0.1:{PORT}/"
    config = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_config=None)
    web = uvicorn.Server(config)
    threading.Thread(target=web.run, daemon=True).start()
    while not web.started:
        if not any(t.name != "MainThread" and t.is_alive() for t in threading.enumerate()):
            return  # server thread died (for example, the port is busy)
        time.sleep(0.05)

    try:
        import webview

        webview.create_window(APP_NAME, url, width=1000, height=760)
        webview.start()
    except Exception:
        traceback.print_exc()
        print(f"No desktop window available. Open {url} in your browser (Ctrl+C to stop).")
        webbrowser.open(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    web.should_exit = True


if __name__ == "__main__":
    main()