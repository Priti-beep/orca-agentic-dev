import os, base64, json
from dotenv import load_dotenv

load_dotenv()
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field
from openai import AsyncOpenAI

from app.agents import AGENTS, get_agent

app = FastAPI(title="ORCA Founder Voice Team")

allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "ORCA_ALLOWED_ORIGINS",
        "https://priti-beep.github.io,http://localhost:8000,http://127.0.0.1:8000,http://localhost:5173",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)
client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY")) if os.getenv("OPENAI_API_KEY") else None


class AgentRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    context: str = Field(
        default="ORCA companion. Live repository/deployment status is not connected unless verified.",
        max_length=12000,
    )


async def generate_turn(agent_id: str, message: str, context: str):
    if client is None:
        raise HTTPException(503, "Configure OPENAI_API_KEY in the environment.")

    agent = get_agent(agent_id)
    try:
        completion = await client.chat.completions.create(
            model=os.getenv("ORCA_CHAT_MODEL", "gpt-4.1-mini"),
            messages=[
                {"role": "system", "content": agent.prompt},
                {
                    "role": "user",
                    "content": f"Project and meeting context:\n{context}\n\nYour task for this turn:\n{message}",
                },
            ],
            max_tokens=650,
            temperature=0.35,
        )
        response_text = completion.choices[0].message.content or "I have no update yet."

        # Speech is best-effort: a TTS outage must not remove an agent from the meeting.
        audio_base64 = ""
        audio_error = None
        try:
            speech = await client.audio.speech.create(
                model=os.getenv("ORCA_TTS_MODEL", "gpt-4o-mini-tts"),
                voice=agent.voice,
                input=response_text[:4000],
                instructions=agent.style + " Speak naturally. This is AI-generated speech.",
                response_format="mp3",
            )
            audio_bytes = await speech.aread()
            audio_base64 = base64.b64encode(audio_bytes).decode("ascii")
        except Exception as speech_exc:
            audio_error = type(speech_exc).__name__

        return {
            "agent": agent.id,
            "name": agent.name,
            "role": agent.role,
            "voice": agent.voice,
            "text": response_text,
            "audio_base64": audio_base64,
            "audio_error": audio_error,
            "ai_generated": True,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, "LLM or speech failed: " + type(exc).__name__) from exc


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "ORCA Founder Voice Team",
        "openai_configured": client is not None,
        "agent_count": len(AGENTS),
    }


@app.get("/api/agents")
def agents():
    return {
        "disclosure": "AI-generated speech",
        "agents": [
            {"id": a.id, "name": a.name, "title": a.title, "role": a.role, "voice": a.voice}
            for a in AGENTS.values()
        ],
    }


@app.post("/api/agent/{agent_id}/respond")
async def respond(agent_id: str, request: AgentRequest):
    return await generate_turn(agent_id, request.message, request.context)


STANDUP_AGENDA = [
    ("miles", "Open the founder stand-up, welcome everyone, and state the agenda."),
    ("atlas", "Give the engineering update, next technical step, and blockers. Do not invent repository or deployment status. React to previous speakers where useful."),
    ("astra", "Give the product and strategy update, priorities, trade-offs, and one founder decision. Build on the previous discussion."),
    ("nova", "Provide research, evidence, options, risks, and uncertainties. Address points raised by the other agents."),
    ("miles", "Summarize the discussion, decisions, owners, action items, unresolved blockers, and acceptance criteria. Do not invent agreement."),
]


async def standup_turns(request: AgentRequest) -> AsyncIterator[dict]:
    meeting_context = request.context
    for agent_id, prompt in STANDUP_AGENDA:
        turn = await generate_turn(agent_id, prompt, meeting_context)
        yield turn
        # The next agent receives the actual previous contributions, not just the original prompt.
        meeting_context += (
            f"\n\n{turn['name']} ({turn['role']}) said:\n{turn['text']}"
        )


@app.post("/api/standup/stream")
async def standup_stream(request: AgentRequest):
    async def events():
        yield json.dumps({"type": "meeting_started", "host": "Miles"}) + "\n"
        try:
            async for turn in standup_turns(request):
                yield json.dumps({"type": "agent_turn", "turn": turn}) + "\n"
            yield json.dumps({"type": "meeting_completed"}) + "\n"
        except Exception as exc:
            detail = exc.detail if isinstance(exc, HTTPException) else type(exc).__name__
            yield json.dumps({"type": "meeting_error", "message": str(detail)}) + "\n"

    return StreamingResponse(
        events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


@app.post("/api/standup")
async def standup(request: AgentRequest):
    turns = []
    async for turn in standup_turns(request):
        turns.append(turn)
    return {"host": "Miles", "turns": turns, "sequential": True, "ai_generated": True}


@app.get("/", response_class=HTMLResponse)
def home():
    return Path(__file__).with_name("index.html").read_text(encoding="utf-8")
