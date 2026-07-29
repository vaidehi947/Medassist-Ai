"""
auth.py
Authentication, password hashing, and session management for MedAssist AI.
Supports bcrypt with a standard hashlib SHA-256 fallback mechanism.
"""

import logging
import database
import config

logger = logging.getLogger(__name__)

# Try to import bcrypt, fall back to hashlib + salt if unavailable
try:
    import bcrypt
    USE_BCRYPT = True
except ImportError:
    import hashlib
    import os
    USE_BCRYPT = False
    logger.warning("bcrypt module not found. Falling back to hashlib SHA-256 with salt.")

def hash_password(password: str) -> str:
    """Hashes a plaintext password."""
    if USE_BCRYPT:
        try:
            salt = bcrypt.gensalt()
            hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
            return hashed.decode('utf-8')
        except Exception as e:
            logger.error(f"Bcrypt hashing failed, using fallback: {e}")
            return _fallback_hash(password)
    else:
        return _fallback_hash(password)

def verify_password(password: str, hashed: str) -> bool:
    """Verifies a plaintext password against a stored hash."""
    if USE_BCRYPT and not hashed.startswith("$sha256$"):
        try:
            return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
        except Exception as e:
            logger.error(f"Bcrypt verification failed, trying fallback: {e}")
            return _fallback_verify(password, hashed)
    else:
        return _fallback_verify(password, hashed)

# --- Fallback Hashing Helpers ---

def _fallback_hash(password: str) -> str:
    """Generates a salt and hashes password using SHA-256."""
    salt = os.urandom(16).hex()
    hashed = hashlib.sha256((salt + password).encode('utf-8')).hexdigest()
    # Return prefix to identify fallback hashes
    return f"$sha256${salt}:{hashed}"

def _fallback_verify(password: str, hashed: str) -> bool:
    """Verifies password against a SHA-256 fallback hash."""
    if not hashed.startswith("$sha256$"):
        # If it was hashed with bcrypt but bcrypt is now missing, we cannot verify easily,
        # but we can try to check if the string matches some custom fallback.
        # Otherwise, return False.
        return False
    try:
        parts = hashed.replace("$sha256$", "").split(":", 1)
        if len(parts) != 2:
            return False
        salt, stored_hash = parts
        test_hash = hashlib.sha256((salt + password).encode('utf-8')).hexdigest()
        return test_hash == stored_hash
    except Exception as e:
        logger.error(f"Fallback verification error: {e}")
        return False

# --- User Authentication Management ---

def register_user(username, password, role='user'):
    """Registers a new user in the system after hashing the password."""
    if not username or not password:
        return False
    username_clean = username.strip()
    password_clean = password.strip()
    
    if len(username_clean) < 3 or len(password_clean) < 4:
        return False
        
    hashed = hash_password(password_clean)
    user_id = database.create_user(username_clean, hashed, role)
    if user_id:
        logger.info(f"Registered user: {username_clean} with ID: {user_id}")
        return True
    return False

def authenticate_user(username, password):
    """Authenticates a user against username and password."""
    if not username or not password:
        return None
    username_clean = username.strip()
    password_clean = password.strip()
    
    user = database.get_user_by_username(username_clean)
    if not user:
        return None
        
    # Check password
    if verify_password(password_clean, user['password_hash']):
        return {
            'id': user['id'],
            'username': user['username'],
            'role': user['role']
        }
    return None

def seed_admin_user():
    """Seeds the initial admin user using credentials defined in configuration."""
    admin = database.get_user_by_username(config.ADMIN_USERNAME)
    if not admin:
        logger.info("Admin user not found. Seeding default admin user...")
        register_user(config.ADMIN_USERNAME, config.ADMIN_PASSWORD, role='admin')
    else:
        logger.info("Admin user already exists.")

# Automatically attempt to seed the admin user on load
try:
    seed_admin_user()
except Exception as e:
    logger.error(f"Could not seed admin user: {e}")
