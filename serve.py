#!/usr/bin/env python3
"""Official WebSocket serve protocol v1 entrypoint for Praxis-PLE Harness.

Starts a WebSocket server on `0.0.0.0:$PORT` via `taskbridge.run(solve)` and
runs `PraxisHarness` inside each isolated PLE task container session.
"""

from __future__ import annotations

import os
import sys

import taskbridge
from src.agent import PraxisHarness


async def solve(session: taskbridge.Session) -> str:
    """Solves a single PLE engineering task session."""
    model_name = os.environ.get("MODEL_NAME", "unset")
    print(
        f"[praxis-ple] starting task: workdir={session.workdir} "
        f"model={model_name} mcp_servers={len(session.mcp_servers)}",
        file=sys.stderr,
    )
    harness = PraxisHarness(session=session, mcp_client_cls=taskbridge.MCPClient)
    return await harness.run()


if __name__ == "__main__":
    taskbridge.run(solve)
