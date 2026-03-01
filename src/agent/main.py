"""
Entry point to run the PQA Agent API server.
Chạy bằng uv: uv run pqa-agent  hoặc  uv run python -m agent.main
"""
import os
import uvicorn

from agent.config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "agent.api.server:app",
        host=os.getenv("API_HOST", settings.api_host),
        port=int(os.getenv("API_PORT", str(settings.api_port))),
        reload=os.getenv("RELOAD", "false").lower() == "true",
    )


if __name__ == "__main__":
    main()
