from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import asyncio
import uuid

from app.database import init_db, async_session_maker
from app.routers import brands, questions, engines, tasks, reports, geo_core, geo_v1, workbench


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时初始化数据库
    await init_db()
    yield
    # 关闭时清理


app = FastAPI(
    title="GEO MVP API",
    description="自用 GEO 检测与报告系统",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(brands.router)
app.include_router(questions.router)
app.include_router(engines.router)
app.include_router(tasks.router)
app.include_router(reports.router)
app.include_router(geo_v1.router)
app.include_router(geo_core.router)
app.include_router(workbench.router)


@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
    response = await call_next(request)
    response.headers["x-request-id"] = request_id
    return response


@app.get("/")
async def root():
    return {"message": "GEO MVP API", "version": "1.0.0"}


@app.get("/health")
async def health():
    return {"status": "ok"}


async def get_db_session():
    """获取数据库会话的生成器"""
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
