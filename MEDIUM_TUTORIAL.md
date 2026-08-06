# I Built a UiPath Job Hunter Agent That Finds Jobs, Scores Them, Creates Excel Reports, and Emails Them

Searching several job boards, comparing postings with a candidate profile, and then turning the result into a usable report is repetitive work. This tutorial walks through the UiPath coded agent we built to automate that loop.

The finished agent accepts a job-search request, finds and scrapes relevant postings, uses an LLM to structure and score each role, writes the results to Excel, and can email the workbook through a UiPath AgentHub MCP server.

## What we built

The project is a Python LangGraph agent with this workflow:

```text
Input
  → discover_jobs
  → analyze_jobs
  → export_results
  → send_email (optional)
  → Output
```

Each node has one responsibility:

1. `discover_jobs` searches job postings with Firecrawl and collects page content.
2. `analyze_jobs` uses the UiPath LLM Gateway to extract normalized job data and assess fit against a candidate profile.
3. `export_results` creates a formatted Excel workbook.
4. `send_email` uploads the workbook as an Orchestrator attachment and sends it with an MCP mail tool.

The benefit of this design is that the expensive or unreliable pieces are isolated. A failed page scrape should not break Excel generation, and email is optional rather than a dependency for the rest of the run.

## Prerequisites

You need:

- Python 3.11–3.13
- UiPath CLI and an authenticated UiPath Automation Cloud account
- A Firecrawl API key for live search
- A UiPath AgentHub MCP mail server if you want email delivery

The project uses LangGraph, Firecrawl, OpenPyXL, and the UiPath LangChain integration:

```toml
[project]
dependencies = [
  "firecrawl-py>=4.0,<5.0",
  "langgraph>=1.1.8",
  "openpyxl>=3.1,<4.0",
  "uipath-langchain[bedrock,vertex]>=0.15,<0.16"
]
```

Install the dependencies and initialize the UiPath project:

```powershell
uv sync
uipath init
uip login
```

`uipath init` generates the agent metadata, entry point schema, and graph diagram needed to package the coded agent.

## Define a clear input contract

The input is a Pydantic model. This is important because it gives both local runs and UiPath a predictable schema.

```python
class CandidateProfile(BaseModel):
    skills: list[str] = Field(default_factory=list)
    years_experience: float | None = Field(default=None, ge=0)
    summary: str = ""


class JobHunterInput(BaseModel):
    keywords: list[str] = Field(min_length=1)
    locations: list[str] = Field(default_factory=list)
    work_modes: list[Literal["remote", "hybrid", "onsite"]] = Field(
        default_factory=lambda: ["remote", "hybrid"]
    )
    profile: CandidateProfile = Field(default_factory=CandidateProfile)
    max_results: int = Field(default=10, ge=1, le=50)
    send_email: bool = False
    email_to: list[str] = Field(default_factory=list)
```

Only `keywords` is required. Candidate skills are intentionally optional: the agent can still collect and structure job postings without them, but fit scoring becomes more useful when a profile is supplied.

Example request:

```json
{
  "keywords": ["Senior UiPath Developer"],
  "locations": ["Bengaluru"],
  "work_modes": ["remote", "hybrid"],
  "profile": {
    "skills": ["UiPath", "Python", "LangGraph"],
    "years_experience": 6
  },
  "max_results": 10,
  "send_email": true,
  "email_to": ["you@example.com"]
}
```

## Search and scrape responsibly

The discovery node builds a query for each keyword and uses Firecrawl to return Markdown from the page. It deduplicates records by canonical URL and makes a second scrape call only if the search result does not already include page content.

```python
def build_queries(keywords, locations, work_modes):
    place = " OR ".join(locations) if locations else ""
    mode = " OR ".join(work_modes)
    return [f'("{keyword}") jobs {place} ({mode})' for keyword in keywords]
```

The agent also avoids treating search/listing pages as final application links. If an LLM result still points to a listing page, it attempts a focused resolution search using the job title and company. If it cannot find a direct posting, it skips that result instead of putting a misleading Apply link into the report.

Use this pattern only on sites you are authorized to access, and respect their terms and robots policies. This agent discovers and summarizes jobs; it never applies on a candidate’s behalf.

## Turn raw postings into structured job data

LLMs are most useful here when their output is constrained. Instead of asking for a free-form summary, the agent calls the UiPath LLM Gateway with a Pydantic output model containing fields such as title, company, salary, required skills, application URL, match score, and explanation.

