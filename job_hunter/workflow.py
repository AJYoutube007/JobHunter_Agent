"""LangGraph orchestration for search, analysis, export, and email delivery."""

import html
import mimetypes
import os
from pathlib import Path
from typing import Any, TypedDict
from urllib.parse import unquote, urlparse
from langgraph.graph import START, END, StateGraph
from uipath_langchain.chat.models import UiPathAzureChatOpenAI
from .config import get_settings
from .excel_utils import export_jobs
from .firecrawl_tools import resolve_job_url, search_and_scrape, is_listing_url
from .models import JobAnalysis, JobHunterInput, JobHunterOutput
from .prompts import job_analysis_prompt


class JobHunterState(TypedDict, total=False):
    keywords: list[str]; locations: list[str]; work_modes: list[str]; experience_level: str
    profile: dict[str, Any]; max_results: int; output_filename: str; demo_mode: bool
    send_email: bool; email_to: list[str]; email_cc: list[str]; email_subject: str
    documents: list[dict[str, str]]; jobs: list[dict[str, Any]]; warnings: list[str]
    workbook_path: str; jobs_found: int; jobs_exported: int; results: list[dict[str, Any]]
    email_sent: bool; email_status: str


def _demo_job(state: JobHunterState) -> JobAnalysis:
    keyword = state["keywords"][0]
    return JobAnalysis(job_title=keyword, company="Demo Company", location=(state.get("locations") or ["Remote"])[0],
        remote_status="Remote", required_skills=state.get("profile", {}).get("skills", []), experience=state.get("experience_level") or "Not specified",
        apply_url="https://example.com/jobs/demo", summary="Demo record: configure FIRECRAWL_API_KEY and UiPath login for live results.",
        match_score=75, match_explanation="Demo mode uses candidate skills as a placeholder.", notes="Not a live job posting.")


async def discover_jobs(state: JobHunterState) -> dict[str, Any]:
    if state.get("demo_mode"):
        return {"documents": [], "jobs_found": 1, "warnings": ["Demo mode: no live Firecrawl request was made."]}
    try:
        documents = search_and_scrape(
            state["keywords"],
            state.get("locations", []),
            state.get("work_modes", []),
            state["max_results"],
        )
        return {"documents": documents, "jobs_found": len(documents), "warnings": []}
    except Exception as exc:
        raise RuntimeError(f"Job discovery failed: {exc}") from exc


async def analyze_jobs(state: JobHunterState) -> dict[str, Any]:
    if state.get("demo_mode"):
        return {"jobs": [_demo_job(state).model_dump()]}
    llm = UiPathAzureChatOpenAI(model=get_settings().uipath_model, temperature=0, max_tokens=2500, timeout=60, max_retries=2)
    extractor = llm.with_structured_output(JobAnalysis)
    jobs: list[dict[str, Any]] = []
    warnings = list(state.get("warnings", []))
    from .models import CandidateProfile
    profile = CandidateProfile.model_validate(state.get("profile", {}))
    for item in state.get("documents", []):
        try:
            result = await extractor.ainvoke(job_analysis_prompt(item.get("markdown", ""), item["url"], profile))
            job = JobAnalysis.model_validate(result)
            apply_url = job.apply_url or item["url"]
            if apply_url and is_listing_url(apply_url):
                apply_url = resolve_job_url(job.job_title, job.company, apply_url)
            if apply_url and is_listing_url(apply_url):
                warnings.append(
                    f"Skipped listing-only result for {job.job_title} at {job.company}: could not resolve a direct posting URL."
                )
                continue
            jobs.append(job.model_copy(update={"apply_url": apply_url}).model_dump())
        except Exception as exc:
            warnings.append(f"Analysis failed for {item.get('url', 'unknown URL')}: {exc}")
    return {"jobs": jobs, "warnings": warnings}


async def export_results(state: JobHunterState) -> dict[str, Any]:
    settings = get_settings()
    jobs = [JobAnalysis.model_validate(item) for item in state.get("jobs", [])]
    path, count = export_jobs(jobs, settings.output_dir / state.get("output_filename", "job_hunter_results.xlsx"))
    return {"workbook_path": str(path.resolve()), "jobs_found": state.get("jobs_found", len(jobs)), "jobs_exported": count,
            "results": [job.model_dump() for job in jobs], "warnings": state.get("warnings", [])}


def _score_color(score: int) -> str:
    if score >= 80:
        return "#16a34a"
    if score >= 60:
        return "#d97706"
    return "#dc2626"


