"""
Authentication Routes
POST /auth/register - Register new user (patient or doctor)
POST /auth/login    - Login and receive JWT token
"""
from fastapi import APIRouter, HTTPException, status
from datetime import datetime

from models.schemas import RegisterRequest, LoginRequest, TokenResponse
from services.auth_service import hash_password, verify_password, create_access_token
from firebase_config import db, COLLECTIONS

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest):
    """
    Register a new user (patient or doctor).
    Stores user in Firebase with hashed password.
    """
    users_ref = db.collection(COLLECTIONS["users"])
    
    # Check if email already exists
    existing = users_ref.where("email", "==", request.email).limit(1).stream()
    if list(existing):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Build user document
    user_data = {
        "email": request.email,
        "password_hash": hash_password(request.password),
        "name": request.name,
        "role": request.role.value,
        "created_at": datetime.utcnow().isoformat(),
        "is_active": True,
    }
    
    # Add role-specific fields
    if request.role.value == "patient":
        user_data.update({
            "date_of_birth": request.date_of_birth or "",
            "blood_type": request.blood_type or "",
            "allergies": [],
            "chronic_conditions": [],
            "emergency_contact": "",
        })
    elif request.role.value == "doctor":
        user_data.update({
            "specialty": request.specialty or "",
            "license_number": request.license_number or "",
            "hospital": "",
        })
    
    # Save to Firebase
    doc_ref = users_ref.add(user_data)
    user_id = doc_ref[1].id
    
    # Create JWT token
    token = create_access_token({
        "sub": user_id,
        "email": request.email,
        "role": request.role.value,
        "name": request.name,
    })
    
    return TokenResponse(
        access_token=token,
        user_id=user_id,
        role=request.role.value,
        name=request.name,
    )


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest):
    """
    Authenticate user and return JWT token.
    """
    users_ref = db.collection(COLLECTIONS["users"])
    
    # Find user by email
    docs = users_ref.where("email", "==", request.email).limit(1).stream()
    users = list(docs)
    
    if not users:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    user_doc = users[0]
    user_data = user_doc.to_dict()
    user_id = user_doc.id
    
    # Verify password
    if not verify_password(request.password, user_data["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Check if account is active
    if not user_data.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated"
        )
    
    # Update last login
    user_doc.reference.update({"last_login": datetime.utcnow().isoformat()})
    
    # Create JWT token
    token = create_access_token({
        "sub": user_id,
        "email": user_data["email"],
        "role": user_data["role"],
        "name": user_data["name"],
    })
    
    return TokenResponse(
        access_token=token,
        user_id=user_id,
        role=user_data["role"],
        name=user_data["name"],
    )


@router.get("/me")
async def get_me(current_user: dict = None):
    """Get current authenticated user profile."""
    from services.auth_service import get_current_user
    from fastapi import Depends
    # This is called via dependency - see patient/doctor routes for pattern
    return current_user