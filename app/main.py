import time

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from .db.database import engine, Base
from .models import Email  # noqa: F401 — registers Email with Base.metadata
from .routes.dashboard import router as dashboard_router
from .routes.api import router as api_router
from .config import MODEL_NAME

from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request

load_dotenv()

# Create database tables on startup
Base.metadata.create_all(bind=engine)

from sqlalchemy import text
from app.db.database import engine

def verify_schema():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT routing_type FROM emails LIMIT 1"))
    except Exception:
        raise RuntimeError(
            "DB schema mismatch: 'routing_type' column missing. "
            "Run: python scripts/migrate_routing_type.py"
        )

verify_schema()

app = FastAPI(title="Email Automation Dashboard")
print(f"Claude API initialized successfully (model: {MODEL_NAME})")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_KEY = "test-api-key"

@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    if request.method == "OPTIONS":
        return await call_next(request)
    if (
        request.url.path.startswith("/docs")
        or request.url.path.startswith("/openapi")
        or request.url.path.startswith("/api/invoice")
    ):
        return await call_next(request)
    api_key = request.headers.get("x-api-key")
    if api_key != API_KEY:
        return JSONResponse(status_code=401, content={"detail": "Unauthorized"})
    return await call_next(request)

REQUEST_LOG: dict = {}

def is_rate_limited(ip: str) -> bool:
    now = time.time()
    window = 60
    limit = 30
    if ip not in REQUEST_LOG:
        REQUEST_LOG[ip] = []
    REQUEST_LOG[ip] = [t for t in REQUEST_LOG[ip] if now - t < window]
    if len(REQUEST_LOG[ip]) >= limit:
        return True
    REQUEST_LOG[ip].append(now)
    return False

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host
    if is_rate_limited(client_ip):
        return JSONResponse(status_code=429, content={"detail": "Too many requests"})
    return await call_next(request)

# Dashboard UI
app.include_router(dashboard_router)

# JSON API for SPA frontend
app.include_router(api_router)

@app.get("/")
def read_root():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/dashboard")

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            # Simple ping/pong or event loop
            data = await ws.receive_text()
            await ws.send_json({"type": "ping", "data": data})
    except WebSocketDisconnect:
        pass

from fastapi.responses import FileResponse

@app.get("/api/invoice/{invoice_id}")
def download_invoice(invoice_id: str):
    path = f"invoices/{invoice_id}.pdf"
    return FileResponse(path, filename=f"{invoice_id}.pdf")
