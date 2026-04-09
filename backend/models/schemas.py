"""
Pydantic models for request/response validation
"""
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Dict, Any
from enum import Enum
from datetime import datetime


class UserRole(str, Enum):
    patient = "patient"
    doctor = "doctor"


# ─── Auth Models ────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)
    name: str = Field(..., min_length=2)
    role: UserRole
    specialty: Optional[str] = None       # For doctors
    license_number: Optional[str] = None  # For doctors
    date_of_birth: Optional[str] = None   # For patients
    blood_type: Optional[str] = None      # For patients


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    role: str
    name: str


# ─── Patient Models ──────────────────────────────────────────────────────────

class HealthRecord(BaseModel):
    title: str
    record_type: str  # "lab_result", "prescription", "diagnosis", "imaging"
    content: Dict[str, Any]
    date: Optional[str] = None
    provider: Optional[str] = None
    notes: Optional[str] = None


class PatientProfile(BaseModel):
    user_id: str
    name: str
    email: str
    date_of_birth: Optional[str] = None
    blood_type: Optional[str] = None
    allergies: Optional[List[str]] = []
    chronic_conditions: Optional[List[str]] = []
    emergency_contact: Optional[str] = None


# ─── Doctor Models ───────────────────────────────────────────────────────────

class DoctorProfile(BaseModel):
    user_id: str
    name: str
    email: str
    specialty: Optional[str] = None
    license_number: Optional[str] = None
    hospital: Optional[str] = None


# ─── Consent Models ──────────────────────────────────────────────────────────

class ConsentRequest(BaseModel):
    doctor_id: str
    patient_id: Optional[str] = None  # Set from JWT for patient role
    record_ids: Optional[List[str]] = None  # None = all records
    expiry_date: Optional[str] = None


class ConsentResponse(BaseModel):
    consent_id: str
    patient_id: str
    doctor_id: str
    status: str  # "active", "revoked"
    granted_at: str
    expires_at: Optional[str] = None
    record_ids: Optional[List[str]] = None


# ─── FHIR Models ─────────────────────────────────────────────────────────────

class FHIRPatient(BaseModel):
    resourceType: str = "Patient"
    id: str
    name: List[Dict[str, Any]]
    birthDate: Optional[str] = None
    gender: Optional[str] = None
    telecom: Optional[List[Dict[str, Any]]] = None
    address: Optional[List[Dict[str, Any]]] = None


class FHIRObservation(BaseModel):
    resourceType: str = "Observation"
    id: str
    status: str = "final"
    code: Dict[str, Any]
    subject: Dict[str, str]
    valueQuantity: Optional[Dict[str, Any]] = None
    valueString: Optional[str] = None
    effectiveDateTime: Optional[str] = None


class FHIRMedication(BaseModel):
    resourceType: str = "MedicationStatement"
    id: str
    status: str = "active"
    medication: Dict[str, Any]
    subject: Dict[str, str]
    dosage: Optional[List[Dict[str, Any]]] = None


# ─── AI Summary Models ───────────────────────────────────────────────────────

class AISummaryRequest(BaseModel):
    patient_id: str


class AISummaryResponse(BaseModel):
    patient_id: str
    summary: str
    conditions: List[str]
    risks: List[str]
    key_observations: List[str]
    generated_at: str