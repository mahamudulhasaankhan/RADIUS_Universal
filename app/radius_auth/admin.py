from datetime import timedelta

from django.contrib import admin
from django.contrib import messages
from django import forms
from .models import *
from Crypto.Hash import MD4
from django.utils import timezone
from django.utils.html import format_html


_original_get_app_list = admin.site.get_app_list

def _custom_get_app_list(request, app_label=None):
    app_list = _original_get_app_list(request, app_label)
    portal_app = None
    radius_app = None
    for app in app_list:
        if app['app_label'] == 'auth':
            app['name'] = 'Portal Management'
            portal_app = app
        if app['app_label'] == 'radius_auth':
            radius_app = app
    # Move Site Settings into Portal Management section.
    if portal_app is not None and radius_app is not None:
        moved = []
        for m in list(radius_app.get('models', [])):
            if m.get('object_name') == 'SiteSettings':
                portal_app.setdefault('models', []).append(m)
                moved.append(m)
        for m in moved:
            radius_app['models'].remove(m)
    return app_list

admin.site.get_app_list = _custom_get_app_list
admin.site.site_header = "Radius Manager"
admin.site.site_title = "Radius Administration"
admin.site.index_title = "RADIUS Administration"


def generate_nt_hash(password):
    """Generate NT hash using pycryptodome"""
    md4 = MD4.new()
    md4.update(password.encode('utf-16le'))
    return md4.hexdigest().upper()


class RadUserAdminForm(forms.ModelForm):
    """Custom form for RadUser — device access + calling stations only"""

    password = forms.CharField(
        required=False,
        label='Password',
        widget=forms.PasswordInput(
            render_value=False,
            attrs={'autocomplete': 'new-password'},
        ),
        help_text='Leave blank to keep the current password unchanged. '
                  'Stored as an NT hash (never shown again).',
    )

    nas_permissions = forms.MultipleChoiceField(
        required=False,
        label='NAS Device Permissions',
        widget=forms.SelectMultiple(attrs={'class': 'selectmultiple'}),
        help_text='Select which device groups this user can access. '
                  'Set per-group permission levels afterwards in the '
                  '"NAS Permissions" list.'
    )

    calling_station_ids = forms.CharField(
        required=False,
        label='Calling Station IDs',
        widget=forms.Textarea(attrs={'rows': 3, 'class': 'vLargeTextField'}),
        help_text='Enter one IP address per line'
    )

    class Meta:
        model = RadUser
        fields = '__all__'
        exclude = ('password',)

    def clean_password(self):
        raw_password = self.cleaned_data.get('password')
        if raw_password:
            return raw_password
        if not self.instance.pk:
            raise forms.ValidationError('Password is required when creating a user.')
        return raw_password

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        device_group_choices = DeviceGroup.objects.values_list('name', flat=True)
        self.fields['nas_permissions'].choices = [(g, g) for g in device_group_choices]

        if self.instance and self.instance.pk:
            username = self.instance.username

            current_nas_perms = NasPermission.objects.filter(
                username=username
            ).values_list('devicegroup', flat=True)
            self.fields['nas_permissions'].initial = list(current_nas_perms)

            current_calling_ids = CallingStationId.objects.filter(
                username=username
            ).values_list('ipaddress', flat=True)
            self.fields['calling_station_ids'].initial = '\n'.join(current_calling_ids)


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ('site_name', 'default_permission_level', 'session_idle_minutes', 'maintenance_mode', 'allowed_ips', 'updated_at')
    actions = ['apply_firewall']
    readonly_fields = ('firewall_status_link', 'updated_at')

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description='Firewall / port status')
    def firewall_status_link(self, obj):
        from django.utils.safestring import mark_safe
        return mark_safe('<a href="/firewall-status/" target="_blank">Open firewall & port status →</a>')

    @admin.action(description='Apply firewall (UFW) from allowed_ips now')
    def apply_firewall(self, request, queryset):
        import shutil, subprocess, sys
        from django.conf import settings
        python = shutil.which('python3') or sys.executable
        manage_py = str(settings.BASE_DIR / 'manage.py')
        try:
            result = subprocess.run(
                ['sudo', python, manage_py, 'sync_firewall', '--apply'],
                capture_output=True, text=True, timeout=60,
            )
            if result.returncode == 0:
                self.message_user(request, 'Firewall applied.', level=messages.SUCCESS)
            else:
                self.message_user(request, f'Firewall failed: {result.stderr.strip()[:200]}', level=messages.ERROR)
        except Exception as exc:
            self.message_user(request, f'Firewall sync error: {exc}', level=messages.ERROR)