```python
llm = UiPathAzureChatOpenAI(
    model=get_settings().uipath_model,
    temperature=0,
    max_tokens=2500,
)
extractor = llm.with_structured_output(JobAnalysis)
```

Using `temperature=0` makes the extraction more consistent. The prompt also instructs the model not to invent salary, dates, skills, or remote status. This matters because job postings frequently omit those details.

## Export a workbook people can use

The export node writes a native `.xlsx` file with OpenPyXL. It includes filters, frozen headers, readable column widths, and a deduplication step based on the Apply URL.

The workbook contains practical columns such as:

- Job Title and Company
- Location and remote status
- Required skills and experience
- Match Score
- Apply URL
- Summary, status, and notes

This keeps the final output useful even when email delivery is disabled.

## Make the MCP mail server portable

The first version used a tenant-specific MCP server and folder in code. That works for one developer but prevents anyone else from using the project cleanly.

We moved the MCP configuration to `.env`. The simplest option is the full AgentHub endpoint:

```text
UIPATH_MCP_SERVER_URL=https://cloud.uipath.com/<organization>/<tenant>/agenthub_/mcp/<folder-key>/<server-slug>
```

Alternatively, users can provide the individual values:

```text
UIPATH_MCP_SERVER_NAME=sendmail
UIPATH_MCP_FOLDER_KEY=<folder-key>
UIPATH_MCP_FOLDER_PATH=Shared
```

The code parses the endpoint to determine the folder key and server slug, then opens the MCP tools dynamically. That avoids embedding a specific organization, tenant, or mail server in Python.

The mail node checks the discovered tool schema before sending arguments. This was important because the RPA workflow expects a required input named `In_Receipant`—including its existing spelling. The agent recognizes both `In_Receipant` and a corrected future spelling, `In_Recipient`.

## Send the workbook as an attachment

MCP mail tools accept an Orchestrator attachment reference, not a local file path. The agent first uploads the Excel file using the UiPath Python SDK, then passes the returned attachment ID to the mail tool.

```python
attachment_id = await UiPath().attachments.upload_async(
    name=path.name,
    source_path=str(path),
    folder_key=folder_key,
    folder_path=None if folder_key else folder_path,
)

attachment = {
    "ID": str(attachment_id),
    "FullName": path.name,
    "MimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
```

Using the same folder configuration for the upload and MCP session prevents a common failure mode: the mail workflow receives an attachment ID it cannot access.

## Configure secrets safely

Create a local `.env` from `.env.example`:

```text
FIRECRAWL_API_KEY=<your-key>
UIPATH_MODEL=gpt-4o-mini-2024-07-18
UIPATH_MCP_SERVER_URL=https://cloud.uipath.com/<organization>/<tenant>/agenthub_/mcp/<folder-key>/<server-slug>
```

Never commit `.env`, UiPath auth files, input files containing personal data, or generated local runtime artifacts. Keep them out of source control and rotate credentials if they are exposed.

## Test before searching live

The agent supports `demo_mode`. It creates a sample job, exports the workbook, and can exercise the MCP email path without calling Firecrawl or the LLM.

```json
{
  "keywords": ["UiPath Developer"],
  "demo_mode": true,
  "send_email": true,
  "email_to": ["you@example.com"],
  "output_filename": "mcp-config-test.xlsx"
}
```

Run it locally:

```powershell
.venv\Scripts\uipath.exe run agent -f input.json
```

In our test, the agent successfully discovered the configured mail MCP tool, uploaded the workbook attachment, invoked the RPA mail workflow, and returned `email_sent: true`.

## Publish to UiPath

Every publish needs a new package version. Update the patch version in `pyproject.toml`, lock dependencies, and publish to the tenant feed:

```powershell
uv lock --check
uipath deploy --tenant
```

For this build, we published version `0.0.9` after validating the lockfile and the end-to-end demo email flow.

## Where to take it next

This agent is a strong foundation, but a few upgrades would make it even more useful:

- Store candidate profiles in a governed data source rather than request input.
- Add scheduled runs for daily or weekly job digests.
- Add source allowlists per geography or industry.
- Add Action Center approval before emails are sent.
- Add evaluation cases for URL quality, extraction completeness, and fit-score consistency.

The key lesson is architectural: let the agent reason over unstructured job content, but keep the surrounding operations deterministic. Typed inputs, structured LLM outputs, Excel generation, attachment upload, and MCP tool invocation make the overall automation easier to test, govern, and reuse.
