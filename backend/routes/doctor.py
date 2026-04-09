"""
Doctor Routes
GET /doctor/patients           - List patients who granted access
GET /doctor/patients/{id}      - Get patient profile (consent required)
GET /doctor/patients/{id}/records - Get patient records (consent required)
GET /doctor/search             - Search across accessible patients
"""
from fastapi import APIRouter, HTTPException, status, Depends, Query
from typing import Optional

from services.auth_service import require_doctor
from services.consent_service import get_doctor_patients, check_consent, log_audit
from firebase_config import db, COLLECTIONS

router = APIRouter()


@router.get("/patients")
async def get_accessible_patients(current_user: dict = Depends(require_doctor)):
    """Get list of patients who have granted access to this doctor."""
    doctor_id = current_user["sub"]
    patient_ids = await get_doctor_patients(doctor_id)
    
    patients = []
    for pid in patient_ids:
        doc = db.collection(COLLECTIONS["users"]).document(pid).get()
        if doc.exists:
            data = doc.to_dict()
            data.pop("password_hash", None)
            data["user_id"] = pid
            
            # Count records
            records_count = len(list(
                db.collection(COLLECTIONS["records"])
                .where("patient_id", "==", pid)
                .where("is_active", "==", True)
                .stream()
            ))
            data["records_count"] = records_count
            patients.append(data)
    
    return {"patients": patients, "total": len(patients)}


@router.get("/patients/{patient_id}")
async def get_patient_profile(
    patient_id: str,
    current_user: dict = Depends(require_doctor)
):
    """Get patient profile - requires active consent."""
    doctor_id = current_user["sub"]
    
    # SECURITY: Always check consent before any data access
    has_consent = await check_consent(patient_id, doctor_id)
    if not has_consent:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No active consent from this patient"
        )
    
    doc = db.collection(COLLECTIONS["users"]).document(patient_id).get()
    if not doc.exists:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    data = doc.to_dict()
    data.pop("password_hash", None)
    data["user_id"] = patient_id
    
    # Log access
    await log_audit(patient_id, doctor_id, "profile_accessed", "", "Doctor viewed patient profile")
    
    return data


@router.get("/patients/{patient_id}/records")
async def get_patient_records(
    patient_id: str,
    current_user: dict = Depends(require_doctor),
    record_type: Optional[str] = Query(None, description="Filter by record type"),
):
    """Get patient health records - requires active consent."""
    doctor_id = current_user["sub"]
    
    # SECURITY: Always check consent before any data access
    has_consent = await check_consent(patient_id, doctor_id)
    if not has_consent:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No active consent from this patient"
        )
    
    # Build query
    query = (
        db.collection(COLLECTIONS["records"])
        .where("patient_id", "==", patient_id)
        .where("is_active", "==", True)
    )
    
    if record_type:
        query = query.where("record_type", "==", record_type)
    
    docs = list(query.stream())
    records = []
    for doc in docs:
        data = doc.to_dict()
        data["record_id"] = doc.id
        records.append(data)
    
    records.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    
    # Log access
    await log_audit(
        patient_id, doctor_id, "records_accessed", "",
        f"Doctor accessed {len(records)} records"
    )
    
    return {"records": records, "total": len(records)}


@router.get("/search")
async def search_patients(
    q: str = Query(..., min_length=2, description="Search query"),
    current_user: dict = Depends(require_doctor),
):
    """Search across accessible patients by name or condition."""
    doctor_id = current_user["sub"]
    patient_ids = await get_doctor_patients(doctor_id)
    
    if not patient_ids:
        return {"results": [], "total": 0}
    
    results = []
    q_lower = q.lower()
    
    for pid in patient_ids:
        doc = db.collection(COLLECTIONS["users"]).document(pid).get()
        if not doc.exists:
            continue
        
        data = doc.to_dict()
        data.pop("password_hash", None)
        data["user_id"] = pid
        
        # Search in name, conditions, blood type
        searchable = " ".join([
            data.get("name", ""),
            " ".join(data.get("chronic_conditions", [])),
            data.get("blood_type", ""),
        ]).lower()
        
        if q_lower in searchable:
            results.append(data)
    
    return {"results": results, "total": len(results)}


@router.get("/profile")
async def get_doctor_profile(current_user: dict = Depends(require_doctor)):
    """Get the current doctor's profile."""
    doctor_id = current_user["sub"]
    doc = db.collection(COLLECTIONS["users"]).document(doctor_id).get()
    
    if not doc.exists:
        raise HTTPException(status_code=404, detail="Doctor not found")
    
    data = doc.to_dict()
    data.pop("password_hash", None)
    data["user_id"] = doctor_id
    
    return data


@router.get("/stats")
async def get_doctor_stats(current_user: dict = Depends(require_doctor)):
    """Get summary stats for the doctor dashboard."""
    doctor_id = current_user["sub"]
    patient_ids = await get_doctor_patients(doctor_id)
    
    return {
        "total_patients": len(patient_ids),
        "active_consents": len(patient_ids),
    }