// ============================================================
// BLOODLINK — Main JavaScript
// Enterprise Blood Bank Management System
// ============================================================

document.addEventListener('DOMContentLoaded', function () {

    // ---- KERALA MAP INITIALIZATION ----
    initKeralaMap();

    // ---- COUNTER ANIMATION ----
    animateCounters();

    // ---- NAVBAR SCROLL EFFECT ----
    initNavbarScroll();

    // ---- AUTO DISMISS ALERTS ----
    autoDismissAlerts();

});

function getCsrfToken() {
  const el = document.querySelector('[name=csrfmiddlewaretoken]');
  return el ? el.value : '';
}

// ---- KERALA LEAFLET MAP ----
function initKeralaMap() {
    const mapEl = document.getElementById('kerala-map');
    if (!mapEl) return;

    const map = L.map('kerala-map', {
        center: [10.5, 76.5],
        zoom: 7,
        zoomControl: true,
        attributionControl: false,
        scrollWheelZoom: false,
    });

    // Dark tile layer
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '',
        maxZoom: 18,
    }).addTo(map);

    // Kerala district data with approximate coordinates
    const districts = window.BLOODLINK_MAP_DATA || [];

    const statusColors = {
        'good': '#22C55E',
        'medium': '#F59E0B',
        'critical': '#E53935',
        'no_data': '#64748B',
        'unknown': '#475569',
    };
    const statusLabels = {
        'good': 'GOOD',
        'medium': 'MEDIUM',
        'critical': 'CRITICAL',
        'no_data': 'NO DATA YET',
        'unknown': 'UNKNOWN',
    };

    districts.forEach(function (d) {
        const color = statusColors[d.status] || statusColors['unknown'];

        const marker = L.circleMarker([d.lat, d.lng], {
            radius: 14,
            fillColor: color,
            color: 'rgba(255,255,255,0.3)',
            weight: 2,
            opacity: 1,
            fillOpacity: 0.85,
        }).addTo(map);

        marker.bindPopup(`
            <div style="font-family:Inter,sans-serif;min-width:160px;">
                <div style="font-weight:700;font-size:0.9rem;color:#fff;margin-bottom:6px;">
                    📍 ${d.name}
                </div>
                <div style="font-size:0.78rem;color:#94A3B8;margin-bottom:4px;">
                    Status: <span style="color:${color};font-weight:600;">${statusLabels[d.status] || d.status.toUpperCase()}</span>
                </div>
                <div style="font-size:0.78rem;color:#94A3B8;">
                    Units Available: <strong style="color:#fff;">${d.units}</strong>
                </div>
            </div>
        `, {
            maxWidth: 220,
            className: 'bl-popup',
        });

        // Pulse ring for critical
        if (d.status === 'critical') {
            L.circleMarker([d.lat, d.lng], {
                radius: 20,
                fillColor: 'transparent',
                color: '#E53935',
                weight: 1.5,
                opacity: 0.4,
                fillOpacity: 0,
                className: 'critical-pulse',
            }).addTo(map);
        }
    });
}


// ---- COUNTER ANIMATION ----
function animateCounters() {
    const counters = document.querySelectorAll('[data-count]');
    if (!counters.length) return;

    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                const el = entry.target;
                const target = parseInt(el.getAttribute('data-count'));
                animateNumber(el, target);
                observer.unobserve(el);
            }
        });
    }, { threshold: 0.5 });

    counters.forEach(counter => observer.observe(counter));
}

function animateNumber(el, target) {
    let current = 0;
    const duration = 1800;
    const step = target / (duration / 16);

    const timer = setInterval(() => {
        current += step;
        if (current >= target) {
            current = target;
            clearInterval(timer);
        }
        el.textContent = Math.floor(current).toLocaleString('en-IN');
    }, 16);
}


// ---- NAVBAR SCROLL ----
function initNavbarScroll() {
    const navbar = document.querySelector('.bl-navbar');
    if (!navbar) return;

    window.addEventListener('scroll', () => {
        if (window.scrollY > 60) {
            navbar.style.background = 'rgba(8, 17, 32, 0.98)';
            navbar.style.boxShadow = '0 4px 20px rgba(0,0,0,0.5)';
        } else {
            navbar.style.background = 'rgba(8, 17, 32, 0.95)';
            navbar.style.boxShadow = 'none';
        }
    });
}


// ---- AUTO DISMISS ALERTS ----
function autoDismissAlerts() {
    const alerts = document.querySelectorAll('.bl-alert-auto');
    alerts.forEach(alert => {
        setTimeout(() => {
            alert.style.opacity = '0';
            alert.style.transition = 'opacity 0.4s ease';
            setTimeout(() => alert.remove(), 400);
        }, 4000);
    });
}


// ---- BLOOD FIND FORM ----
const findBloodForm = document.getElementById('find-blood-form');
if (findBloodForm) {
    findBloodForm.addEventListener('submit', function (e) {
        e.preventDefault();
        const btn = this.querySelector('button[type=submit]');
        btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Searching...';
        btn.disabled = true;

        setTimeout(() => {
            btn.innerHTML = '<i class="bi bi-search me-2"></i>Search Now';
            btn.disabled = false;
            // TODO: AJAX call to search endpoint
        }, 1500);
    });
}