@admin.register(RadUser)
class RadUserAdmin(admin.ModelAdmin):
    form = RadUserAdminForm
    # 'get_groups' removed from list_display
    list_display = ('username','is_active', 'full_name', 'email', 'department',
                    'creation_date')
    list_filter = ('is_active', 'department', 'creation_date')
    search_fields = ('username', 'full_name', 'email', 'phone_number', 'employee_id')
    readonly_fields = ('creation_date',)
    # 'groups' removed from fields
    fields = ('is_active', 'username', 'password', 'full_name', 'email',
              'phone_number', 'employee_id', 'department',
              'nas_permissions', 'calling_station_ids', 'creation_date')

    # get_groups() removed entirely

    def get_nas_permissions(self, obj):
        perms = NasPermission.objects.filter(username=obj.username) \
                                     .values_list('devicegroup', 'permission_level')
        return ", ".join(f"{dg} ({lvl or '—'})" for dg, lvl in perms) if perms else "-"
    get_nas_permissions.short_description = 'NAS Permissions'

    def get_calling_station_ids(self, obj):
        ids = CallingStationId.objects.filter(username=obj.username).values_list('ipaddress', flat=True)
        return ", ".join(ids) if ids else "-"
    get_calling_station_ids.short_description = 'Calling Station IDs'

    def save_model(self, request, obj, form, change):
        raw_password = form.cleaned_data.get('password')
        if raw_password:
            obj.password = generate_nt_hash(raw_password)

        super().save_model(request, obj, form, change)

        username = obj.username

        # ── User Groups (radusergroup) block removed entirely ──

        # Handle NAS Permissions — preserve permission_level of kept rows
        selected_nas_perms = set(form.cleaned_data.get('nas_permissions', []))
        existing_levels = {
            p.devicegroup: p.permission_level
            for p in NasPermission.objects.filter(username=username)
        }

        NasPermission.objects.filter(username=username).exclude(
            devicegroup__in=selected_nas_perms
        ).delete()

        default_level = NasPermission._meta.get_field('permission_level').get_default()
        for devicegroup in selected_nas_perms:
            if devicegroup not in existing_levels:
                NasPermission.objects.create(
                    username=username,
                    devicegroup=devicegroup,
                    permission_level=default_level,
                )

        # Handle Calling Station IDs
        calling_ids_text = form.cleaned_data.get('calling_station_ids', '')
        if calling_ids_text:
            ip_list = [ip.strip() for ip in calling_ids_text.split('\n') if ip.strip()]
            CallingStationId.objects.filter(username=username).delete()
            for ip in ip_list:
                CallingStationId.objects.create(
                    username=username,
                    ipaddress=ip
                )
        else:
            CallingStationId.objects.filter(username=username).delete()

        messages.success(request, f'User {username} saved successfully.')

    def delete_queryset(self, request, queryset):
        for obj in queryset:
            username = obj.username
            NasPermission.objects.filter(username=username).delete()
            CallingStationId.objects.filter(username=username).delete()
            obj.delete()
        self.message_user(request, f'Deleted {queryset.count()} users and their related records.')


@admin.register(RadGroupReply)
class RadGroupReplyAdmin(admin.ModelAdmin):
    list_display = ['groupname', 'attribute', 'op', 'value']
    list_filter = ['attribute']
    search_fields = ['groupname']


@admin.register(DeviceGroup)
class DeviceGroupAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_at']
    search_fields = ['name']

    def delete_queryset(self, request, queryset):
        for obj in queryset:
            nas_count = Nas.objects.filter(device_group=obj.name).count()
            if nas_count > 0:
                Nas.objects.filter(device_group=obj.name).update(device_group=None)
                messages.warning(request, f'Reassigned {nas_count} NAS devices from group "{obj.name}" to None')
            obj.delete()
        self.message_user(request, f'Deleted {queryset.count()} device groups.')

    def delete_model(self, request, obj):
        nas_count = Nas.objects.filter(device_group=obj.name).count()
        if nas_count > 0:
            Nas.objects.filter(device_group=obj.name).update(device_group=None)
            messages.warning(request, f'Reassigned {nas_count} NAS devices from group "{obj.name}" to None')
        obj.delete()


