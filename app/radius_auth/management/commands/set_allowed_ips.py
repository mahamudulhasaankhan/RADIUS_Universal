from django.core.management.base import BaseCommand

from radius_auth.models import SiteSettings


class Command(BaseCommand):
    help = "Set SiteSettings.allowed_ips from the command line (no admin needed)."

    def add_arguments(self, parser):
        parser.add_argument("ips", nargs="*", help="IPs/CIDRs to allow. Empty clears the list (allow all).")
        parser.add_argument("--clear", action="store_true", help="Clear the allow list (allow all).")

    def handle(self, *args, **options):
        settings = SiteSettings.get()
        if options["clear"]:
            settings.allowed_ips = ""
        else:
            settings.allowed_ips = ", ".join(options["ips"])
        settings.save()
        self.stdout.write(f"allowed_ips = {settings.allowed_ips!r}")
        if not settings.allowed_ips:
            self.stdout.write(" (blank = allow all)")
