<div align="center">

# 🎯 AI Job Hunter Agent

### Discover relevant roles. Score the fit. Receive a polished Excel shortlist.

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![UiPath](https://img.shields.io/badge/UiPath-Coded%20Agent-FA4616?logo=uipath&logoColor=white)](https://www.uipath.com/)
[![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-1C3C3C)](https://langchain-ai.github.io/langgraph/)
[![License](https://img.shields.io/badge/License-Add%20one-lightgrey)](#license)

</div>

> A UiPath coded agent that searches the web for job postings, evaluates them against a candidate profile, removes duplicates, and exports an application-ready workbook.

## What it does

```text
Search criteria → Firecrawl discovery → AI job analysis → URL deduplication → Excel export → optional email
```

| Capability | Details |
| --- | --- |
| 🔎 Targeted discovery | Searches using roles, locations, and work modes. |
| 🧠 Profile-aware scoring | Uses the UiPath LLM Gateway to assess skills, experience, and job fit. |
| 🔗 Better links | Tries to resolve direct posting URLs and skips unresolved listing pages. |
| 📊 Ready-to-use output | Produces a formatted Excel workbook with filters, frozen headers, and fit scores. |
| ✉️ Optional delivery | Sends the workbook and a concise HTML summary through an AgentHub MCP mail server. |
| 🧪 Demo mode | Runs end-to-end without Firecrawl or UiPath credentials. |

## Architecture

```mermaid
flowchart LR
    A[Search criteria] --> B[Firecrawl]
    B --> C[LangGraph]
    C --> D[UiPath LLM Gateway]
    D --> E[Deduplicate by Apply URL]
    E --> F[Formatted Excel workbook]
    F -. optional .-> G[AgentHub MCP email]
```

## Quick start

### 1. Prerequisites

- Python 3.11–3.13
- [UiPath CLI](https://docs.uipath.com/automation-cloud/automation-cloud/latest/cli) and a UiPath account
- A Firecrawl API key for live searches

### 2. Install and configure

```powershell
git clone https://github.com/AJYoutube007/JobHunter_Agent.git
cd JobHunter_Agent

uv sync
Copy-Item .env.example .env
uip login
```

Edit `.env` and set at least:

```dotenv
FIRECRAWL_API_KEY=your_firecrawl_key
UIPATH_MODEL=gpt-4o-mini-2024-07-18
```

> Keep `.env` private. It is already excluded from Git.

### 3. Try it in demo mode

No credentials are required for this first run:

```powershell
.venv\Scripts\uipath.exe run agent '{"keywords":["Senior UiPath Developer"],"locations":["Bengaluru"],"work_modes":["remote","hybrid"],"profile":{"skills":["UiPath","Python","LangGraph"],"years_experience":6},"demo_mode":true}'
```

The workbook is written to `output/job_hunter_results.xlsx` by default.

## Run a live search

Use the provided [`input.json`](input.json) as a starting point, then run:

```powershell
.venv\Scripts\uipath.exe run agent -f input.json
```

Useful input fields:

| Field | Purpose |
| --- | --- |
| `keywords` | One or more target roles; required. |
| `locations` | Preferred cities or regions. |
| `work_modes` | Any combination of `remote`, `hybrid`, and `onsite`. |
| `profile.skills` | Skills used in the fit assessment. |
| `profile.years_experience` | Years of experience. |
| `max_results` | Number of postings to evaluate, from 1 to 50. |
| `output_filename` | Name for the generated workbook. |
| `send_email` | Enables optional MCP email delivery. |

## Optional email delivery

Set `send_email` to `true` and add recipients in the input. Then configure one of these in `.env`:

```dotenv
# Recommended: paste the AgentHub MCP endpoint.
UIPATH_MCP_SERVER_URL=https://cloud.uipath.com/<organization>/<tenant>/agenthub_/mcp/<folder-key>/<server-slug>
```

Alternatively, specify `UIPATH_MCP_SERVER_NAME`, `UIPATH_MCP_FOLDER_KEY`, and `UIPATH_MCP_FOLDER_PATH`. The agent discovers the available email tool at runtime and attaches the generated workbook when supported.

## Output workbook

The `Jobs` sheet includes date, role, company, location, remote status, salary, skills, experience, match score, apply URL, summary, status, and notes. It uses filters, a frozen header row, and auto-sized columns to make review practical.

## Project structure

```text
job_hunter/
├── workflow.py         # LangGraph nodes and orchestration
├── firecrawl_tools.py  # Search, scrape, and URL resolution
├── models.py           # Typed input, output, and job contracts
├── excel_utils.py      # Formatted workbook export
└── config.py           # Environment-based settings
evaluations/            # Smoke evaluation set and evaluator
input.json              # Example live-run input
```

## Responsible use

Only search and scrape sources you are authorized to access. Respect job boards’ terms of service and robots policies. Review every `Status`, `Notes`, and `Apply URL` before applying—the agent finds and organizes opportunities; it never submits applications on your behalf.

## License

No license has been specified yet. Add a `LICENSE` file before distributing or accepting external contributions.
