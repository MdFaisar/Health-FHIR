"""
Healthcare Interoperability Platform - FastAPI Backend
Main application entry point
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes import auth, patient, doctor, consent, fhir, ai_summary

app = FastAPI(
    title="Healthcare Interoperability API",
    description="Secure, consent-based sharing of patient records using FHIR standards",
    version="1.0.0"
)

# CORS configuration - update origins for production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "https://*.vercel.app"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all routers
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(patient.router, prefix="/patient", tags=["Patient"])
app.include_router(doctor.router, prefix="/doctor", tags=["Doctor"])
app.include_router(consent.router, prefix="/consent", tags=["Consent"])
app.include_router(fhir.router, prefix="/fhir", tags=["FHIR"])
app.include_router(ai_summary.router, prefix="/ai", tags=["AI Summary"])


@app.get("/")
async def root():
    return {"message": "Healthcare Interoperability API", "status": "running", "version": "1.0.0"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}