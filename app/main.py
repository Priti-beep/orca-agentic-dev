"""ORCA local-first API. All language-model inference runs through local Ollama."""
import asyncio
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app import memory
from app.local_llm import OllamaClient, LocalModelError
from app.openrouter_llm import OpenRouterClient
from app.companion import Companion
from app.dev_agents import DeveloperTeam, DEVELOPER_AGENTS

model = OpenRouterClient() if os.getenv("ORCA_PROVIDER", "ollama").lower() == "openrouter" else OllamaClient()
companion = Companion(model)
developer_team = DeveloperTeam(model)


@asynccontextmanager
async def lifespan(app: FastAPI):
    memory.initialize()
    yield


app = FastAPI(title="ORCA Local Companion", version="2.0.0", lifespan=lifespan)
allowed_origins = [
    item.strip() for item in os.getenv(
        "ORCA_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000",
    ).split(",") if item.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str = Field(default="default", min_length=1, max_length=120)


class MemoryRequest(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


class PlanRequest(BaseModel):
    task: str = Field(min_length=1, max_length=5000)


class PlanBatchRequest(BaseModel):
    tasks: list[str] = Field(min_length=1, max_length=6)


@app.get("/api/health")
async def health():
    status = await model.health()
    return {
        "status": "ok" if status["available"] else "degraded",
        "service": "ORCA Local Companion",
        "mode": os.getenv("ORCA_PROVIDER", "ollama").lower(),
        "external_ai_api": os.getenv("ORCA_PROVIDER", "ollama").lower() == "openrouter",
        **status,
    }


@app.get("/api/agents")
def agents():
    return {
        "mode": os.getenv("ORCA_PROVIDER", "ollama").lower(),
        "agents": [
            {"id": key, "name": value["name"], "role": value["role"], "focus": value["focus"]}
            for key, value in DEVELOPER_AGENTS.items()
        ],
    }


@app.post("/api/chat")
async def chat(request: ChatRequest):
    try:
        return await companion.reply(request.conversation_id, request.message)
    except LocalModelError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/memories")
async def add_memory(request: MemoryRequest):
    created = await asyncio.to_thread(memory.save_memory, request.content)
    return {"saved": created, "memories": await asyncio.to_thread(memory.list_memories)}


@app.get("/api/memories")
async def get_memories():
    return await asyncio.to_thread(memory.list_memories)


@app.get("/api/knowledge")
async def get_knowledge(category: str | None = None, limit: int = 200):
    bounded_limit = max(1, min(limit, 500))
    return await asyncio.to_thread(memory.get_knowledge, bounded_limit, category)


@app.get("/api/knowledge/search")
async def search_knowledge(q: str, limit: int = 10):
    bounded_limit = max(1, min(limit, 50))
    return await asyncio.to_thread(memory.search_knowledge, q, bounded_limit)


@app.delete("/api/knowledge/{item_id}")
async def delete_knowledge(item_id: int):
    deleted = await asyncio.to_thread(memory.deactivate_knowledge, item_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Knowledge item not found.")
    return {"deleted": True, "id": item_id}


@app.post("/api/developer-team/plan")
async def developer_plan(request: PlanRequest):
    try:
        return await developer_team.plan(request.task)
    except LocalModelError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/developer-team/execute")
async def developer_execute(request: PlanBatchRequest):
    cleaned = [task.strip() for task in request.tasks if task.strip()]
    if not cleaned:
        raise HTTPException(status_code=422, detail="Provide at least one non-empty task.")
    try:
        return await developer_team.plan_many(cleaned)
    except LocalModelError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api")
def root():
    return {
        "name": "ORCA",
        "mode": os.getenv("ORCA_PROVIDER", "ollama").lower(),
        "message": "Your ORCA companion runtime is ready.",
        "docs": "/docs",
    }
