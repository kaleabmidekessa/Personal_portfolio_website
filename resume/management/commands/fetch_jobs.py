import requests
from django.core.management.base import BaseCommand, CommandError
from resume.services.job_fetcher import fetch_and_store_jobs


class Command(BaseCommand):
    help = "Fetches software development jobs from Remotive and stores new listings."

    def handle(self, *args, **options):
        self.stdout.write("Fetching jobs from Remotive...")

        try:
            new_count = fetch_and_store_jobs()
        except requests.RequestException as exc:
            raise CommandError(f"Network or API error while fetching jobs: {exc}") from exc

        self.stdout.write(
            self.style.SUCCESS(f"Done! Added {new_count} new job opportunities.")
        )
