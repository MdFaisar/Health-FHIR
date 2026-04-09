"""
Seed Script - Populates Firebase with sample test data
Run: python seed_data.py
"""
import asyncio
import httpx
import json

BASE_URL = "http://localhost:8000"

SAMPLE_USERS = [
    {
        "email": "patient@demo.com",
        "password": "demo123",
        "name": "Alex Johnson",
        "role": "patient",
        "date_of_birth": "1988-04-15",
        "blood_type": "O+",
    },
    {
        "email": "doctor@demo.com",
        "password": "demo123",
        "name": "Sarah Williams",
        "role": "doctor",
        "specialty": "General Practice",
        "license_number": "MED-2024-001234",
    },
    {
        "email": "patient2@demo.com",
        "password": "demo123",
        "name": "Maria Garcia",
        "role": "patient",
        "date_of_birth": "1975-09-23",
        "blood_type": "A+",
    },
]

SAMPLE_RECORDS = [
    {
        "title": "Complete Blood Count",
        "record_type": "lab_result",
        "content": {
            "hemoglobin": "14.2 g/dL",
            "wbc": "7.2 K/uL",
            "platelets": "245 K/uL",
            "hematocrit": "42%",
            "value": "All values within normal limits"
        },
        "date": "2024-01-15",
        "provider": "City Lab Services",
        "notes": "Annual CBC - all values within normal range",
    },
    {
        "title": "Metformin 500mg",
        "record_type": "prescription",
        "content": {
            "medication_name": "Metformin",
            "dosage": "500mg",
            "frequency": 2,
            "route": "oral",
            "value": "Twice daily with meals"
        },
        "date": "2024-02-01",
        "provider": "Dr. Sarah Williams",
        "notes": "For type 2 diabetes management. Monitor blood glucose.",
    },
    {
        "title": "Type 2 Diabetes Mellitus",
        "record_type": "diagnosis",
        "content": {
            "icd_code": "E11.9",
            "severity": "Moderate",
            "value": "Newly diagnosed Type 2 Diabetes Mellitus",
            "hba1c": "7.8%"
        },
        "date": "2024-02-01",
        "provider": "General Hospital",
        "notes": "Lifestyle modification and medication initiated.",
    },
    {
        "title": "Chest X-Ray",
        "record_type": "imaging",
        "content": {
            "modality": "X-Ray",
            "body_part": "Chest",
            "findings": "Clear lung fields, no acute cardiopulmonary process",
            "value": "Normal"
        },
        "date": "2024-03-10",
        "provider": "Radiology Center",
        "notes": "Routine pre-operative screening. Normal findings.",
    },
    {
        "title": "Blood Pressure Reading",
        "record_type": "vital_signs",
        "content": {
            "systolic": "128",
            "diastolic": "82",
            "pulse": "72",
            "unit": "mmHg",
            "value": "128/82 mmHg - Slightly elevated"
        },
        "date": "2024-03-15",
        "provider": "Self-measured",
        "notes": "Home monitoring. Slightly above normal range.",
    },
]


async def seed():
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
        print("🌱 Seeding Healthcare Interoperability Platform...\n")

        tokens = {}
        user_ids = {}

        # Register users
        for user in SAMPLE_USERS:
            try:
                res = await client.post("/auth/register", json=user)
                if res.status_code in (200, 201):
                    data = res.json()
                    tokens[user["email"]] = data["access_token"]
                    user_ids[user["email"]] = data["user_id"]
                    print(f"✅ Registered {user['role']}: {user['email']} (ID: {data['user_id']})")
                else:
                    # Try login if already exists
                    res = await client.post("/auth/login", json={
                        "email": user["email"], "password": user["password"]
                    })
                    if res.status_code == 200:
                        data = res.json()
                        tokens[user["email"]] = data["access_token"]
                        user_ids[user["email"]] = data["user_id"]
                        print(f"🔄 Already exists, logged in: {user['email']}")
            except Exception as e:
                print(f"❌ Failed to register {user['email']}: {e}")

        print()

        # Upload records for patient 1
        patient_token = tokens.get("patient@demo.com")
        if patient_token:
            headers = {"Authorization": f"Bearer {patient_token}"}
            for record in SAMPLE_RECORDS:
                try:
                    res = await client.post("/patient/upload", json=record, headers=headers)
                    if res.status_code == 201:
                        print(f"📄 Uploaded record: {record['title']}")
                    else:
                        print(f"⚠️  Failed to upload {record['title']}: {res.text}")
                except Exception as e:
                    print(f"❌ Error uploading {record['title']}: {e}")

        print()

        # Grant consent from patient 1 to doctor
        doctor_id = user_ids.get("doctor@demo.com")
        if patient_token and doctor_id:
            headers = {"Authorization": f"Bearer {patient_token}"}
            try:
                res = await client.post("/consent/grant", json={"doctor_id": doctor_id}, headers=headers)
                if res.status_code == 200:
                    print(f"🔐 Consent granted: patient@demo.com → doctor@demo.com")
                else:
                    print(f"⚠️  Consent grant failed: {res.text}")
            except Exception as e:
                print(f"❌ Consent error: {e}")

        print("\n" + "="*50)
        print("✨ Seeding complete!")
        print("\nTest credentials:")
        print("  Patient:  patient@demo.com / demo123")
        print("  Doctor:   doctor@demo.com / demo123")
        print("  Patient2: patient2@demo.com / demo123")
        print("\nUser IDs:")
        for email, uid in user_ids.items():
            print(f"  {email}: {uid}")


if __name__ == "__main__":
    asyncio.run(seed())