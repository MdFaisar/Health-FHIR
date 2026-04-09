"""
Consent Management Routes
POST /consent/grant   - Patient grants access to doctor
POST /consent/revoke  - Patient revokes access from doctor
GET  /consent/list    - Get all consents for current patient
GET  /consent/audit   - Get audit trail
GET  /consent/doctors - Get list of all doctors (for selection)
"""
from fastapi import APIRouter, HTTPException, status, Depends
from datetime import datetime

from models.schemas import ConsentRequest, ConsentResponse
from services.auth_service import get_current_user, require_patient
from services.consent_service import (
    grant_consent, revoke_consent,
    get_patient_consents, get_audit_trail, check_consent
)
from firebase_config import db, COLLECTIONS

router = APIRouter()


@router.post("/grant", response_model=ConsentResponse)
async def grant_access(
    request: ConsentRequest,
    current_user: dict = Depends(require_patient)
):
    """
    Patient grants consent to a doctor.
    Only patients can grant consent for their own records.
    """
    patient_id = current_user["sub"]
    
    # Verify doctor exists
    doctor_doc = db.collection(COLLECTIONS["users"]).document(request.doctor_id).get()
    if not doctor_doc.exists or doctor_doc.to_dict().get("role") != "doctor":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found"
        )
    
    consent_data = await grant_consent(
        patient_id=patient_id,
        doctor_id=request.doctor_id,
        record_ids=request.record_ids,
        expiry_date=request.expiry_date,
    )
    
    return ConsentResponse(
        consent_id=consent_data.get("consent_id", ""),
        patient_id=patient_id,
        doctor_id=request.doctor_id,
        status="active",
        granted_at=consent_data.get("granted_at", datetime.utcnow().isoformat()),
        expires_at=consent_data.get("expires_at"),
        record_ids=consent_data.get("record_ids"),
    )


@router.post("/revoke")
async def revoke_access(
    request: ConsentRequest,
    current_user: dict = Depends(require_patient)
):
    """
    Patient revokes consent from a doctor.
    Immediately blocks all future data access.
    """
    patient_id = current_user["sub"]
    
    success = await revoke_consent(
        patient_id=patient_id,
        doctor_id=request.doctor_id,
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active consent found for this doctor"
        )
    
    return {"message": "Consent revoked successfully", "doctor_id": request.doctor_id}


@router.get("/list")
async def list_consents(current_user: dict = Depends(require_patient)):
    """Get all consents (active and revoked) for the current patient."""
    patient_id = current_user["sub"]
    consents = await get_patient_consents(patient_id)
    
    # Enrich with doctor info
    enriched = []
    for consent in consents:
        doctor_doc = db.collection(COLLECTIONS["users"]).document(
            consent.get("doctor_id", "")
        ).get()
        
        if doctor_doc.exists:
            doctor = doctor_doc.to_dict()
            consent["doctor_name"] = doctor.get("name", "Unknown Doctor")
            consent["doctor_specialty"] = doctor.get("specialty", "")
            consent["doctor_hospital"] = doctor.get("hospital", "")
        
        enriched.append(consent)
    
    return {"consents": enriched, "total": len(enriched)}


@router.get("/audit")
async def get_audit(current_user: dict = Depends(require_patient)):
    """Get the full consent audit trail for the current patient."""
    patient_id = current_user["sub"]
    logs = await get_audit_trail(patient_id)
    
    # Enrich with doctor names
    doctor_cache = {}
    for log in logs:
        doc_id = log.get("doctor_id", "")
        if doc_id and doc_id not in doctor_cache:
            doc = db.collection(COLLECTIONS["users"]).document(doc_id).get()
            if doc.exists:
                doctor_cache[doc_id] = doc.to_dict().get("name", "Unknown")
            else:
                doctor_cache[doc_id] = "Unknown Doctor"
        
        log["doctor_name"] = doctor_cache.get(doc_id, "Unknown Doctor")
    
    return {"audit_logs": logs, "total": len(logs)}


@router.get("/check/{doctor_id}")
async def check_consent_status(
    doctor_id: str,
    current_user: dict = Depends(require_patient)
):
    """Check if the current patient has active consent for a specific doctor."""
    patient_id = current_user["sub"]
    has_consent = await check_consent(patient_id, doctor_id)
    return {"has_consent": has_consent, "doctor_id": doctor_id}


@router.get("/doctors")
async def list_doctors(current_user: dict = Depends(get_current_user)):
    """Get list of all registered doctors for consent selection."""
    docs = db.collection(COLLECTIONS["users"]).where("role", "==", "doctor").stream()
    
    doctors = []
    for doc in docs:
        data = doc.to_dict()
        doctors.append({
            "user_id": doc.id,
            "name": data.get("name", ""),
            "specialty": data.get("specialty", ""),
            "hospital": data.get("hospital", ""),
            "email": data.get("email", ""),
        })
    
    return {"doctors": doctors, "total": len(doctors)}