"""
FHIR Data Service
Builds FHIR R4-compliant data structures from patient records
"""
from datetime import datetime
from typing import Dict, Any, List, Optional
from firebase_config import db, COLLECTIONS


def build_fhir_patient(user_data: Dict[str, Any]) -> Dict[str, Any]:
    """Convert user profile to FHIR Patient resource."""
    name_parts = user_data.get("name", "").split(" ", 1)
    
    return {
        "resourceType": "Patient",
        "id": user_data.get("uid", user_data.get("user_id", "")),
        "meta": {
            "profile": ["http://hl7.org/fhir/StructureDefinition/Patient"],
            "lastUpdated": datetime.utcnow().isoformat(),
        },
        "identifier": [{
            "system": "https://healthcare-interop.app/patient",
            "value": user_data.get("uid", ""),
        }],
        "name": [{
            "use": "official",
            "family": name_parts[-1] if len(name_parts) > 1 else name_parts[0],
            "given": [name_parts[0]] if len(name_parts) > 1 else [],
        }],
        "telecom": [{
            "system": "email",
            "value": user_data.get("email", ""),
            "use": "home",
        }],
        "birthDate": user_data.get("date_of_birth", ""),
        "extension": [
            {
                "url": "bloodType",
                "valueString": user_data.get("blood_type", "Unknown"),
            },
            {
                "url": "allergies",
                "valueString": ", ".join(user_data.get("allergies", [])),
            },
            {
                "url": "chronicConditions",
                "valueString": ", ".join(user_data.get("chronic_conditions", [])),
            },
        ],
    }


def build_fhir_observation(record: Dict[str, Any], patient_id: str) -> Dict[str, Any]:
    """Convert a health record to FHIR Observation resource."""
    content = record.get("content", {})
    
    return {
        "resourceType": "Observation",
        "id": record.get("record_id", ""),
        "meta": {
            "profile": ["http://hl7.org/fhir/StructureDefinition/Observation"],
        },
        "status": "final",
        "category": [{
            "coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                "code": map_record_type_to_fhir_category(record.get("record_type", "")),
                "display": record.get("record_type", "unknown").replace("_", " ").title(),
            }]
        }],
        "code": {
            "coding": [{
                "system": "http://loinc.org",
                "code": content.get("loinc_code", "74418-6"),
                "display": record.get("title", "Health Observation"),
            }],
            "text": record.get("title", "Health Observation"),
        },
        "subject": {
            "reference": f"Patient/{patient_id}",
            "display": record.get("patient_name", ""),
        },
        "effectiveDateTime": record.get("date", datetime.utcnow().isoformat()),
        "issued": record.get("created_at", datetime.utcnow().isoformat()),
        "performer": [{
            "display": record.get("provider", "Unknown Provider"),
        }],
        "valueString": content.get("value", str(content)),
        "note": [{"text": record.get("notes", "")}] if record.get("notes") else [],
    }


def build_fhir_medication(record: Dict[str, Any], patient_id: str) -> Dict[str, Any]:
    """Convert a prescription record to FHIR MedicationStatement resource."""
    content = record.get("content", {})
    
    return {
        "resourceType": "MedicationStatement",
        "id": record.get("record_id", ""),
        "meta": {
            "profile": ["http://hl7.org/fhir/StructureDefinition/MedicationStatement"],
        },
        "status": "active",
        "medicationCodeableConcept": {
            "coding": [{
                "system": "http://www.nlm.nih.gov/research/umls/rxnorm",
                "code": content.get("rxnorm_code", ""),
                "display": content.get("medication_name", record.get("title", "")),
            }],
            "text": content.get("medication_name", record.get("title", "")),
        },
        "subject": {
            "reference": f"Patient/{patient_id}",
        },
        "effectiveDateTime": record.get("date", datetime.utcnow().isoformat()),
        "dosage": [{
            "text": content.get("dosage", "As prescribed"),
            "timing": {
                "repeat": {
                    "frequency": content.get("frequency", 1),
                    "period": 1,
                    "periodUnit": "d",
                }
            },
            "route": {
                "coding": [{
                    "display": content.get("route", "oral"),
                }]
            },
        }],
        "note": [{"text": record.get("notes", "")}] if record.get("notes") else [],
    }


def map_record_type_to_fhir_category(record_type: str) -> str:
    """Map our record types to FHIR observation categories."""
    mapping = {
        "lab_result": "laboratory",
        "vital_signs": "vital-signs",
        "imaging": "imaging",
        "diagnosis": "exam",
        "prescription": "therapy",
        "procedure": "procedure",
    }
    return mapping.get(record_type, "exam")


async def get_patient_fhir_bundle(patient_id: str) -> Dict[str, Any]:
    """Build a complete FHIR Bundle for a patient."""
    # Get patient data
    user_doc = db.collection(COLLECTIONS["users"]).document(patient_id).get()
    if not user_doc.exists:
        return None
    
    user_data = user_doc.to_dict()
    user_data["uid"] = patient_id
    
    # Get all health records
    records = list(
        db.collection(COLLECTIONS["records"])
        .where("patient_id", "==", patient_id)
        .stream()
    )
    
    entries = [{"resource": build_fhir_patient(user_data)}]
    
    for record_doc in records:
        record = record_doc.to_dict()
        record["record_id"] = record_doc.id
        
        if record.get("record_type") == "prescription":
            entries.append({"resource": build_fhir_medication(record, patient_id)})
        else:
            entries.append({"resource": build_fhir_observation(record, patient_id)})
    
    return {
        "resourceType": "Bundle",
        "id": f"bundle-{patient_id}",
        "type": "collection",
        "timestamp": datetime.utcnow().isoformat(),
        "total": len(entries),
        "entry": entries,
    }