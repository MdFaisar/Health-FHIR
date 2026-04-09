"""
Patient Routes
GET  /patient/profile    - Get patient profile
PUT  /patient/profile    - Update patient profile  
POST /patient/upload     - Upload health record
GET  /patient/records    - Get all health records
GET  /patient/audit      - Get consent audit trail
"""
from fastapi import APIRouter, HTTPException, status, Depends
from datetime import datetime
from typing import Optional, List, Dict, Any

from models.schemas import HealthRecord
from services.auth_service import get_current_user, require_patient
from services.consent_service import get_patient_consents, get_audit_trail
from firebase_config import db, COLLECTIONS

router = APIRouter()


@router.get("/profile")
async def get_profile(current_user: dict = Depends(get_current_user)):
    """Get patient or doctor profile."""
    user_id = current_user["sub"]
    doc = db.collection(COLLECTIONS["users"]).document(user_id).get()
    
    if not doc.exists:
        raise HTTPException(status_code=404, detail="User not found")
    
    data = doc.to_dict()
    data["user_id"] = user_id
    data.pop("password_hash", None)  # Never return password hash
    
    return data


@router.put("/profile")
async def update_profile(
    updates: Dict[str, Any],
    current_user: dict = Depends(require_patient)
):
    """Update patient profile fields."""
    user_id = current_user["sub"]
    
    # Sanitize - only allow safe fields to be updated
    allowed_fields = ["name", "date_of_birth", "blood_type", "allergies",
                      "chronic_conditions", "emergency_contact", "phone"]
    safe_updates = {k: v for k, v in updates.items() if k in allowed_fields}
    safe_updates["updated_at"] = datetime.utcnow().isoformat()
    
    db.collection(COLLECTIONS["users"]).document(user_id).update(safe_updates)
    return {"message": "Profile updated successfully"}


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_record(
    record: HealthRecord,
    current_user: dict = Depends(require_patient)
):
    """Upload a new health record for the patient."""
    patient_id = current_user["sub"]
    
    record_data = record.dict()
    record_data.update({
        "patient_id": patient_id,
        "patient_name": current_user.get("name", ""),
        "created_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat(),
        "is_active": True,
    })
    
    doc_ref = db.collection(COLLECTIONS["records"]).add(record_data)
    record_id = doc_ref[1].id
    
    return {
        "message": "Record uploaded successfully",
        "record_id": record_id,
        "title": record.title,
    }


@router.get("/records")
async def get_records(current_user: dict = Depends(require_patient)):
    """Get all health records for the current patient."""
    patient_id = current_user["sub"]
    
    docs = (
        db.collection(COLLECTIONS["records"])
        .where("patient_id", "==", patient_id)
        .where("is_active", "==", True)
        .stream()
    )
    
    records = []
    for doc in docs:
        data = doc.to_dict()
        data["record_id"] = doc.id
        data.pop("patient_id", None)  # Client already knows their own ID
        records.append(data)
    
    # Sort by date descending
    records.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return {"records": records, "total": len(records)}


@router.delete("/records/{record_id}")
async def delete_record(
    record_id: str,
    current_user: dict = Depends(require_patient)
):
    """Soft-delete a health record (marks as inactive)."""
    patient_id = current_user["sub"]
    
    doc = db.collection(COLLECTIONS["records"]).document(record_id).get()
    if not doc.exists:
        raise HTTPException(status_code=404, detail="Record not found")
    
    if doc.to_dict().get("patient_id") != patient_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    doc.reference.update({
        "is_active": False,
        "deleted_at": datetime.utcnow().isoformat(),
    })
    
    return {"message": "Record deleted successfully"}


@router.get("/consents")
async def get_consents(current_user: dict = Depends(require_patient)):
    """Get all consent records for the current patient."""
    patient_id = current_user["sub"]
    consents = await get_patient_consents(patient_id)
    
    # Enrich with doctor names
    enriched = []
    for consent in consents:
        doctor_doc = db.collection(COLLECTIONS["users"]).document(
            consent.get("doctor_id", "")
        ).get()
        
        if doctor_doc.exists:
            doctor_data = doctor_doc.to_dict()
            consent["doctor_name"] = doctor_data.get("name", "Unknown")
            consent["doctor_specialty"] = doctor_data.get("specialty", "")
        
        enriched.append(consent)
    
    return {"consents": enriched}


@router.get("/audit")
async def get_audit(current_user: dict = Depends(require_patient)):
    """Get consent audit trail for the current patient."""
    patient_id = current_user["sub"]
    logs = await get_audit_trail(patient_id)
    return {"audit_logs": logs, "total": len(logs)}


@router.get("/stats")
async def get_stats(current_user: dict = Depends(require_patient)):
    """Get summary statistics for the patient dashboard."""
    patient_id = current_user["sub"]
    
    # Count records
    records = list(
        db.collection(COLLECTIONS["records"])
        .where("patient_id", "==", patient_id)
        .where("is_active", "==", True)
        .stream()
    )
    
    # Count active consents
    consents = await get_patient_consents(patient_id)
    active_consents = [c for c in consents if c.get("status") == "active"]
    
    # Count by record type
    record_types: Dict[str, int] = {}
    for rec in records:
        rt = rec.to_dict().get("record_type", "other")
        record_types[rt] = record_types.get(rt, 0) + 1
    
    return {
        "total_records": len(records),
        "active_consents": len(active_consents),
        "total_consents": len(consents),
        "record_types": record_types,
    }