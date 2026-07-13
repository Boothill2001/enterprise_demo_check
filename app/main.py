"""
FastAPI Application Entry Point.

Đây là file ĐẦU TIÊN chạy khi start server.
Nó "gom" tất cả các phần lại với nhau: routes, templates, static files.

CHẠY: python -m uvicorn app.main:app --reload
HOẶC: python app/main.py
"""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api.routes import router as api_router
from app.config import settings
from app.database import init_db

# === Tạo FastAPI app ===
app = FastAPI(
    title=settings.app_name,
    description="AI-powered operations automation platform for EdTech",
    version="1.0.0",
)

# === CORS middleware ===
# WHY: Cho phép frontend (browser) gọi API từ domain khác.
# Nếu không có CORS → browser block request → frontend không hoạt động.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# === Mount static files (CSS, JS) ===
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR / "static")), name="static")

# === Jinja2 templates ===
templates = Jinja2Templates(directory=str(FRONTEND_DIR / "templates"))

# === Include API routes ===
app.include_router(api_router)


# === Frontend pages ===
@app.get("/", response_class=HTMLResponse)
async def playground_page(request: Request):
    """Trang chính — Agent Playground."""
    return templates.TemplateResponse("playground.html", {"request": request})


@app.get("/review", response_class=HTMLResponse)
async def review_page(request: Request):
    """Trang Human Review Queue."""
    return templates.TemplateResponse("review.html", {"request": request})


@app.get("/runs", response_class=HTMLResponse)
async def runs_page(request: Request):
    """Trang Runs History & Audit."""
    return templates.TemplateResponse("runs.html", {"request": request})


@app.get("/architecture", response_class=HTMLResponse)
async def architecture_page(request: Request):
    """Trang Architecture Explorer."""
    return templates.TemplateResponse("architecture.html", {"request": request})


# === Startup event ===
@app.on_event("startup")
async def startup():
    """Chạy khi server start — init database."""
    init_db()


# === Entry point ===
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)
