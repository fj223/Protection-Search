"""
api/main.py
===========
破冰智眼 — 企业级 FastAPI 后端服务入口（极简版）

架构概览：
    api/main.py          ← 你在这里（< 80 行，仅负责 app 组装 + uvicorn 启动）
    api/config.py        ← 全局配置中心（pydantic-settings）
    api/deps.py          ← 依赖注入 + 生命周期管理
    api/exceptions.py    ← 异常体系 + 全局异常处理器
    api/routers/         ← 路由层
        health.py         → GET  /health
        detect.py         → POST /detect/image
        video_stream.py   → WS   /ws/video_stream
    api/schemas/         ← Pydantic 数据模型
    core/                ← 推理引擎层
        detector.py       → YOLODetector（Protocol 接口 + 线程安全）
        ir_generator.py   → IRGenerator（伪红外热成像）
        frame_processor.py → AsyncFrameProcessor（异步帧处理 + 背压）

依赖：
    pip install fastapi uvicorn[standard] opencv-python loguru pydantic \
               pydantic-settings ultralytics

作者：破冰智眼团队
版本：0.5.0（重构版）
"""

from __future__ import annotations

import sys
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from api.config import settings
from api.deps import lifespan
from api.exceptions import register_exception_handlers
from api.routers import detect, health, video_stream

# ---------------------------------------------------------------------------
# 日志配置
# ---------------------------------------------------------------------------
logger.remove()
logger.add(
    sys.stdout,
    level=settings.LOG_LEVEL.upper(),
    colorize=True,
    format=(
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level:<8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    ),
)
_log_dir = Path(settings.LOG_DIR)
_log_dir.mkdir(parents=True, exist_ok=True)
logger.add(
    _log_dir / "api_{time:YYYY-MM-DD}.log",
    level="DEBUG",
    rotation="1 day",
    retention=settings.LOG_RETENTION,
    encoding="utf-8",
    format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level:<8} | {name}:{function}:{line} | {message}",
)

# ---------------------------------------------------------------------------
# FastAPI 应用创建
# ---------------------------------------------------------------------------
app = FastAPI(
    title="破冰智眼 — AI 多模态视觉缺陷预警系统",
    description=(
        "面向中俄跨境班列的实时视觉缺陷检测与预警后端服务。\n\n"
        "v0.5.0：企业级重构 — 分层架构 + 依赖注入 + 异步背压 + 规范异常。"
    ),
    version="0.5.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册全局异常处理器
register_exception_handlers(app)

# 注册路由
app.include_router(health.router)
app.include_router(detect.router)
app.include_router(video_stream.router)

# ---------------------------------------------------------------------------
# 优雅启动入口
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    logger.info(
        f"启动破冰智眼后端服务 | host={settings.HOST} | port={settings.PORT}"
    )
    try:
        uvicorn.run(
            "api.main:app",
            host=settings.HOST,
            port=settings.PORT,
            log_level=settings.LOG_LEVEL,
            ws_ping_interval=settings.WS_PING_INTERVAL,
            ws_ping_timeout=settings.WS_PING_TIMEOUT,
        )
    except OSError as exc:
        logger.error(f"服务启动失败（端口 {settings.PORT} 可能已被占用）：{exc}")
        sys.exit(1)
