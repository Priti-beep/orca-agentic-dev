"""Coordinated local developer agents for ORCA engineering tasks.

Specialists independently analyze the same task concurrently. A coordinator then
integrates their reports into one plan. These agents are local-model workers;
they do not have shell or GitHub write access.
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
        "role": "Text Experience and QA Engineer",
        "focus": "Text conversation UX, response quality, regression tests and failure recovery",
        "prompt": "You are Astra, ORCA's Text Experience and QA Engineer. Review the task for natural text conversation, response quality, context continuity, accessibility, regression tests and graceful failure. This project is text-only: do not propose voice, speech recognition, or speech synthesis unless the user explicitly changes scope. Never claim you changed files."
    },
}


class DeveloperTeam:
    def __init__(self, model: OllamaClient):
        self.model = model
        # Keep parallel inference bounded so modest laptops are not overwhelmed.
        self.semaphore = asyncio.Semaphore(2)

    async def plan(self, task: str) -> dict:
        async def consult(agent_id: str, agent: dict):
            async with self.semaphore:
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

        successful = [r for r in reports if "analysis" in r]
        coordination = "No specialist returned a report; retry after checking the local model."
        if successful:
            shared_reports = "\n\n".join(
                f"{r['name']} ({r['role']}):\n{r['analysis']}" for r in successful
            )
            async with self.semaphore:
                coordination = await self.model.generate([
                    {
                        "role": "system",
                        "content": "You are ORCA's engineering coordinator. Integrate specialist reports into one execution plan. Identify agreements, conflicts, dependencies, task owners, and a recommended sequence. Do not claim code has been changed."
                    },
                    {
                        "role": "user",
                        "content": f"Original task:\n{task}\n\nParallel specialist reports:\n{shared_reports}"
                    }
                ], temperature=0.2)

        return {
            "task": task,
            "execution": "parallel specialist analysis followed by coordinator synthesis",
            "reports": reports,
            "coordinator_summary": coordination,
        }

    async def plan_many(self, tasks: list[str]) -> dict:
        """Run several task boards concurrently with bounded local inference."""
        results = await asyncio.gather(*(self.plan(task) for task in tasks), return_exceptions=True)
        boards = []
        for task, result in zip(tasks, results):
            if isinstance(result, Exception):
                boards.append({"task": task, "error": type(result).__name__})
            else:
                boards.append(result)
        return {
            "execution": "parallel task boards; bounded specialist inference; coordinator synthesis per task",
            "task_count": len(tasks),
            "boards": boards,
        }
