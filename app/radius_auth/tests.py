from django.test import TestCase

from radius_auth.admin import RadUserAdminForm, _fmt_duration, generate_nt_hash
from radius_auth.models import CallingStationId, NasPermission, RadUser, SiteSettings


class HealthzTests(TestCase):
    def test_healthz_returns_ok(self):
        response = self.client.get('/healthz/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'ok')
        self.assertEqual(response.json()['checks']['database'], 'ok')


class DurationFormatTests(TestCase):
    def test_formats(self):
        self.assertEqual(_fmt_duration(None), '—')
        self.assertEqual(_fmt_duration(-5), '—')
        self.assertEqual(_fmt_duration(45), '45s')
        self.assertEqual(_fmt_duration(125), '2m 05s')
        self.assertEqual(_fmt_duration(3720), '1h 02m')


class RadUserPasswordTests(TestCase):
    def test_nt_hash_is_32_uppercase_hex(self):
        user = RadUser(username='alice', password='placeholder')
        user.set_nt_password('Secret123')
        self.assertEqual(len(user.password), 32)
        self.assertEqual(user.password, user.password.upper())

    def test_admin_generate_nt_hash_matches_model(self):
        user = RadUser(username='bob', password='placeholder')
        user.set_nt_password('Secret123')
        self.assertEqual(user.password, generate_nt_hash('Secret123'))

    def test_password_required_on_create(self):
        form = RadUserAdminForm(data={'username': 'new-user', 'is_active': True})
        self.assertFalse(form.is_valid())
        self.assertIn('password', form.errors)

    def test_blank_password_on_change_keeps_hash(self):
        user = RadUser(username='carol', password='')
        user.set_nt_password('Secret123')
        original_hash = user.password

        form = RadUserAdminForm(
            data={'username': 'carol', 'is_active': True},
            instance=user,
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data.get('password'), '')
        self.assertEqual(user.password, original_hash)


class UsernameRenameCascadeTests(TestCase):
    def test_rename_updates_child_tables(self):
        user = RadUser(username='old-name', password='')
        user.set_nt_password('Secret123')

        NasPermission.objects.create(username='old-name', devicegroup='core')
        CallingStationId.objects.create(username='old-name', ipaddress='10.0.0.5')

        user.username = 'new-name'
        user.save()

        self.assertTrue(NasPermission.objects.filter(username='new-name').exists())
        self.assertTrue(CallingStationId.objects.filter(username='new-name').exists())
        self.assertFalse(NasPermission.objects.filter(username='old-name').exists())


class SiteSettingsTests(TestCase):
    def test_singleton_enforced(self):
        a = SiteSettings.get()
        b = SiteSettings(site_name="Second")
        b.save()
        self.assertEqual(SiteSettings.objects.count(), 1)
        self.assertEqual(SiteSettings.get().pk, 1)
        self.assertEqual(SiteSettings.get().site_name, "Second")

    def test_defaults(self):
        s = SiteSettings.get()
        self.assertEqual(s.default_permission_level, "Mikrotik-Read")
        self.assertEqual(s.session_idle_minutes, 30)
        self.assertFalse(s.maintenance_mode)

    def test_maintenance_mode_toggle(self):
        s = SiteSettings.get()
        s.maintenance_mode = True
        s.save()
        self.assertTrue(SiteSettings.get().maintenance_mode)


class IPAllowlistTests(TestCase):
    def test_blank_allows_all(self):
        r = self.client.get("/admin/", REMOTE_ADDR="10.0.0.9")
        self.assertNotEqual(r.status_code, 403)

    def test_blocked_ip(self):
        s = SiteSettings.get()
        s.allowed_ips = "10.0.0.5"
        s.save()
        r = self.client.get("/admin/", REMOTE_ADDR="10.0.0.9")
        self.assertEqual(r.status_code, 403)

    def test_allowed_ip(self):
        s = SiteSettings.get()
        s.allowed_ips = "10.0.0.5"
        s.save()
        r = self.client.get("/admin/", REMOTE_ADDR="10.0.0.5")
        self.assertNotEqual(r.status_code, 403)

    def test_cidr(self):
        s = SiteSettings.get()
        s.allowed_ips = "10.0.0.0/24"
        s.save()
        r = self.client.get("/admin/", REMOTE_ADDR="10.0.0.9")
        self.assertNotEqual(r.status_code, 403)

    def test_healthz_exempt(self):
        s = SiteSettings.get()
        s.allowed_ips = "10.0.0.5"
        s.save()
        r = self.client.get("/healthz/", REMOTE_ADDR="10.0.0.9")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(CallingStationId.objects.filter(username='old-name').exists())