class NasAdminForm(forms.ModelForm):
    device_group = forms.ChoiceField(
        required=False,
        label='Device Group',
        help_text='Select the device group this NAS belongs to',
        widget=forms.Select(attrs={'class': 'select'})
    )

    class Meta:
        model = Nas
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        device_groups = DeviceGroup.objects.all().values_list('name', 'name')
        choices = [('', '---------')] + list(device_groups)
        self.fields['device_group'].choices = choices

        if self.instance and self.instance.pk:
            self.fields['device_group'].initial = self.instance.device_group


@admin.register(Nas)
class NasAdmin(admin.ModelAdmin):
    form = NasAdminForm
    list_display = ('nasname', 'shortname', 'device_group', 'type', 'description')
    list_filter = ('type', 'device_group')
    search_fields = ('nasname', 'shortname', 'description', 'device_group')
    fields = ('nasname', 'shortname', 'device_group', 'type', 'ports',
              'secret', 'server', 'community', 'description')

    def save_model(self, request, obj, form, change):
        device_group = form.cleaned_data.get('device_group')
        obj.device_group = device_group
        super().save_model(request, obj, form, change)


@admin.register(NasPermission)
class NasPermissionAdmin(admin.ModelAdmin):
    list_display = ['username', 'devicegroup', 'permission_level', 'created_at']
    list_filter = ['devicegroup', 'permission_level']
    search_fields = ['username', 'devicegroup']
    list_editable = ['permission_level']
    ordering = ['username', 'devicegroup']

    def has_add_permission(self, request):
        return False

    def get_changelist_formset(self, request, **kwargs):
        """Render permission_level as a dropdown of existing radgroupreply groups."""
        formset_class = super().get_changelist_formset(request, **kwargs)
        levels = list(
            RadGroupReply.objects.values_list('groupname', flat=True).distinct()
        )
        choices = [('', '---------')] + [(l, l) for l in levels]

        class NasPermissionChangeForm(formset_class.form):
            permission_level = forms.ChoiceField(
                choices=choices,
                required=False,
                widget=forms.Select(attrs={'class': 'select'}),
            )

        formset_class.form = NasPermissionChangeForm
        return formset_class

    
def _fmt_duration(seconds):
    if seconds is None:
        return '—'
    seconds = int(seconds)
    if seconds < 0:
        return '—'
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m:02d}m"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"


# ══════════════════════════════════════════════════════════════════
#  Accounting — full session history + online filter
# ══════════════════════════════════════════════════════════════════


@admin.register(RadAcct)
class RadAcctAdmin(admin.ModelAdmin):
    list_display = (
        'username', 'nas_display', 'device_group_display', 'permission_display', 'callingstationid',
        'session_started', 'session_stopped', 'session_elapsed',
    )
    list_filter = ( 'nasipaddress', 'acctterminatecause')
    search_fields = (
        'username', 'nasipaddress', 'framedipaddress',
        'callingstationid', 'acctsessionid', 'acctuniqueid',
    )
    date_hierarchy = 'acctstarttime'
    ordering = ('-acctstarttime',)
    list_per_page = 50

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return True

    def changelist_view(self, request, extra_context=None):
        online = RadAcct.objects.filter(acctstoptime__isnull=True).count()
        if online:
            self.message_user(
                request,
                f"{online} session(s) currently online — filter 'Session state: Online only' to see them.",
                level=messages.INFO,
            )
        return super().changelist_view(request, extra_context)

    # ── Display columns ────────────────────────────────────────────
    @admin.display(description='NAS', ordering='nasipaddress')
    def nas_display(self, obj):
        nas = Nas.objects.filter(nasname=obj.nasipaddress).first()
        if nas and nas.shortname:
            return f"{nas.shortname} ({obj.nasipaddress})"
        return obj.nasipaddress

    @admin.display(description='Device Group')
    def device_group_display(self, obj):
        nas = Nas.objects.filter(nasname=obj.nasipaddress).first()
        return nas.device_group if nas and nas.device_group else '—'

    @admin.display(description='Permission')
    def permission_display(self, obj):
        nas = Nas.objects.filter(nasname=obj.nasipaddress).first()
        if not nas or not nas.device_group:
            return '—'
        perm = NasPermission.objects.filter(
            username=obj.username, devicegroup=nas.device_group
        ).first()
        return perm.permission_level if perm else '—'

    @admin.display(description='Started', ordering='acctstarttime')
    def session_started(self, obj):
        return obj.acctstarttime.strftime('%Y-%m-%d %H:%M:%S') if obj.acctstarttime else '—'

    @admin.display(description='Stopped', ordering='acctstoptime')
    def session_stopped(self, obj):
        if not obj.acctstoptime:
            return format_html('<span style="color:#0a0;">still online</span>')

        # NAS clock skew: stop timestamp earlier than start → trust sessiontime
        if obj.acctstarttime and obj.acctstoptime < obj.acctstarttime:
            if obj.acctsessiontime:
                corrected = obj.acctstarttime + timedelta(seconds=obj.acctsessiontime)
                return format_html(
                    '{} <span style="color:#c60;" '
                    'title="NAS clock drift — computed from start + session-time">⚠</span>',
                    corrected.strftime('%Y-%m-%d %H:%M:%S'),
                )
            return format_html('<span style="color:#c60;">⚠ skewed</span>')

        return obj.acctstoptime.strftime('%Y-%m-%d %H:%M:%S')

    @admin.display(description='Duration')
    def session_elapsed(self, obj):
        # Prefer the NAS-measured duration — clock-skew-proof
        if obj.acctsessiontime is not None and obj.acctsessiontime > 0:
            return _fmt_duration(obj.acctsessiontime)

        # Fall back to timestamps
        if not obj.acctstarttime:
            return '—'
        if obj.acctstoptime:
            end = obj.acctstoptime
        elif obj.acctupdatetime:
            end = obj.acctupdatetime
        else:
            end = timezone.now()

        secs = (end - obj.acctstarttime).total_seconds()
        return _fmt_duration(secs)

    @admin.display(description='Status')
    def session_status(self, obj):
        if obj.acctstoptime is None:
            return format_html(
                '<span style="color:#0a0; font-weight:bold;">ONLINE</span>'
            )
        return format_html(
            '<span style="color:#888;">{}</span>',
            obj.acctterminatecause or 'stopped',
        )

