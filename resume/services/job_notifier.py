from django.conf import settings
from django.core.mail import send_mail
from resume.models import JobOpportunity


def send_job_alerts(min_score: int = 50) -> int:
    if not settings.JOB_ALERT_RECIPIENT:
        raise ValueError("JOB_ALERT_RECIPIENT is missing from environment variables.")

    matching_jobs = JobOpportunity.objects.filter(
        match_score__gte=min_score,
        is_notified=False,
    ).order_by("-match_score")

    if not matching_jobs.exists():
        return 0

    job_blocks = []
    for job in matching_jobs:
        block = (
            f"[{job.match_score}% Match] {job.title} at {job.company}\n"
            f"Why you fit: {job.ai_reasoning}\n"
            f"Apply here: {job.url}"
        )
        job_blocks.append(block)

    subject = f"Job Alert: {matching_jobs.count()} New High-Matching Opportunities"
    message = (
        "Here are your latest high-compatibility job matches:\n\n"
        + "\n\n----------------------------------------\n\n".join(job_blocks)
    )

    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[settings.JOB_ALERT_RECIPIENT],
        fail_silently=False,
    )

    notified_count = matching_jobs.update(is_notified=True)
    return notified_count
