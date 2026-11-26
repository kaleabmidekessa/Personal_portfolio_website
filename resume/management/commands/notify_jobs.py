from django.core.management.base import BaseCommand, CommandError
from resume.services.job_notifier import send_job_alerts


class Command(BaseCommand):
    help = "Sends an email digest of high-matching unnotified job opportunities."

    def handle(self, *args, **options):
        self.stdout.write("Checking for high-matching job alerts...")

        try:
            notified_count = send_job_alerts(min_score=50)
        except Exception as exc:
            raise CommandError(f"Failed to send job alerts: {exc}") from exc

        if notified_count == 0:
            self.stdout.write("No new high-matching jobs to notify.")
        else:
            self.stdout.write(
                self.style.SUCCESS(f"Sent alert email for {notified_count} job(s).")
            )
