from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import BGM_DIR, EXPORTS_DIR, MEDIA_DIR
from .database import SessionLocal, init_db
from .routers import (
    analysis,
    analytics,
    assets,
    books,
    collector,
    dashboard,
    rewrite,
    settings,
    studio,
)
from .seed import seed_initial_data
from .services.bgm_gen import ensure_bgm_tracks


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    ensure_bgm_tracks()
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="拆解剪 · 视频号国学历史与养生图书带货工作台",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount routers
app.include_router(dashboard.router)
app.include_router(books.router)
app.include_router(collector.router)
app.include_router(analysis.router)
app.include_router(assets.router)
app.include_router(rewrite.router)
app.include_router(studio.router)
app.include_router(analytics.router)
app.include_router(settings.router)

# Static mounts (BGM mounted explicitly before /media so /media/bgm/* resolves cleanly)
app.mount("/media/bgm", StaticFiles(directory=str(BGM_DIR)), name="bgm")
app.mount("/media", StaticFiles(directory=str(MEDIA_DIR)), name="media")
app.mount("/exports", StaticFiles(directory=str(EXPORTS_DIR)), name="exports")
