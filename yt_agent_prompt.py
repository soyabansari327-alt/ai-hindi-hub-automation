
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTEXT_FILE = ROOT / "output" / "yt_agent_context.json"


def get_agent_instructions(role):
    if not CONTEXT_FILE.is_file():
        raise FileNotFoundError(
            "YT Agent context missing. "
            "Run yt_agent_orchestrator.py first."
        )

    data = json.loads(
        CONTEXT_FILE.read_text(encoding="utf-8")
    )

    if data.get("status") != "loaded":
        raise RuntimeError("YT Agent skills are not loaded.")

    roles = data.get("roles", {})
    instructions = roles.get(role, "")

    if not isinstance(instructions, str) or not instructions.strip():
        raise RuntimeError(
            f"No Agent instructions found for role: {role}"
        )

    print(
        f"YT Agent role active: {role}",
        flush=True
    )

    return instructions.strip()
