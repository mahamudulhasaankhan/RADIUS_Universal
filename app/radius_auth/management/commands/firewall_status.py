import shutil
import subprocess

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Show firewall/port status (UFW + listening ports + allowed IPs)."

    def handle(self, *args, **options):
        def run(cmd):
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
                return (r.stdout or r.stderr or "").strip()
            except Exception as exc:
                return f"<error: {exc}>"

        self.stdout.write("=== UFW STATUS ===")
        self.stdout.write(run(["ufw", "status", "verbose"]))
        self.stdout.write("")
        self.stdout.write("=== LISTENING PORTS ===")
        self.stdout.write(run(["ss", "-tlnp"]))
        self.stdout.write("")
        self.stdout.write("=== ALLOWED IPs (SiteSettings) ===")
        try:
            from radius_auth.models import SiteSettings
            s = SiteSettings.get()
            self.stdout.write(s.allowed_ips or "(blank = allow all)")
        except Exception as exc:
            self.stdout.write(f"<error: {exc}>")
