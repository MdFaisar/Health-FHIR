"""
AI Health Summary Routes
POST /ai/summary/{patient_id} - Generate AI summary of patient health data
Uses Claude API (or mock if not configured)
"""
import os
import json
from fastapi import APIRouter, HTTPException, status, Depends
from datetime import datetime
import httpx

from services.auth_service import get_current_user
from services.consent_service import check_consent
from firebase_config import db, COLLECTIONS

router = APIRouter()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")


async def verify_access(patient_id: str, current_user: dict):
    """Verify that the requester has access to patient data."""
    user_id = current_user["sub"]
    role = current_user["role"]
    
    if role == "patient" and user_id != patient_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    if role == "doctor":
        has_consent = await check_consent(patient_id, user_id)
        if not has_consent:
            raise HTTPException(status_code=403, detail="No active consent from this patient")


@router.post("/summary/{patient_id}")
async def generate_summary(
    patient_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Generate an AI-powered health summary for a patient."""
    await verify_access(patient_id, current_user)
    
    # Fetch patient data
    patient_doc = db.collection(COLLECTIONS["users"]).document(patient_id).get()
    if not patient_doc.exists:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    patient_data = patient_doc.to_dict()
    patient_data.pop("password_hash", None)
    
    # Fetch health records
    records_docs = list(
        db.collection(COLLECTIONS["records"])
        .where("patient_id", "==", patient_id)
        .where("is_active", "==", True)
        .stream()
    )
    
    records = []
    for doc in records_docs:
        r = doc.to_dict()
        r["record_id"] = doc.id
        records.append(r)
    
    # Generate summary
    if ANTHROPIC_API_KEY:
        summary = await generate_ai_summary(patient_data, records)
    else:
        summary = generate_mock_summary(patient_data, records)
    
    return summary


async def generate_ai_summary(patient_data: dict, records: list) -> dict:
    """Call Claude API to generate health summary."""
    prompt = f"""You are a medical AI assistant. Analyze this patient's health data and provide a concise summary.

Patient Profile:
- Name: {patient_data.get('name', 'Unknown')}
- DOB: {patient_data.get('date_of_birth', 'Unknown')}
- Blood Type: {patient_data.get('blood_type', 'Unknown')}
- Allergies: {', '.join(patient_data.get('allergies', []))}
- Chronic Conditions: {', '.join(patient_data.get('chronic_conditions', []))}

Health Records ({len(records)} total):
{json.dumps([{
    'title': r.get('title'),
    'type': r.get('record_type'),
    'date': r.get('date'),
    'content': r.get('content'),
    'notes': r.get('notes')
} for r in records[:10]], indent=2)}

Respond ONLY with a JSON object (no markdown) with these exact fields:
{{
  "summary": "2-3 sentence overall health summary",
  "conditions": ["list of identified conditions"],
  "risks": ["list of health risks or concerns"],
  "key_observations": ["list of important observations from records"]
}}"""
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 1000,
                "messages": [{"role": "user", "content": prompt}],
            }
        )
        
        if response.status_code != 200:
            return generate_mock_summary(patient_data, records)
        
        data = response.json()
        text = data["content"][0]["text"]
        
        try:
            parsed = json.loads(text)
        except:
            # Strip markdown if present
            text = text.replace("```json", "").replace("```", "").strip()
            parsed = json.loads(text)
        
        return {
            "patient_id": patient_data.get("uid", ""),
            "generated_at": datetime.utcnow().isoformat(),
            "ai_powered": True,
            **parsed
        }


def generate_mock_summary(patient_data: dict, records: list) -> dict:
    """Generate a mock summary when AI API is not available."""
    conditions = list(patient_data.get("chronic_conditions", []))
    allergies = patient_data.get("allergies", [])
    
    # Analyze records for conditions
    record_types = {}
    for r in records:
        rt = r.get("record_type", "other")
        record_types[rt] = record_types.get(rt, 0) + 1
    
    # Build summary from available data
    name = patient_data.get("name", "The patient")
    blood_type = patient_data.get("blood_type", "Unknown")
    
    summary = f"{name} has {len(records)} health records on file."
    if conditions:
        summary += f" Known conditions include: {', '.join(conditions)}."
    if allergies:
        summary += f" Allergies noted: {', '.join(allergies)}."
    
    risks = []
    if allergies:
        risks.append(f"Allergic reactions: {', '.join(allergies)}")
    if "diabetes" in " ".join(conditions).lower():
        risks.append("Requires regular blood glucose monitoring")
    if "hypertension" in " ".join(conditions).lower():
        risks.append("Cardiovascular risk - monitor blood pressure")
    if not risks:
        risks.append("No significant immediate risk factors identified from available data")
    
    key_observations = [
        f"Blood type: {blood_type}",
        f"Total records: {len(records)}",
        f"Lab results on file: {record_types.get('lab_result', 0)}",
        f"Prescriptions on file: {record_types.get('prescription', 0)}",
    ]
    
    if conditions:
        key_observations.append(f"Managing {len(conditions)} chronic condition(s)")
    
    return {
        "patient_id": patient_data.get("uid", ""),
        "generated_at": datetime.utcnow().isoformat(),
        "ai_powered": False,
        "summary": summary,
        "conditions": conditions if conditions else ["No chronic conditions recorded"],
        "risks": risks,
        "key_observations": [obs for obs in key_observations if obs],
    }