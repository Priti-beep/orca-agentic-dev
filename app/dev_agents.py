"""Coordinated local developer agents for ORCA engineering tasks.

These are role-specialized workers backed by the same local Ollama model.
Independent analysis tasks run concurrently; integration is performed by the
coordinator after all workers return. They do not have shell or GitHub write
access and cannot modify the repository autonomously.
"""
import asyncio
from app.local_llm import OllamaClient

DEVELOPER_AGENTS = {
    "atlas": {
        "name": "Atlas",
        "role": "Runtime Engineer",
        "focus": "Ollama integration, FastAPI, reliability, configuration and deployment",
        "prompt": "You are Atlas, ORCA's Runtime Engineer. Review the task for runtime design, API contracts, error handling, security and local-only operation. Return concrete implementation steps and risks. Never claim you changed files."
    },
    "echo": {
        "name": "Echo",
        "role": "Memory Engineer",
        "focus": "SQLite persistence, conversation context, retrieval and privacy",
        "prompt": "You are Echo, ORCA's Memory Engineer. Review the task for durable local storage, conversation continuity, memory retrieval, data migration and privacy. Return concrete implementation steps and risks. Never claim you changed files."
    },
    "nova": {
        "name": "Nova",
        "role": "Agent Orchestration Engineer",
        "focus": "Parallel task decomposition, shared contracts, coordination and observability",
        "prompt": "You are Nova, ORCA's Agent Orchestration Engineer. Decompose the task into independent workstreams, define dependencies and integration contracts, and identify race conditions or coordination risks. Return concrete implementation steps. Never claim you changed files."
    },
    "astra": {
        "name": "Astra",
        "role": "Voice and QA Engineer",
        "focus": "Local speech, user experience, test strategy and failure recovery",
        "prompt": "You are Astra, ORCA's Voice and QA Engineer. Review the task for offline speech options, accessibility, UX, test cases and graceful failure. Distinguish local capabilities from browser/cloud services. Never claim you changed files."
    },
}


class DeveloperTeam:
    def __init__(self, model: OllamaClient):
        self.model = model

    async def plan(self, task: str) -> dict:
        async def consult(agent_id: str, agent: dict):
            answer = await self.model.generate([
                {"role": "system", "content": agent["prompt"]},
                {"role": "user", "content": f"Engineering task:\n{task}\n\nShared team contract: local-first, no hosted AI APIs, Python/FastAPI backend, SQLite persistence. Provide a concise specialist review."},
            ], temperature=0.2)
            return {
                "id": agent_id,
                "name": agent["name"],
                "role": agent["role"],
                "focus": agent["focus"],
                "analysis": answer,
            }

        results = await asyncio.gather(
            *(consult(agent_id, agent) for agent_id, agent in DEVELOPER_AGENTS.items()),
            return_exceptions=True,
        )
        reports = []
        for agent_id, result in zip(DEVELOPER_AGENTS, results):
            if isinstance(result, Exception):
                agent = DEVELOPER_AGENTS[agent_id]
                reports.append({
                    "id": agent_id, "name": agent["name"], "role": agent["role"],
                    "focus": agent["focus"], "error": type(result).__name__,
                })
            else:
                reports.append(result)
        return {"task": task, "execution": "parallel", "reports": reports}
