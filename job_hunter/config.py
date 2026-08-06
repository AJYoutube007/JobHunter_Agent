"""Runtime configuration loaded from environment variables."""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    firecrawl_api_key: str = ""
    uipath_model: str = "gpt-4o-mini-2024-07-18"
    output_dir: Path = PROJECT_ROOT / "output"
    firecrawl_limit: int = 10
    request_timeout_seconds: int = 60
    # Configure an AgentHub MCP resource either with its full endpoint or with
    # the individual server and folder values below.
    uipath_mcp_server_url: str = ""
    uipath_mcp_server_name: str = ""
    uipath_mcp_folder_key: str = ""
    uipath_mcp_folder_path: str = ""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        extra="ignore",
    )


def get_settings() -> Settings:
    return Settings()
