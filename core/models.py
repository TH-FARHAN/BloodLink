from django.db import models
from core.constants import BLOOD_GROUPS, KERALA_DISTRICTS

STATUS_CHOICES = [
    ('good', 'Good'),
    ('medium', 'Medium'),
    ('critical', 'Critical'),
]


class DistrictBloodStatus(models.Model):
    district = models.CharField(max_length=30, choices=KERALA_DISTRICTS, unique=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='good')
    total_units = models.IntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.district} - {self.status}"

    class Meta:
        verbose_name = 'District Blood Status'
        verbose_name_plural = 'District Blood Statuses'


class BloodStock(models.Model):
    blood_group = models.CharField(max_length=5, choices=BLOOD_GROUPS)
    units_available = models.IntegerField(default=0)
    district = models.CharField(max_length=30, choices=KERALA_DISTRICTS, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.blood_group} - {self.units_available} units"

    class Meta:
        verbose_name = 'Blood Stock'
        verbose_name_plural = 'Blood Stocks'


class BloodCamp(models.Model):
    name = models.CharField(max_length=200)
    location = models.CharField(max_length=200)
    district = models.CharField(max_length=30, choices=KERALA_DISTRICTS)
    date = models.DateField()
    time_start = models.TimeField()
    time_end = models.TimeField()
    organizer = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} - {self.date}"

    class Meta:
        ordering = ['date']


class Statistic(models.Model):
    total_donors = models.IntegerField(default=0)
    units_available = models.IntegerField(default=0)
    requests_fulfilled = models.IntegerField(default=0)
    lives_impacted = models.IntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Stats updated {self.updated_at}"

    class Meta:
        verbose_name = 'Platform Statistic'

class DailyAnalytics(models.Model):
    date = models.DateField(unique=True)
    total_donations = models.IntegerField(default=0)
    total_requests = models.IntegerField(default=0)
    requests_fulfilled = models.IntegerField(default=0)
    sos_requests = models.IntegerField(default=0)
    new_donors = models.IntegerField(default=0)
    units_collected = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Analytics — {self.date}"

    class Meta:
        ordering = ['-date']
        verbose_name = 'Daily Analytics'
        verbose_name_plural = 'Daily Analytics'


class DistrictAnalytics(models.Model):
    district = models.CharField(max_length=30, choices=KERALA_DISTRICTS)
    date = models.DateField()
    donations = models.IntegerField(default=0)
    requests = models.IntegerField(default=0)
    units_available = models.IntegerField(default=0)
    demand_level = models.CharField(
        max_length=10,
        choices=[('low','Low'),('medium','Medium'),('high','High')],
        default='low'
    )

    def __str__(self):
        return f"{self.district} — {self.date}"

    class Meta:
        unique_together = ['district', 'date']
        ordering = ['-date']
        verbose_name = 'District Analytics'
        

class ExternalFacility(models.Model):
    """
    Hospitals/blood banks fetched from OpenStreetMap and stored here by the
    `fetch_live_facilities` management command — NOT fetched live on every
    page view. A live per-request fetch to the free Overpass service proved
    too unreliable (frequent timeouts/overload); fetching in the background
    on a schedule and serving from our own database is instant and reliable
    regardless of that external service's mood at any given moment.
    """
    CATEGORY_CHOICES = [('hospital', 'Hospital'), ('bloodbank', 'Blood Bank')]

    osm_id      = models.CharField(max_length=40, unique=True)  # e.g. "node_123456"
    name        = models.CharField(max_length=200)
    category    = models.CharField(max_length=12, choices=CATEGORY_CHOICES)
    district    = models.CharField(max_length=30, choices=KERALA_DISTRICTS, blank=True)
    address     = models.CharField(max_length=300, blank=True)
    phone       = models.CharField(max_length=40, blank=True)
    email       = models.EmailField(blank=True)
    website     = models.URLField(max_length=300, blank=True)
    emergency   = models.CharField(max_length=40, blank=True)
    latitude    = models.FloatField(null=True, blank=True)
    longitude   = models.FloatField(null=True, blank=True)
    fetched_at  = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.category}, {self.district})"

    class Meta:
        ordering = ['name']
        verbose_name = 'External Facility (OSM)'
        verbose_name_plural = 'External Facilities (OSM)'


class ContactMessage(models.Model):
    STATUS_CHOICES = [
        ('new',        'New'),
        ('in_progress','In Progress'),
        ('resolved',   'Resolved'),
    ]

    name       = models.CharField(max_length=100)
    email      = models.EmailField()
    phone      = models.CharField(max_length=20, blank=True)
    subject    = models.CharField(max_length=100)
    district   = models.CharField(max_length=50, blank=True)
    message    = models.TextField()
    status     = models.CharField(max_length=15, choices=STATUS_CHOICES, default='new')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} — {self.subject}"

    class Meta:
        ordering = ['-created_at']