import logging
import shutil
import subprocess

from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import SiteSettings

logger = logging.getLogger(__name__)


@receiver(post_save, sender=SiteSettings)
def _sync_firewall_on_save(sender, instance, **kwargs):
    """Best-effort: apply UFW rules when allowed_ips changes.

    Requires passwordless sudo for the sync_firewall command (see docs).
    Never raises — saving settings must not fail because of firewall.
    """
    sudo = shutil.which("sudo")
    if not sudo:
        return
    base_dir = getattr(settings, "BASE_DIR", None)
    if not base_dir:
        return
    manage_py = base_dir / "manage.py"
    python = None
    # Prefer the project venv interpreter if present.
    venv_python = base_dir.parent / "venv" / "bin" / "python"
    if venv_python.exists():
        python = str(venv_python)
    else:
        python = shutil.which("python3") or shutil.which("python")
    if not python or not manage_py.exists():
        return

    try:
        subprocess.run(
            [sudo, python, str(manage_py), "sync_firewall", "--apply"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=60,
            check=False,
        )
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("firewall sync failed: %s", exc)
