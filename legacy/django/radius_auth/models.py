from django.db import models
from django.db import DatabaseError, transaction
from Crypto.Hash import MD4

class RadUser(models.Model):
    id = models.AutoField(primary_key=True)
    is_active = models.BooleanField(default=True)
    username = models.CharField(max_length=64, unique=True)
    password = models.CharField(max_length=255)
    full_name = models.CharField(max_length=255, blank=True)
    email = models.EmailField(max_length=255, blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    employee_id = models.CharField(max_length=50, blank=True)
    department = models.CharField(max_length=100, blank=True)
    creation_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'radusers'
        indexes = [
            models.Index(fields=['username']),
            models.Index(fields=['is_active']),
            models.Index(fields=['username', 'is_active']),
            models.Index(fields=['email']),
            models.Index(fields=['full_name']),
            models.Index(fields=['department']),
            models.Index(fields=['creation_date']),
        ]
        verbose_name = 'Radius User'
        
    def __str__(self):
        return self.username
    
    def set_nt_password(self, raw_password):
        md4 = MD4.new()
        md4.update(raw_password.encode('utf-16le'))
        self.password = md4.hexdigest().upper()
        self.save()

    def save(self, *args, **kwargs):
        """Keep username-keyed child tables in sync when a user is renamed."""
        old_username = None
        if self.pk:
            old_username = (
                RadUser.objects.filter(pk=self.pk)
                .values_list('username', flat=True)
                .first()
            )
        super().save(*args, **kwargs)
        if old_username and old_username != self.username:
            NasPermission.objects.filter(username=old_username).update(username=self.username)
            CallingStationId.objects.filter(username=old_username).update(username=self.username)
            try:
                with transaction.atomic():
                    RadUserGroup.objects.filter(username=old_username).update(
                        username=self.username
                    )
            except DatabaseError:
                # radusergroup is an external (unmanaged) FreeRADIUS table and
                # may be absent in local/test databases.
                pass

    def delete(self, *args, **kwargs):
        RadUserGroup.objects.filter(username=self.username).delete()
        NasPermission.objects.filter(username=self.username).delete()
        CallingStationId.objects.filter(username=self.username).delete()
        super().delete(*args, **kwargs)


class SiteSettings(models.Model):
    """Singleton site-wide configuration editable from Django admin."""

    site_name = models.CharField(max_length=120, default="RADIUS Manager")
    default_permission_level = models.CharField(max_length=64, default="Mikrotik-Read")
    session_idle_minutes = models.PositiveIntegerField(default=30)
    maintenance_mode = models.BooleanField(default=False)
    allowed_ips = models.TextField(
        blank=True,
        default="",
        verbose_name="Portal allowed IPs",
        help_text=(
            "Comma-separated IPs/CIDRs allowed to access THIS admin portal "
            "(Django Site Settings). Blank = allow all. "
            "NOTE: this is NOT RADIUS user access — that is controlled by "
            "NasPermission / CallingStationId."
        ),
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "sitesettings"
        verbose_name = "Site Settings"
        verbose_name_plural = "Site Settings"

    def __str__(self):
        return self.site_name

    def save(self, *args, **kwargs):
        # Enforce singleton: always pk=1.
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(
            pk=1,
            defaults={
                "site_name": "RADIUS Manager",
                "default_permission_level": "Mikrotik-Read",
                "session_idle_minutes": 30,
                "maintenance_mode": False,
                "allowed_ips": "",
            },
        )
        return obj

    def allowed_ip_list(self):
        return [x.strip() for x in self.allowed_ips.split(",") if x.strip()]


class RadGroupCheck(models.Model):
    id = models.AutoField(primary_key=True)
    groupname = models.CharField(max_length=64)
    attribute = models.CharField(max_length=64)
    op = models.CharField(max_length=2, default='==')
    value = models.CharField(max_length=253)

    class Meta:
        managed = False
        db_table = 'radgroupcheck'
        verbose_name = 'Group Check'

    def __str__(self):
        return self.groupname


class RadGroupReply(models.Model):
    id = models.AutoField(primary_key=True)
    groupname = models.CharField(max_length=64)
    attribute = models.CharField(max_length=64)
    op = models.CharField(max_length=2, default='=')
    value = models.CharField(max_length=253)

    class Meta:
        managed = False
        db_table = 'radgroupreply'
        verbose_name = 'Group Permission'

    def __str__(self):
        return self.groupname
    

class RadUserGroup(models.Model):
    id = models.AutoField(primary_key=True)
    username = models.CharField(max_length=64)
    groupname = models.CharField(max_length=64)
    priority = models.IntegerField(default=1)

    class Meta:
        managed = False
        db_table = 'radusergroup'
        verbose_name = 'User Group'


class DeviceGroup(models.Model):
    """Master list of device groups"""
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = 'device_groups'
        ordering = ['name']
        verbose_name = 'Device Group'

    def __str__(self):
        return self.name


class Nas(models.Model):
    """NAS devices"""
    id = models.AutoField(primary_key=True)
    nasname = models.CharField(max_length=128, verbose_name="Device IP")
    shortname = models.CharField(max_length=32, blank=True)
    type = models.CharField(max_length=30, blank=True)
    ports = models.IntegerField(null=True, blank=True)
    secret = models.CharField(max_length=60, blank=True)
    server = models.CharField(max_length=64, blank=True)
    community = models.CharField(max_length=50, blank=True)
    description = models.CharField(max_length=200, blank=True)
    device_group = models.CharField(max_length=64, blank=True, null=True)  # NEW FIELD
    
    class Meta:
        managed = False
        db_table = 'nas'
        ordering = ['nasname']
        verbose_name = 'Device List'
    
    def __str__(self):
        return self.shortname or self.nasname

class NasPermission(models.Model):
    """Custom table for username and device group permissions"""
    id = models.AutoField(primary_key=True)
    username = models.CharField(max_length=64)
    devicegroup = models.CharField(max_length=64)
    permission_level = models.CharField(max_length=64, blank=True, default='Mikrotik-Read')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = 'naspermission'
        ordering = ['username', 'devicegroup']
        unique_together = (('username', 'devicegroup'),)
        verbose_name = 'Device Permission'

    def __str__(self):
        return f"{self.username} -> {self.devicegroup}"


class CallingStationId(models.Model):
    """Custom table for username and IP address restrictions"""
    id = models.AutoField(primary_key=True)
    username = models.CharField(max_length=64)
    ipaddress = models.CharField(max_length=45)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = 'callingstationid'
        ordering = ['username', 'ipaddress']
        unique_together = (('username', 'ipaddress'),)
        verbose_name = 'Calling Station ID'

    def __str__(self):
        return f"{self.username} -> {self.ipaddress}"
    

class RadAcct(models.Model):
    """FreeRADIUS accounting records — read-only in Django (managed by FreeRADIUS)"""
    radacctid = models.BigAutoField(primary_key=True)
    acctsessionid = models.CharField(max_length=64)
    acctuniqueid = models.CharField(max_length=32)
    username = models.CharField(max_length=64)
    realm = models.CharField(max_length=64, blank=True, null=True)
    nasipaddress = models.CharField(max_length=15)
    nasportid = models.CharField(max_length=32, blank=True, null=True)
    nasporttype = models.CharField(max_length=32, blank=True, null=True)
    acctstarttime = models.DateTimeField(blank=True, null=True)
    acctupdatetime = models.DateTimeField(blank=True, null=True)
    acctstoptime = models.DateTimeField(blank=True, null=True)
    acctinterval = models.IntegerField(blank=True, null=True)
    acctsessiontime = models.BigIntegerField(blank=True, null=True)
    acctauthentic = models.CharField(max_length=32, blank=True, null=True)
    connectinfo_start = models.CharField(max_length=128, blank=True, null=True)
    connectinfo_stop = models.CharField(max_length=128, blank=True, null=True)
    acctinputoctets = models.BigIntegerField(blank=True, null=True)
    acctoutputoctets = models.BigIntegerField(blank=True, null=True)
    calledstationid = models.CharField(max_length=50)
    callingstationid = models.CharField(max_length=50)
    acctterminatecause = models.CharField(max_length=32)
    servicetype = models.CharField(max_length=32, blank=True, null=True)
    framedprotocol = models.CharField(max_length=32, blank=True, null=True)
    framedipaddress = models.CharField(max_length=15)
    framedipv6address = models.CharField(max_length=45)
    framedipv6prefix = models.CharField(max_length=45)
    framedinterfaceid = models.CharField(max_length=44)
    delegatedipv6prefix = models.CharField(max_length=45)
    radius_class = models.CharField(max_length=64, blank=True, null=True, db_column='class')

    class Meta:
        managed = False
        db_table = 'radacct'
        ordering = ['-acctstarttime']
        verbose_name = 'Session Record'
        verbose_name_plural = 'Session Records'

    def __str__(self):
        return f"{self.username} @ {self.nasipaddress}"

    @property
    def is_online(self):
        return self.acctstoptime is None


class RadPostAuth(models.Model):
    """FreeRADIUS post-auth log — read-only"""
    id = models.BigAutoField(primary_key=True)
    username = models.CharField(max_length=64)
    password = models.CharField(max_length=64, db_column='pass')
    reply = models.CharField(max_length=32)
    authdate = models.DateTimeField()
    radius_class = models.CharField(max_length=64, blank=True, null=True, db_column='class')

    class Meta:
        managed = False
        db_table = 'radpostauth'
        ordering = ['-authdate']
        verbose_name = 'Auth Log'
        verbose_name_plural = 'Auth Logs'

    def __str__(self):
        return f"{self.authdate} {self.username} {self.reply}"

class OnlineSession(RadAcct):
    """
    Proxy model — same radacct table, filtered to active sessions only.
    Shown as a separate 'Online Sessions' menu in Django admin.
    """
    class Meta:
        proxy = True
        verbose_name = 'Online Session'
        verbose_name_plural = 'Online Sessions'