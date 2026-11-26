from django.core.management.base import BaseCommand, CommandError
from resume.services.job_matcher import evaluate_unscored_jobs


class Command(BaseCommand):
    help = "Measure the match score we found from Remotive and give a reasoning"

    def handle(self, *args, **options):
        self.stdout.write("Measuring compatibility score...")

        try:
            new_count = evaluate_unscored_jobs()
        except Exception as exc:
            raise CommandError(f"Error while matching jobs: {exc}") from exc

        self.stdout.write(
            self.style.SUCCESS(f"Done! Matched {new_count} new job opportunities.")
        )
