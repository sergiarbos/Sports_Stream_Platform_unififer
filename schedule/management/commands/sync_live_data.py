"""
Management command: sync_live_data

Synchronizes live sports data from all configured adapters and updates
the database with fresh event information.

Usage:
  python manage.py sync_live_data                 # Run all adapters
  python manage.py sync_live_data --adapter f1    # Run specific adapter
  python manage.py sync_live_data --verbose       # Show detailed logs

This command is designed to be called:
  1. Manually during development: python manage.py sync_live_data
  2. During Render deployment: add to build command
  3. Via cron job: 0 */2 * * * python manage.py sync_live_data  (every 2 hours)
  4. Via API endpoint: POST /api/v1/sync/
"""

import logging

from django.core.management.base import BaseCommand

from schedule.services.sync_manager import SyncManager

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Synchronize live sports data from all configured adapters"

    def add_arguments(self, parser):
        parser.add_argument(
            "--adapter",
            type=str,
            default=None,
            help="Run only a specific adapter (e.g., 'f1', 'football', 'nba')",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Force sync even if recently synced",
        )
        parser.add_argument(
            "--verbose",
            action="store_true",
            help="Show detailed sync logs",
        )

    def handle(self, *args, **options):
        verbose = options.get("verbose", False)
        force = options.get("force", False)

        if verbose:
            logging.getLogger("schedule.services.sync_manager").setLevel(logging.DEBUG)

        self.stdout.write(self.style.SUCCESS("🔄 Starting data synchronization..."))

        sync_mgr = SyncManager()
        stats = sync_mgr.sync_all(force=force)

        # Pretty-print results
        self.stdout.write("\n" + "=" * 60)
        self.stdout.write(self.style.SUCCESS("✓ Sync Complete"))
        self.stdout.write("=" * 60)
        self.stdout.write(f"Adapters run:        {stats['adapters_run']}")
        self.stdout.write(f"Adapters failed:     {stats['adapters_failed']}")
        self.stdout.write(f"Events created:      {stats['events_created']}")
        self.stdout.write(f"Events updated:      {stats['events_updated']}")
        self.stdout.write(f"Events failed:       {stats['events_failed']}")
        self.stdout.write(f"Broadcasts created:  {stats['broadcasts_created']}")
        self.stdout.write(f"Broadcasts updated:  {stats['broadcasts_updated']}")
        self.stdout.write("=" * 60 + "\n")

        if stats["adapters_failed"] > 0:
            self.stdout.write(
                self.style.WARNING(f"⚠️  {stats['adapters_failed']} adapter(s) failed")
            )
        else:
            self.stdout.write(self.style.SUCCESS("✓ All adapters succeeded"))
