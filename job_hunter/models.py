"""Stable typed contracts for the graph, LLM, and workbook."""

from datetime import date
from typing import Literal
from pydantic import BaseModel, Field


class CandidateProfile(BaseModel):
    skills: list[str] = Field(default_factory=list)
    years_experience: float | None = Field(default=None, ge=0)
    summary: str = ""


class JobHunterInput(BaseModel):
    keywords: list[str] = Field(min_length=1, examples=[["Senior UiPath Developer"]])
    locations: list[str] = Field(default_factory=list)
    work_modes: list[Literal["remote", "hybrid", "onsite"]] = Field(default_factory=lambda: ["remote", "hybrid"])
    experience_level: str = ""
    profile: CandidateProfile = Field(default_factory=CandidateProfile)
    max_results: int = Field(default=10, ge=1, le=50)
    output_filename: str = "job_hunter_results.xlsx"
    demo_mode: bool = False
    send_email: bool = False
    email_to: list[str] = Field(default_factory=list)
    email_cc: list[str] = Field(default_factory=list)
    email_subject: str = "Job Hunter Results"


class JobAnalysis(BaseModel):
    job_title: str = "Unknown"
    company: str = "Unknown"
    location: str = "Not specified"
    remote_status: str = "Unknown"
    salary: str = "Not disclosed"
    required_skills: list[str] = Field(default_factory=list)
    experience: str = "Not specified"
    job_description: str = ""
    posting_date: str = "Not specified"
    apply_url: str = ""
    summary: str = ""
    match_score: int = Field(default=0, ge=0, le=100)
    match_explanation: str = ""
    status: str = "New"
    notes: str = ""


class JobHunterOutput(BaseModel):
    workbook_path: str
    jobs_found: int
    jobs_exported: int
    results: list[JobAnalysis] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    email_sent: bool = False
    email_status: str = "Not requested"
    completed_on: date = Field(default_factory=date.today)
