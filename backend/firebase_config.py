"""
Firebase Admin SDK Configuration
Initializes Firestore for database operations
"""
import os
import json
import firebase_admin
from firebase_admin import credentials, firestore

# Initialize Firebase Admin SDK
def initialize_firebase():
    """Initialize Firebase with service account credentials."""
    if not firebase_admin._apps:
        # Option 1: Use service account JSON file (for local dev)
        service_account_path = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH", "serviceAccount.json")
        
        # Option 2: Use environment variable with JSON string (for production/Vercel)
        service_account_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
        
        if service_account_json:
            service_account_dict = json.loads(service_account_json)
            cred = credentials.Certificate(service_account_dict)
        elif os.path.exists(service_account_path):
            cred = credentials.Certificate(service_account_path)
        else:
            # Use default credentials (for GCP environments)
            cred = credentials.ApplicationDefault()
        
        firebase_admin.initialize_app(cred)
    
    return firestore.client()


# Global Firestore client
db = initialize_firebase()


# Collection names
COLLECTIONS = {
    "users": "users",
    "records": "health_records",
    "consents": "consents",
    "audit_logs": "audit_logs",
    "fhir_data": "fhir_data",
}