"""
Fetches hospital & blood bank data from OpenStreetMap and stores it in the
ExternalFacility table — run this manually or on a schedule (e.g. once a
day via Windows Task Scheduler / cron), NOT on every page view.

Usage:
    python manage.py fetch_live_facilities
    python manage.py fetch_live_facilities --district=ernakulam   (just one)
    python manage.py fetch_live_facilities --retry-failed         (only redo
        districts that failed last run — reads failures from a marker file)
"""
import time
import requests
from django.core.management.base import BaseCommand
from core.models import ExternalFacility

OVERPASS_MIRRORS = [
    'https://overpass.kumi.systems/api/interpreter',
    'https://overpass.private.coffee/api/interpreter',
    'https://overpass-api.de/api/interpreter',
]

HEADERS = {
    'User-Agent': 'BloodLinkKerala/1.0 (Blood bank management platform; contact: testfidhu@gmail.com)'
}

DISTRICT_CENTERS = {
    'thiruvananthapuram': (8.5241, 76.9366),
    'kollam':              (8.8932, 76.6141),
    'pathanamthitta':      (9.2648, 76.7870),
    'alappuzha':           (9.4981, 76.3388),
    'kottayam':            (9.5916, 76.5222),
    'idukki':              (9.8560, 76.9700),
    'ernakulam':           (9.9312, 76.2673),
    'thrissur':            (10.5276, 76.2144),
    'palakkad':            (10.7867, 76.6548),
    'malappuram':          (11.0730, 76.0740),
    'kozhikode':           (11.2588, 75.7804),
    'wayanad':             (11.6854, 76.1320),
    'kannur':              (11.8745, 75.3704),
    'kasaragod':           (12.4996, 74.9869),
}
RADIUS_DEG = 0.4

# How many times to retry the FULL mirror list for one query before giving up
MAX_ROUNDS = 3
ROUND_BACKOFF_SECS = 5


class OverpassFetchError(Exception):
    """Raised when every mirror failed for every retry round — a real
    failure, not 'zero facilities exist here'."""


def overpass_query(query, label):
    """
    Try each mirror, and retry the whole mirror list a few times with
    backoff before giving up. Raises OverpassFetchError instead of
    silently returning an empty result, so callers can tell 'fetch failed'
    apart from 'genuinely zero results'.
    """
    last_error = None
    for round_num in range(1, MAX_ROUNDS + 1):
        for base in OVERPASS_MIRRORS:
            try:
                r = requests.get(base, params={'data': query}, headers=HEADERS, timeout=90)
                if not r.ok:
                    last_error = f'{base} returned HTTP {r.status_code}'
                    continue
                data = r.json()
                # Overpass sometimes answers 200 OK with an error/remark body
                # instead of 'elements' (e.g. rate-limited/overloaded) — treat
                # that as a failure too, not as "0 facilities".
                if 'elements' not in data:
                    last_error = f'{base} returned no "elements" key: {str(data)[:200]}'
                    continue
                return data
            except requests.RequestException as e:
                last_error = f'{base} raised {e}'
                continue
        if round_num < MAX_ROUNDS:
            time.sleep(ROUND_BACKOFF_SECS)

    raise OverpassFetchError(f'{label}: all mirrors failed after {MAX_ROUNDS} rounds — last error: {last_error}')


def parse_and_save(elements, category, district):
    saved = 0
    for el in elements:
        tags = el.get('tags') or {}
        name = tags.get('name')
        if not name or len(name) < 3:
            continue

        osm_id = f"{el.get('type')}_{el.get('id')}"
        address = ', '.join(filter(None, [
            tags.get('addr:street'), tags.get('addr:city'), tags.get('addr:district')
        ])) or tags.get('addr:full') or ''

        lat = el.get('lat') or (el.get('center') or {}).get('lat')
        lon = el.get('lon') or (el.get('center') or {}).get('lon')

        ExternalFacility.objects.update_or_create(
            osm_id=osm_id,
            defaults={
                'name'      : name,
                'category'  : category,
                'district'  : district,
                'address'   : address,
                'phone'     : tags.get('phone') or tags.get('contact:phone') or '',
                'email'     : tags.get('email') or tags.get('contact:email') or '',
                'website'   : tags.get('website') or tags.get('contact:website') or '',
                'emergency' : tags.get('emergency') or '',
                'latitude'  : lat,
                'longitude' : lon,
            }
        )
        saved += 1
    return saved


class Command(BaseCommand):
    help = 'Fetch hospital/blood bank data from OpenStreetMap and store it locally (run in the background, not per-request)'

    def add_arguments(self, parser):
        parser.add_argument('--district', type=str, default=None, help='Fetch just one district instead of all 14')

    def handle(self, *args, **options):
        only_district = options.get('district')
        districts = [only_district] if only_district else list(DISTRICT_CENTERS.keys())

        total_saved = 0
        failed_districts = []

        for district in districts:
            center = DISTRICT_CENTERS.get(district)
            if not center:
                self.stdout.write(self.style.WARNING(f'Unknown district: {district}, skipping'))
                continue

            lat, lon = center
            r = RADIUS_DEG
            bb = f'{lat-r},{lon-r},{lat+r},{lon+r}'

            self.stdout.write(f'Fetching {district}...')

            hospital_q = ('[out:json][timeout:60];(node["amenity"="hospital"](' + bb + ');'
                          'way["amenity"="hospital"](' + bb + ');'
                          'node["healthcare"="hospital"](' + bb + '););out center;')
            bloodbank_q = ('[out:json][timeout:60];(node["amenity"="blood_bank"](' + bb + ');'
                           'way["amenity"="blood_bank"](' + bb + ');node["healthcare"="blood_bank"](' + bb + ');'
                           'node["blood_bank"="yes"](' + bb + '););out center;')

            district_failed = False

            try:
                hospital_data = overpass_query(hospital_q, f'{district} hospitals')
                saved_h = parse_and_save(hospital_data.get('elements', []), 'hospital', district)
            except OverpassFetchError as e:
                self.stdout.write(self.style.ERROR(f'  {e}'))
                saved_h = None
                district_failed = True

            try:
                bloodbank_data = overpass_query(bloodbank_q, f'{district} blood banks')
                saved_b = parse_and_save(bloodbank_data.get('elements', []), 'bloodbank', district)
            except OverpassFetchError as e:
                self.stdout.write(self.style.ERROR(f'  {e}'))
                saved_b = None
                district_failed = True

            if district_failed:
                failed_districts.append(district)

            h_txt = f'{saved_h} hospitals' if saved_h is not None else 'FAILED (kept old data)'
            b_txt = f'{saved_b} blood banks' if saved_b is not None else 'FAILED (kept old data)'
            total_saved += (saved_h or 0) + (saved_b or 0)
            style = self.style.WARNING if district_failed else self.style.SUCCESS
            self.stdout.write(style(f'  {district}: {h_txt}, {b_txt} saved'))

            # Be a polite citizen of the free service — small pause between districts
            time.sleep(2)

        self.stdout.write(self.style.SUCCESS(f'\nDone. {total_saved} facilities saved/updated total.'))
        if failed_districts:
            self.stdout.write(self.style.ERROR(
                f'\n⚠ {len(failed_districts)} district(s) had a fetch failure and were NOT overwritten '
                f'with false zeros — old data (if any) was left untouched: {", ".join(failed_districts)}\n'
                f'Re-run for just those, e.g.:\n'
                + '\n'.join(f'  python manage.py fetch_live_facilities --district={d}' for d in failed_districts)
            ))
