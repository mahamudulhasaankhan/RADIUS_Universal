from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import F, Q
from django.utils import timezone

from radius_auth.models import RadAcct


class Command(BaseCommand):
    help = 'Close RADIUS accounting sessions that have gone silent'

    def add_arguments(self, parser):
        parser.add_argument(
            '--minutes', type=int, default=30,
            help='Close sessions idle longer than this (default: 30)',
        )
        parser.add_argument(
            '--dry-run', action='store_true',
            help='Report what would be closed, do not modify',
        )

    def handle(self, *args, **options):
        minutes = options['minutes']
        dry_run = options['dry_run']
        cutoff = timezone.now() - timedelta(minutes=minutes)

        stale = RadAcct.objects.filter(acctstoptime__isnull=True).filter(
            Q(acctupdatetime__isnull=False, acctupdatetime__lt=cutoff) |
            Q(acctupdatetime__isnull=True, acctstarttime__lt=cutoff)
        ).order_by('acctstarttime')

        count = stale.count()
        if count == 0:
            self.stdout.write(self.style.SUCCESS(
                f'No stale sessions (threshold: {minutes} min).'
            ))
            return

        self.stdout.write(f'Found {count} stale session(s):')
        for s in stale:
            last = s.acctupdatetime or s.acctstarttime
            ago = (timezone.now() - last).total_seconds() / 60
            self.stdout.write(
                f'  [{s.radacctid}] {s.username or "(no user)"} '
                f'@{s.nasipaddress} started {s.acctstarttime:%Y-%m-%d %H:%M} '
                f'(silent {ago:.0f} min)'
            )

        if dry_run:
            self.stdout.write(self.style.WARNING(
                f'DRY RUN — would close {count} session(s), nothing changed.'
            ))
            return

        stale.update(
            acctstoptime=F('acctupdatetime'),
            acctterminatecause='Stale-Session',
        )
        self.stdout.write(self.style.SUCCESS(
            f'Closed {count} stale session(s).'
        ))
