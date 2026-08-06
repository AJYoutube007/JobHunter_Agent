"""Prompts are isolated to make production tuning auditable."""

from .models import CandidateProfile


def job_analysis_prompt(document: str, url: str, profile: CandidateProfile) -> str:
    return f"""You are an exacting job-posting analyst. Extract only facts supported by the posting,
then assess fit for the candidate. Do not invent salary, dates, skills, or remote status.

Candidate profile:
- Skills: {', '.join(profile.skills) or 'not provided'}
- Years of experience: {profile.years_experience if profile.years_experience is not None else 'not provided'}
- Summary: {profile.summary or 'not provided'}

Apply URL (use this exact URL if the posting does not provide a better application URL): {url}

Posting:
{document[:24000]}

Return the requested structured fields. Match score is 0-100. Explain the score concisely and
identify missing critical requirements in notes. Set status to New."""
