# import os
# import time
# from dotenv import load_dotenv
# from google.genai.errors import APIError
# from django.utils.html import strip_tags
# from google import genai
# from pydantic import BaseModel, Field
# from resume.models import About, Experience, Skill, JobOpportunity

# load_dotenv()


# class JobEvaluation(BaseModel):
#     match_score: int = Field(description="Compatibility score from 0 to 100")
#     ai_reasoning: str = Field(description="Concise 2-3 sentence explanation of fit and skill gaps")


# def _build_candidate_profile() -> str:
#     about = About.objects.first()
#     skills = Skill.objects.values_list("skill_name", flat=True)
#     experiences = Experience.objects.all()

#     bio_text = f"{about.name} - {about.headline}\n{about.bio}" if about else "Software Engineer"
#     skills_text = ", ".join(skills) if skills else "None listed"
#     exp_lines = [
#         f"- {exp.role} at {exp.company_name}: {exp.achievements}"
#         for exp in experiences
#     ]

#     return (
#         f"Candidate Profile:\n{bio_text}\n\n"
#         f"Skills: {skills_text}\n\n"
#         f"Experience:\n" + ("\n".join(exp_lines) if exp_lines else "None listed")
#     )


# def evaluate_unscored_jobs() -> int:
#     api_key = os.getenv("GEMINI_API_KEY")
#     if not api_key:
#         raise ValueError("GEMINI_API_KEY is missing from environment variables.")

#     client = genai.Client(api_key=api_key)
#     unscored_jobs = JobOpportunity.objects.filter(match_score__isnull=True)
#     if not unscored_jobs.exists():
#         return 0

#     candidate_profile = _build_candidate_profile()
#     evaluated_count = 0

#     for job in unscored_jobs:
#         clean_desc = strip_tags(job.description)[:4000]
#         prompt = (
#             "Evaluate how well this candidate matches the job opening. "
#             "Be realistic and strict about required tech stack and seniority.\n\n"
#             f"{candidate_profile}\n\n"
#             f"Job Title: {job.title}\n"
#             f"Company: {job.company}\n"
#             f"Job Description:\n{clean_desc}"
#         )

#         evaluation = None
#         for attempt in range(3):
#             try:
#                 response = client.models.generate_content(
#                     model="gemini-3.8-flash",
#                     contents=prompt,
#                     config={
#                         "response_mime_type": "application/json",
#                         "response_schema": JobEvaluation,
#                     },
#                 )
#                 evaluation = response.parsed
#                 break
#             except APIError as exc:
#                 if exc.code in (429, 503) and attempt < 2:
#                     wait_seconds = 5 * (2 ** attempt)
#                     print(f"Temporary API spike ({exc.code}) on '{job.title}'. Retrying in {wait_seconds}s...")
#                     time.sleep(wait_seconds)
#                 else:
#                     print(f"Skipping '{job.title}' after API error: {exc}")
#                     break

#         if evaluation is None:
#             continue

#         job.match_score = max(0, min(100, evaluation.match_score))
#         job.ai_reasoning = evaluation.ai_reasoning
#         job.save(update_fields=["match_score", "ai_reasoning"])

#         evaluated_count += 1
#         time.sleep(4)

import os
import time
from dotenv import load_dotenv
from django.utils.html import strip_tags
from google import genai
from google.genai.errors import APIError
from pydantic import BaseModel, Field
from resume.models import About, Experience, Skill, JobOpportunity

load_dotenv()


class JobEvaluationItem(BaseModel):
    job_id: int = Field(description="The exact database ID of the job being evaluated")
    match_score: int = Field(description="Compatibility score from 0 to 100")
    ai_reasoning: str = Field(description="Concise 2-3 sentence explanation of fit and skill gaps")


class BatchJobEvaluation(BaseModel):
    evaluations: list[JobEvaluationItem]


def _build_candidate_profile() -> str:
    about = About.objects.first()
    skills = Skill.objects.values_list("skill_name", flat=True)
    experiences = Experience.objects.all()

    bio_text = f"{about.name} - {about.headline}\n{about.bio}" if about else "Software Engineer"
    skills_text = ", ".join(skills) if skills else "None listed"
    exp_lines = [
        f"- {exp.role} at {exp.company_name}: {exp.achievements}"
        for exp in experiences
    ]

    return (
        f"Candidate Profile:\n{bio_text}\n\n"
        f"Skills: {skills_text}\n\n"
        f"Experience:\n" + ("\n".join(exp_lines) if exp_lines else "None listed")
    )


def evaluate_unscored_jobs(batch_size: int = 20) -> int:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing from environment variables.")

    client = genai.Client(api_key=api_key)
    unscored_jobs = list(JobOpportunity.objects.filter(match_score__isnull=True)[:batch_size])
    if not unscored_jobs:
        return 0

    jobs_by_id = {job.id: job for job in unscored_jobs}
    jobs_block = "\n\n".join(
        f"[JOB ID: {job.id}]\n"
        f"Title: {job.title}\n"
        f"Company: {job.company}\n"
        f"Description: {strip_tags(job.description)[:1500]}"
        for job in unscored_jobs
    )

    prompt = (
        "Evaluate how well this candidate matches each job listing below. "
        "Return an evaluation object for EVERY job ID provided. "
        "Be realistic and strict about required tech stack and seniority.\n\n"
        f"{_build_candidate_profile()}\n\n"
        f"--- JOB LISTINGS ---\n{jobs_block}"
    )

    response = None
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": BatchJobEvaluation,
                },
            )
            break
        except APIError as exc:
            if exc.code == 429 and "per day" in str(exc).lower():
                raise RuntimeError("Daily Gemini quota reached. Try again after midnight PT.") from exc
            if exc.code in (429, 503) and attempt < 2:
                wait_seconds = 5 * (2 ** attempt)
                print(f"Temporary API spike ({exc.code}). Retrying batch in {wait_seconds}s...")
                time.sleep(wait_seconds)
            else:
                raise

    if response is None or not response.parsed:
        return 0

    evaluated_count = 0
    for item in response.parsed.evaluations:
        job = jobs_by_id.get(item.job_id)
        if not job:
            continue
        job.match_score = max(0, min(100, item.match_score))
        job.ai_reasoning = item.ai_reasoning
        job.save(update_fields=["match_score", "ai_reasoning"])
        evaluated_count += 1

    return evaluated_count