def _email_html(jobs: list[JobAnalysis], jobs_found: int, warnings: list[str]) -> str:
    """Create a compact, Outlook-friendly HTML summary for the workbook."""
    rows = []
    for job in jobs:
        score = max(0, min(100, job.match_score))
        apply_link = (
            f'<a href="{html.escape(job.apply_url, quote=True)}" '
            'style="color:#2563eb;font-weight:600">Apply</a>'
            if job.apply_url else "Unavailable"
        )
        rows.append(
            f'<tr><td>{html.escape(job.job_title)}</td>'
            f'<td>{html.escape(job.company)}</td>'
            f'<td>{html.escape(job.location)}</td>'
            f'<td><span style="background:{_score_color(score)};color:white;'
            f'padding:4px 9px;border-radius:999px;font-weight:700">{score}%</span></td>'
            f'<td>{apply_link}</td></tr>'
        )
    warning_html = "".join(f"<li>{html.escape(item)}</li>" for item in warnings)
    warnings_block = f'<div style="margin-top:18px"><b>Warnings</b><ul>{warning_html}</ul></div>' if warning_html else ""
    return f'''<!doctype html><html><body style="margin:0;background:#f3f6fa;font-family:Arial,sans-serif;color:#172033">
<div style="max-width:900px;margin:24px auto;background:white;border-radius:14px;overflow:hidden;box-shadow:0 4px 18px #17203318">
<div style="background:linear-gradient(135deg,#173f5f,#2563eb);padding:28px;color:white"><h1 style="margin:0 0 8px">Job Hunter Results</h1><div>Your personalized job matches are ready.</div></div>
<div style="padding:24px"><div style="display:flex;gap:12px;flex-wrap:wrap;margin-bottom:22px">
<div style="background:#eff6ff;border-radius:10px;padding:14px 20px"><div style="font-size:12px;color:#64748b">JOBS FOUND</div><strong style="font-size:25px">{jobs_found}</strong></div>
<div style="background:#ecfdf5;border-radius:10px;padding:14px 20px"><div style="font-size:12px;color:#64748b">EXPORTED</div><strong style="font-size:25px">{len(jobs)}</strong></div>
<div style="background:#fff7ed;border-radius:10px;padding:14px 20px"><div style="font-size:12px;color:#64748b">TOP MATCH</div><strong style="font-size:25px">{max((job.match_score for job in jobs), default=0)}%</strong></div></div>
<table style="width:100%;border-collapse:collapse;font-size:14px"><thead><tr style="background:#e8eef7;text-align:left"><th style="padding:12px">Role</th><th style="padding:12px">Company</th><th style="padding:12px">Location</th><th style="padding:12px">Match</th><th style="padding:12px">Link</th></tr></thead>
<tbody>{''.join(rows) or '<tr><td colspan="5" style="padding:18px">No matching jobs were found.</td></tr>'}</tbody></table>{warnings_block}
<p style="margin-top:24px;color:#64748b;font-size:12px">The complete details are included in the attached Excel workbook.</p></div></div></body></html>'''


def _schema_properties(tool: Any) -> dict[str, Any]:
    schema = getattr(tool, "args_schema", None)
    if isinstance(schema, dict):
        return schema.get("properties", {})
    if hasattr(schema, "model_json_schema"):
        return schema.model_json_schema().get("properties", {})
    return getattr(schema, "schema", lambda: {})().get("properties", {}) if schema else {}


def _key(properties: dict[str, Any], *names: str) -> str | None:
    normalized = {"".join(ch for ch in name.lower() if ch.isalnum()): name for name in properties}
    for name in names:
        if "".join(ch for ch in name.lower() if ch.isalnum()) in normalized:
            return normalized["".join(ch for ch in name.lower() if ch.isalnum())]
    return None


def _mcp_resource_settings() -> tuple[str, str | None, str]:
    """Resolve a portable AgentHub MCP resource from .env configuration."""
    settings = get_settings()
    server_name = settings.uipath_mcp_server_name.strip()
    folder_key = settings.uipath_mcp_folder_key.strip() or None
    folder_path = settings.uipath_mcp_folder_path.strip()
    endpoint = settings.uipath_mcp_server_url.strip()

    if endpoint:
        parts = [unquote(part) for part in urlparse(endpoint).path.split("/") if part]
        try:
            mcp_index = parts.index("mcp")
            endpoint_folder_key = parts[mcp_index + 1]
            endpoint_server_name = parts[mcp_index + 2]
        except (ValueError, IndexError) as exc:
            raise ValueError(
                "UIPATH_MCP_SERVER_URL must be an AgentHub endpoint ending with "
                "/mcp/<folder-key>/<server-slug>."
            ) from exc
        folder_key = folder_key or endpoint_folder_key
        server_name = server_name or endpoint_server_name

    if not server_name:
        raise ValueError("Set UIPATH_MCP_SERVER_URL or UIPATH_MCP_SERVER_NAME in .env.")
    if not folder_key and not folder_path:
        raise ValueError(
            "Set UIPATH_MCP_SERVER_URL, UIPATH_MCP_FOLDER_KEY, or UIPATH_MCP_FOLDER_PATH in .env."
        )
    return server_name, folder_key, folder_path or "Shared"


