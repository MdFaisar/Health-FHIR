# HealthLink — Healthcare Interoperability Platform

A full-stack healthcare platform enabling **secure, consent-based sharing** of patient records across providers using **FHIR R4** standards.

---

## 🏗️ Architecture

```
healthcare-app/
├── backend/                  # FastAPI Python backend
│   ├── main.py               # App entry point
│   ├── firebase_config.py    # Firebase Admin SDK setup
│   ├── seed_data.py          # Sample data seeder
│   ├── requirements.txt
│   ├── render.yaml           # Render.com deployment config
│   ├── routes/
│   │   ├── auth.py           # POST /auth/register, /auth/login
│   │   ├── patient.py        # GET/POST /patient/*
│   │   ├── doctor.py         # GET /doctor/*
│   │   ├── consent.py        # POST /consent/grant, /revoke
│   │   ├── fhir.py           # GET /fhir/patient/{id}, /bundle/{id}
│   │   └── ai_summary.py     # POST /ai/summary/{id}
│   ├── models/
│   │   └── schemas.py        # Pydantic request/response models
│   └── services/
│       ├── auth_service.py   # JWT creation & validation
│       ├── consent_service.py # Consent business logic
│       └── fhir_service.py   # FHIR R4 resource builders
│
└── frontend/                 # React frontend
    ├── src/
    │   ├── App.js            # Router with protected routes
    │   ├── index.js
    │   ├── index.css         # Tailwind + custom design tokens
    │   ├── api/index.js      # Axios client with JWT interceptors
    │   ├── context/
    │   │   └── AuthContext.js # Global auth state
    │   ├── pages/
    │   │   ├── Login.js
    │   │   ├── Register.js
    │   │   ├── PatientDashboard.js
    │   │   ├── DoctorDashboard.js
    │   │   ├── ConsentPage.js
    │   │   ├── RecordsPage.js
    │   │   ├── FHIRViewer.js
    │   │   └── AISummary.js
    │   └── components/
    │       └── Navbar.js
    ├── public/index.html
    ├── package.json
    ├── tailwind.config.js
    └── vercel.json
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Node.js 18+
- Firebase project with Firestore enabled
- (Optional) Anthropic API key for AI summaries

---

## 1. Firebase Setup

1. Go to [Firebase Console](https://console.firebase.google.com)
2. Create a new project
3. Enable **Firestore Database** (start in test mode)
4. Go to **Project Settings → Service Accounts**
5. Click **Generate new private key** → download `serviceAccount.json`
6. Place `serviceAccount.json` in the `backend/` folder

**Firestore Collections** (auto-created on first use):
- `users` — patient and doctor accounts
- `health_records` — medical records
- `consents` — consent grants/revocations
- `audit_logs` — access audit trail

---

## 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your values

# Run development server
uvicorn main:app --reload --port 8000
```

API docs available at: http://localhost:8000/docs

**Seed sample data:**
```bash
python seed_data.py
```

---

## 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Configure environment
cp .env.example .env
# Set REACT_APP_API_URL=http://localhost:8000

# Start development server
npm start
```

App opens at: http://localhost:3000

---

## 🔐 Authentication Flow

```
User registers/logs in
       ↓
Backend validates credentials
       ↓
JWT token issued (24hr expiry)
       ↓
Frontend stores token in localStorage
       ↓
All API calls include: Authorization: Bearer <token>
       ↓
Backend validates JWT on every request
```

---

## 🛡️ Consent Flow

```
Patient → Grant Access → Select Doctor → Confirm
                ↓
    Consent stored in Firestore
                ↓
Doctor can now access patient records
                ↓
    Every access checked: check_consent(patient_id, doctor_id)
                ↓
Patient → Revoke Access → Doctor blocked immediately
                ↓
    Audit log created for every event
```

---

## 📋 API Reference

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/register` | Register patient or doctor |
| POST | `/auth/login` | Login, receive JWT |

### Patient
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/patient/profile` | Patient | Get profile |
| PUT | `/patient/profile` | Patient | Update profile |
| POST | `/patient/upload` | Patient | Upload health record |
| GET | `/patient/records` | Patient | List all records |
| DELETE | `/patient/records/{id}` | Patient | Delete record |
| GET | `/patient/consents` | Patient | List consents |
| GET | `/patient/stats` | Patient | Dashboard stats |
| GET | `/patient/audit` | Patient | Audit trail |

### Doctor
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/doctor/patients` | Doctor | List accessible patients |
| GET | `/doctor/patients/{id}` | Doctor + Consent | Patient profile |
| GET | `/doctor/patients/{id}/records` | Doctor + Consent | Patient records |
| GET | `/doctor/search?q=` | Doctor | Search patients |

### Consent
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/consent/grant` | Patient | Grant access to doctor |
| POST | `/consent/revoke` | Patient | Revoke doctor access |
| GET | `/consent/list` | Patient | All consents |
| GET | `/consent/audit` | Patient | Audit trail |
| GET | `/consent/doctors` | Any | List all doctors |

### FHIR R4
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/fhir/patient/{id}` | Patient/Doctor+Consent | FHIR Patient resource |
| GET | `/fhir/observation/{id}` | Patient/Doctor+Consent | FHIR Observation |
| GET | `/fhir/medication/{id}` | Patient/Doctor+Consent | FHIR MedicationStatement |
| GET | `/fhir/bundle/{id}` | Patient/Doctor+Consent | Full FHIR Bundle |
| GET | `/fhir/metadata` | Public | CapabilityStatement |

### AI
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/ai/summary/{id}` | Patient/Doctor+Consent | Generate AI health summary |

---

## 🌐 Deployment

### Backend → Render.com

1. Push backend code to GitHub
2. Create new **Web Service** on [Render](https://render.com)
3. Connect GitHub repo, set root directory to `backend/`
4. Set environment variables:
   ```
   JWT_SECRET_KEY=<strong-random-string>
   PASSWORD_SALT=<strong-random-string>
   FIREBASE_SERVICE_ACCOUNT_JSON=<paste entire JSON as string>
   ANTHROPIC_API_KEY=<your-key>  # optional
   ```
5. Deploy → note your backend URL

### Frontend → Vercel

1. Push frontend code to GitHub
2. Import project on [Vercel](https://vercel.com)
3. Set root directory to `frontend/`
4. Set environment variable:
   ```
   REACT_APP_API_URL=https://your-backend.onrender.com
   ```
5. Deploy

---

## 🧪 Test Credentials (after seeding)

| Role | Email | Password |
|------|-------|----------|
| Patient | patient@demo.com | demo123 |
| Doctor | doctor@demo.com | demo123 |
| Patient 2 | patient2@demo.com | demo123 |

The seeder creates:
- 5 sample health records (lab, prescription, diagnosis, imaging, vitals)
- Active consent from patient → doctor

---

## 🔑 Security Features

- ✅ JWT authentication with 24hr expiry
- ✅ Password hashing with HMAC-SHA256
- ✅ Role-based access control (patient/doctor)
- ✅ Consent validation on every protected endpoint
- ✅ Audit trail for all consent events and data access
- ✅ Auto-expiry of time-limited consents
- ✅ CORS configuration
- ✅ Security headers (via Vercel config)

---

## 📦 Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18, React Router 6, Tailwind CSS |
| Backend | FastAPI, Python 3.10+ |
| Database | Firebase Firestore |
| Auth | JWT (PyJWT) |
| FHIR | Custom FHIR R4 builder |
| AI | Anthropic Claude API (with mock fallback) |
| Frontend Deploy | Vercel |
| Backend Deploy | Render.com |