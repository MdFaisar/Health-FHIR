"""
Consent Management Service
Core business logic for patient consent operations
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from firebase_config import db, COLLECTIONS


async def check_consent(patient_id: str, doctor_id: str) -> bool:
    """
    Check if a doctor has active consent from a patient.
    This is the core security check for all record access.
    """
    consents_ref = db.collection(COLLECTIONS["consents"])
    query = (
        consents_ref
        .where("patient_id", "==", patient_id)
        .where("doctor_id", "==", doctor_id)
        .where("status", "==", "active")
        .limit(1)
    )
    docs = query.stream()
    consents = list(docs)
    
    if not consents:
        return False
    
    # Check expiry if set
    consent = consents[0].to_dict()
    if consent.get("expires_at"):
        expiry = datetime.fromisoformat(consent["expires_at"])
        if datetime.utcnow() > expiry:
            # Auto-revoke expired consent
            consents[0].reference.update({"status": "revoked", "revoked_reason": "expired"})
            return False
    
    return True


async def grant_consent(
    patient_id: str,
    doctor_id: str,
    record_ids: Optional[List[str]] = None,
    expiry_date: Optional[str] = None
) -> Dict[str, Any]:
    """Grant consent from patient to doctor."""
    # Check if consent already exists
    existing = db.collection(COLLECTIONS["consents"]).where(
        "patient_id", "==", patient_id
    ).where("doctor_id", "==", doctor_id).stream()
    
    for doc in existing:
        # Update existing consent
        doc.reference.update({
            "status": "active",
            "granted_at": datetime.utcnow().isoformat(),
            "expires_at": expiry_date,
            "record_ids": record_ids,
        })
        consent_data = doc.to_dict()
        consent_data["consent_id"] = doc.id
        
        # Log audit event
        await log_audit(patient_id, doctor_id, "consent_re_granted", doc.id)
        return consent_data
    
    # Create new consent
    consent_data = {
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "status": "active",
        "granted_at": datetime.utcnow().isoformat(),
        "expires_at": expiry_date,
        "record_ids": record_ids,  # None = access to all records
    }
    
    doc_ref = db.collection(COLLECTIONS["consents"]).add(consent_data)
    consent_data["consent_id"] = doc_ref[1].id
    
    # Log audit event
    await log_audit(patient_id, doctor_id, "consent_granted", doc_ref[1].id)
    
    return consent_data


async def revoke_consent(patient_id: str, doctor_id: str) -> bool:
    """Revoke consent from patient to doctor."""
    consents_ref = db.collection(COLLECTIONS["consents"])
    query = consents_ref.where("patient_id", "==", patient_id).where(
        "doctor_id", "==", doctor_id
    ).where("status", "==", "active")
    
    docs = list(query.stream())
    if not docs:
        return False
    
    for doc in docs:
        doc.reference.update({
            "status": "revoked",
            "revoked_at": datetime.utcnow().isoformat(),
        })
        await log_audit(patient_id, doctor_id, "consent_revoked", doc.id)
    
    return True


async def get_patient_consents(patient_id: str) -> List[Dict[str, Any]]:
    """Get all consents for a patient."""
    docs = db.collection(COLLECTIONS["consents"]).where(
        "patient_id", "==", patient_id
    ).stream()
    
    consents = []
    for doc in docs:
        data = doc.to_dict()
        data["consent_id"] = doc.id
        consents.append(data)
    
    return consents


async def get_doctor_patients(doctor_id: str) -> List[str]:
    """Get list of patient IDs who granted access to a doctor."""
    docs = db.collection(COLLECTIONS["consents"]).where(
        "doctor_id", "==", doctor_id
    ).where("status", "==", "active").stream()
    
    return [doc.to_dict()["patient_id"] for doc in docs]


async def log_audit(
    patient_id: str,
    doctor_id: str,
    action: str,
    consent_id: str,
    details: Optional[str] = None
):
    """Log consent audit trail event."""
    audit_entry = {
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "action": action,
        "consent_id": consent_id,
        "timestamp": datetime.utcnow().isoformat(),
        "details": details,
    }
    db.collection(COLLECTIONS["audit_logs"]).add(audit_entry)


async def get_audit_trail(patient_id: str) -> List[Dict[str, Any]]:
    """Get full audit trail for a patient."""
    docs = (
        db.collection(COLLECTIONS["audit_logs"])
        .where("patient_id", "==", patient_id)
        .order_by("timestamp", direction="DESCENDING")
        .stream()
    )
    
    logs = []
    for doc in docs:
        data = doc.to_dict()
        data["log_id"] = doc.id
        logs.append(data)
    
    return logs