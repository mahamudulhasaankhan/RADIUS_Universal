import ipaddress
import subprocess

from django.core.management.base import BaseCommand

from radius_auth.models import SiteSettings


class Command(BaseCommand):
    help = "Sync UFW rules from SiteSettings.allowed_ips (run as root)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply", action="store_true",
            help="Actually run ufw commands (default: dry-run, print only).",
        )
        parser.add_argument(
            "--ssh-port", type=int, default=22,
            help="SSH port to keep open (default: 22).",
        )

    def handle(self, *args, **options):
        apply = options["apply"]
        ssh_port = options["ssh_port"]
        settings = SiteSettings.get()
        allowed = settings.allowed_ip_list()

        commands = []
        commands.append("ufw --force reset")
        commands.append("ufw default deny incoming")
        commands.append("ufw default allow outgoing")
        # Always keep SSH reachable to avoid lockout.
        commands.append(f"ufw allow {ssh_port}/tcp comment 'ssh'")

        if allowed:
            for ip in allowed:
                commands.append(f"ufw allow from {ip} to any port 80 proto tcp comment 'http'")
                commands.append(f"ufw allow from {ip} to any port 443 proto tcp comment 'https'")
        else:
            commands.append("ufw allow 80/tcp comment 'http'")
            commands.append("ufw allow 443/tcp comment 'https'")

        commands.append("ufw --force enable")

        for cmd in commands:
            self.stdout.write(cmd)
            if apply:
                subprocess.run(cmd, shell=True, check=True)

        if apply:
            self.stdout.write(self.style.SUCCESS("Firewall applied."))
        else:
            self.stdout.write(self.style.WARNING("Dry run. Re-run with --apply to execute (as root)."))
