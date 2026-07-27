# 🩸 BloodLink – Smart Blood Bank Management System

**One Drop. Many Lives. One Keralam.**

BloodLink is a web-based Blood Donation Management System that connects **Donors**, **Hospitals**, **Blood Banks**, and **Administrators** on a single centralized platform — replacing slow, manual, phone-call-based coordination with real-time, role-based digital workflows.

---

## 📌 Table of Contents

- [Overview](#-overview)
- [Problem Statement](#-problem-statement)
- [Key Features](#-key-features)
- [User Roles](#-user-roles)
- [Tech Stack](#-tech-stack)
- [System Architecture](#-system-architecture)
- [Project Modules](#-project-modules)
- [Database Design](#-database-design)
- [Screenshots](#-screenshots)
- [Installation](#-installation)
- [Security Features](#-security-features)
- [Testing](#-testing)
- [Limitations](#-limitations)
- [Future Enhancements](#-future-enhancements)
- [References](#-references)
- [Author](#-author)

---

## 📖 Overview

Traditional blood donation coordination relies on phone calls, paper records, and manual communication — leading to delays, poor inventory visibility, and difficulty reaching eligible donors during emergencies.

**BloodLink** solves this by providing:
- Centralized donor management
- Real-time blood inventory tracking
- Hospital blood request management
- An **Emergency SOS** broadcast system
- Facility verification and district-level facility search
- An administrative dashboard for full platform oversight

Built with **Python (Django, MVT architecture)**, **HTML5/CSS3/Bootstrap 5/JavaScript**, and **SQLite**.

---

## ❗ Problem Statement

- Manual coordination between hospitals and blood banks causes delays
- Donors aren't informed quickly about urgent requirements
- Blood inventory is hard to monitor, leading to wastage
- Hospitals can't view live blood stock
- No centralized donor history or eligibility tracking
- Blood transfers between facilities lack proper tracking
- Limited facility verification and district-level monitoring

---

## ✨ Key Features

- 🔐 OTP-based registration & authentication
- 🔑 Secure **Forgot Password** flow — OTP sent to registered email (valid for 10 minutes), verified before setting a new password
- 🤖 Google **reCAPTCHA** integration to block bots and automated form abuse
- 🧑‍🤝‍🧑 Role-based access control (Donor / Hospital / Blood Bank / Admin)
- 🩸 Unit-level blood inventory management with expiry tracking
- 🚨 Emergency SOS with automatic donor matching & notifications
- 📍 Live donor tracking (donor → hospital route & ETA)
- 🔄 Blood transfer management between blood banks and hospitals
- 🪪 Digital **Donor Passport** with QR code & reliability score
- 🏥 Facility Locator with map view & directions — powered by **OpenStreetMap (Overpass API)** for district-based hospital/blood bank search
- 📊 Analytics dashboard for donations and requests
- 🛡️ Administrator panel for facility verification & system monitoring

---

## 👥 User Roles

| Role | Capabilities |
|---|---|
| **Donor** | Register, manage profile & availability, respond to SOS, track donation history, view Donor Passport |
| **Hospital** | Register (admin-approved), create blood requests, raise Emergency SOS, track donor/transfer status |
| **Blood Bank** | Register (admin-approved), manage inventory, monitor expiry, process transfers |
| **Administrator** | Verify hospitals/blood banks, manage users, monitor SOS alerts & donations, manage system settings |

---

## 🛠 Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.x |
| Framework | Django 4.2.14 (MVT Architecture) |
| Frontend | HTML5, CSS3, Bootstrap 5, JavaScript |
| Maps & Facility Search | OpenStreetMap + Overpass API (via Leaflet.js) |
| Database | SQLite (Django ORM) |
| IDE | Visual Studio Code |
| Version Control | Git |
| OS | Windows / Linux |

---

## 🏗 System Architecture

BloodLink follows a **three-layer architecture**:

1. **Presentation Layer** — HTML5, CSS3, Bootstrap 5, JavaScript (responsive dashboards, forms, client-side validation)
2. **Application Layer** — Python/Django (business logic, role-based access, authentication, SOS handling)
3. **Database Layer** — Django ORM + SQLite (accounts, inventory, requests, notifications)

Requests flow through Django's standard cycle: **URL → View → Model → Template**.

---

## 🧩 Project Modules

Each module is implemented as an independent Django app:

- `accounts` – Registration, OTP verification, login, password recovery
- `donor` – Profile, availability, donation history, Donor Passport
- `hospital` – Profile, blood request creation & tracking
- `bloodbank` – Inventory management, expiry monitoring, transfers
- `emergency` – SOS requests & donor matching
- `notifications` – In-app alerts and delivery
- `analytics` – Dashboard statistics & reports
- `facility_locator` – District-based facility search with map view & directions using OpenStreetMap (Overpass API)
- `bl_admin` – Facility verification, user management, monitoring
- `core` – Shared models, utilities, common functions

---

## 🗄 Database Design

| Table | Purpose |
|---|---|
| User / Account | Authentication, role, email, verification |
| DonorProfile | Blood group, availability, donation history |
| HospitalProfile | Hospital details & verification status |
| BloodBankProfile | Blood bank details & verification status |
| BloodInventory | Blood group, quantity, collection/expiry date, status |
| BloodRequest | Hospital requests with priority & status |
| EmergencySOS | Emergency requests and details |
| Transfer | Blood transfer records between facilities |
| Notification | User notifications, read/unread status |
| DonationHistory | Donation records, appointments, status |

---

## 🖼 Screenshots

### Landing Page
![Landing Page](landing.png)

### Facility Locator
![Facility Locator](facilities.png)

### Login
![Login](login.png)

### OTP Verification
![OTP Verification](otp.png)

### Registration
![Registration](register.png)

### Donor Dashboard
![Donor Dashboard](donar.png)

### Donor Passport
![Donor Passport](passport.png)

### Hospital Dashboard
![Hospital Dashboard](hospital.png)

### Blood Bank Dashboard
![Blood Bank Dashboard](bloodbank.png)

### System Administration Panel
![Admin Panel](admin.png)

Pages included in the project: Landing Page, Facility Locator (District Selection & Listing), Login, Forgot Password, OTP Verification, Registration, Donor Dashboard, Donor Passport, Emergency SOS Form, Hospital Dashboard, Live Donor Tracking, Blood Bank Dashboard, Blood Transfer Interface, and the System Administration Panel.

---

## ⚙️ Installation

```bash
# Clone the repository
git clone https://github.com/<your-username>/bloodlink.git
cd bloodlink

# Create and activate a virtual environment
python -m venv venv
source venv/bin/activate      # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Apply migrations
python manage.py migrate

# Create a superuser (for bl_admin access)
python manage.py createsuperuser

# Run the development server
python manage.py runserver
```

Then visit `http://127.0.0.1:8000/` in your browser.

> **Note:** Update `requirements.txt` to match your actual installed packages (e.g. `Django==4.2.14`).

---

## 🔒 Security Features

- Secure password hashing
- OTP-based email verification
- **Forgot Password / Reset Password flow** — user enters registered email → BloodLink emails a 6-digit OTP (valid for **10 minutes**) → OTP is verified → user sets a new password
- **Google reCAPTCHA** on forms to prevent bot submissions and automated abuse
- CSRF protection
- Session-based authentication
- Role-based access control
- Login attempt monitoring & temporary lockout
- Server-side input validation
- SQL injection prevention (via Django ORM)

---

## 🧪 Testing

The system was validated using:

- **Functional Testing** – all modules (Accounts, Donor, Hospital, Blood Bank, SOS, Notifications, Facility Locator, bl_admin)
- **Integration Testing** – e.g. SOS → donor notification, transfers → request status updates
- **System Testing** – full flow from registration to request fulfillment
- **User Acceptance Testing (UAT)** – tested from each role's perspective
- **Security Testing** – CSRF, SQL injection, unauthorized access, session timeout, password encryption

All functional, integration, and security test cases passed successfully.

---

## ⚠️ Limitations

- SQLite is used for development only (not production-scale)
- Live GPS tracking is not fully implemented (location-based, not real-time GPS)
- SMS/WhatsApp notifications unavailable (in-app only)
- No native mobile application
- Facility verification is manual
- Cloud deployment not yet implemented

---

## 🚀 Future Enhancements

- Cloud deployment with PostgreSQL
- Background task processing with Celery + Redis
- Android & iOS mobile apps
- SMS/WhatsApp notification integration
- Google Maps integration for accurate live tracking
- Automated hospital/blood bank verification
- AI-based blood demand prediction
- Community awareness & donor campaign features

---

## 📚 References

**Official Documentation**
- [Django Documentation](https://docs.djangoproject.com/)
- [Python Documentation](https://docs.python.org/3/)
- [Bootstrap 5 Documentation](https://getbootstrap.com/)
- [MDN Web Docs](https://developer.mozilla.org/)
- [SQLite Documentation](https://www.sqlite.org/docs.html)
- [Leaflet.js Documentation](https://leafletjs.com/)
- [OpenStreetMap Documentation](https://wiki.openstreetmap.org/)

**Books**
- Mark Lutz – *Learning Python*
- William S. Vincent – *Django for Beginners*
- Ian Sommerville – *Software Engineering*
- Roger S. Pressman – *Software Engineering: A Practitioner's Approach*