async def _upload_job_attachment(
    workbook_path: str, folder_key: str | None, folder_path: str
) -> dict[str, str]:
    """Upload the workbook and return the JobAttachment reference expected by MCP."""
    from uipath.platform import UiPath

    path = Path(workbook_path)
    attachment_id = await UiPath().attachments.upload_async(
        name=path.name,
        source_path=str(path),
        folder_key=folder_key,
        folder_path=None if folder_key else folder_path,
    )
    return {
        "ID": str(attachment_id),
        "FullName": path.name,
        "MimeType": mimetypes.guess_type(path.name)[0]
        or "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }


async def _send_email_via_mcp(state: JobHunterState, jobs: list[JobAnalysis]) -> tuple[bool, str]:
    """Call the registered UiPath AgentHub MCP mail server."""
    if not state.get("send_email"):
        return False, "Not requested"
    recipients = state.get("email_to", [])
    if not recipients:
        return False, "Email requested but email_to is empty"

    from uipath.agent.models.agent import AgentMcpResourceConfig, DynamicToolsConfig, ToolsConfiguration
    from uipath_langchain.agent.tools import open_mcp_tools

    server_name, mcp_folder_key, mcp_folder_path = _mcp_resource_settings()
    if mcp_folder_key:
        os.environ["UIPATH_FOLDER_KEY"] = mcp_folder_key
        os.environ.pop("UIPATH_FOLDER_PATH", None)
    else:
        os.environ["UIPATH_FOLDER_PATH"] = mcp_folder_path
    config = AgentMcpResourceConfig(
        name=server_name,
        description="Job Hunter email delivery MCP server",
        folder_path=mcp_folder_path,
        slug=server_name,
        available_tools=[],
        tools_configuration=ToolsConfiguration(discovery_mode=DynamicToolsConfig(allow_all=True)),
    )
    async with open_mcp_tools([config]) as tools:
        if not tools:
            return False, "The sendmail MCP server exposed no tools"
        mail_tool = next((tool for tool in tools if "mail" in tool.name.lower() or "email" in tool.name.lower()), tools[0])
        properties = _schema_properties(mail_tool)
        args: dict[str, Any] = {}
        # The published RPA process exposes its required recipient argument as
        # ``In_Receipant`` (the spelling is part of the process contract).
        # Include both spellings here so the agent also works if the process is
        # later corrected to ``In_Recipient``.
        to_key = _key(
            properties,
            "to",
            "recipients",
            "emailTo",
            "email",
            "In_Receipant",
            "In_Recipient",
        ) or "In_Receipant"
        subject_key = _key(properties, "subject", "emailSubject", "In_Subject") or "In_Subject"
        body_key = _key(properties, "body", "htmlBody", "message", "content", "In_Body") or "In_Body"
        cc_key = _key(properties, "cc", "emailCc", "copyTo")
        attachment_key = _key(
            properties,
            "attachments",
            "attachment",
            "files",
            "Attachement",
        )
        args[to_key] = recipients if properties.get(to_key, {}).get("type") == "array" else ";".join(recipients)
        if subject_key: args[subject_key] = state.get("email_subject", "Job Hunter Results")
        if body_key: args[body_key] = _email_html(jobs, state.get("jobs_found", len(jobs)), state.get("warnings", []))
        if cc_key and state.get("email_cc"): args[cc_key] = state["email_cc"] if properties[cc_key].get("type") == "array" else ";".join(state["email_cc"])
        if attachment_key:
            attachment = await _upload_job_attachment(
                state["workbook_path"], mcp_folder_key, mcp_folder_path
            )
            args[attachment_key] = attachment if properties[attachment_key].get("type") != "array" else [attachment]
        result = await mail_tool.ainvoke(args)
        return True, f"Email sent using MCP tool '{mail_tool.name}': {result}"


async def send_email(state: JobHunterState) -> dict[str, Any]:
    jobs = [JobAnalysis.model_validate(item) for item in state.get("jobs", [])]
    try:
        sent, status = await _send_email_via_mcp(state, jobs)
        return {"email_sent": sent, "email_status": status}
    except Exception as exc:
        return {"email_sent": False, "email_status": f"Email failed: {exc}", "warnings": [*state.get("warnings", []), f"Email failed: {exc}"]}


builder = StateGraph(JobHunterState, input_schema=JobHunterInput, output_schema=JobHunterOutput)
builder.add_node("discover_jobs", discover_jobs)
builder.add_node("analyze_jobs", analyze_jobs)
builder.add_node("export_results", export_results)
builder.add_node("send_email", send_email)
builder.add_edge(START, "discover_jobs")
builder.add_edge("discover_jobs", "analyze_jobs")
builder.add_edge("analyze_jobs", "export_results")
builder.add_edge("export_results", "send_email")
builder.add_edge("send_email", END)
graph = builder.compile()