@admin.register(OnlineSession)
class OnlineSessionAdmin(admin.ModelAdmin):
    list_display = (
        'username', 'nas_display', 'device_group_display', 'permission_display',
        'callingstationid',
        'session_started', 'session_elapsed', 'session_status',
    )
    list_filter = ('nasipaddress',)
    search_fields = (
        'username', 'nasipaddress', 'framedipaddress',
        'callingstationid', 'acctsessionid', 'acctuniqueid',
    )
    ordering = ('-acctstarttime',)
    list_per_page = 100

    # Read-only
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return True

    # Only show active sessions
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.filter(acctstoptime__isnull=True)

    # Message with count
    def changelist_view(self, request, extra_context=None):
        count = self.get_queryset(request).count()
        self.message_user(
            request,
            f"{count} session(s) currently online.",
            level=messages.INFO,
        )
        return super().changelist_view(request, extra_context)

    # ── Display columns (same helpers as RadAcctAdmin) ─────────────
    @admin.display(description='NAS', ordering='nasipaddress')
    def nas_display(self, obj):
        nas = Nas.objects.filter(nasname=obj.nasipaddress).first()
        if nas and nas.shortname:
            return f"{nas.shortname} ({obj.nasipaddress})"
        return obj.nasipaddress

    @admin.display(description='Device Group')
    def device_group_display(self, obj):
        nas = Nas.objects.filter(nasname=obj.nasipaddress).first()
        return nas.device_group if nas and nas.device_group else '—'

    @admin.display(description='Permission')
    def permission_display(self, obj):
        nas = Nas.objects.filter(nasname=obj.nasipaddress).first()
        if not nas or not nas.device_group:
            return '—'
        perm = NasPermission.objects.filter(
            username=obj.username, devicegroup=nas.device_group
        ).first()
        return perm.permission_level if perm else '—'

    @admin.display(description='Started', ordering='acctstarttime')
    def session_started(self, obj):
        return obj.acctstarttime.strftime('%Y-%m-%d %H:%M:%S') if obj.acctstarttime else '—'

    @admin.display(description='Duration')
    def session_elapsed(self, obj):
        if obj.acctsessiontime is not None and obj.acctsessiontime > 0:
            return _fmt_duration(obj.acctsessiontime)
        if not obj.acctstarttime:
            return '—'
        end = obj.acctupdatetime or timezone.now()
        return _fmt_duration((end - obj.acctstarttime).total_seconds())

    @admin.display(description='Status')
    def session_status(self, obj):
        return format_html(
            '<span style="color:#0a0; font-weight:bold;">ONLINE</span>'
        )
