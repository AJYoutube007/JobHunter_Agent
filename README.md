# AI Job Hunter Agent

A UiPath coded LangGraph agent that discovers job postings with Firecrawl, uses the UiPath LangChain LLM Gateway for Pydantic-validated job analysis, removes duplicates by Apply URL, and exports a formatted Excel workbook.

## Configure

From `job_hunter_agent/`, copy `.env.example` to `.env`, set `FIRECRAWL_API_KEY`, then authenticate with `uip login`. The agent uses `UIPATH_MODEL` through the UiPath LLM Gateway; no separate model key is stored locally.

For mail delivery, configure the MCP resource in `.env`. The simplest option is to paste the AgentHub endpoint shown for the server:

```text
UIPATH_MCP_SERVER_URL=https://cloud.uipath.com/<organization>/<tenant>/agenthub_/mcp/<folder-key>/<server-slug>
```

Alternatively set `UIPATH_MCP_SERVER_NAME`, `UIPATH_MCP_FOLDER_KEY`, and `UIPATH_MCP_FOLDER_PATH`. This lets each user point the agent to their own AgentHub mail server without changing code.

Run `uipath init` from `job_hunter_agent/`, not from the workspace root, so the generated project files stay alongside the agent code.

## Local run

```powershell
.venv\Scripts\uipath.exe run agent '{"keywords":["Senior UiPath Developer"],"locations":["Bengaluru"],"work_modes":["remote","hybrid"],"profile":{"skills":["UiPath","Python","LangGraph"],"years_experience":6}}'
```

Use `"demo_mode": true` to exercise the whole workflow without Firecrawl or UiPath credentials. Live output is written under `output/`.

## Guardrails and operations

Only search/scrape sources you are authorized to access and honor each portal's terms and robots policy. Review `Status` and `Notes` before applying; the agent never submits applications. Configure an appropriate retention policy for generated workbooks.
