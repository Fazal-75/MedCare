import json
import os
import shutil

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_BUNDLED_USERS_FILE = os.path.join(_BASE_DIR, 'data', 'users_data.json')
_RUNTIME_USERS_FILE = '/tmp/users_data.json' if os.environ.get('VERCEL') else _BUNDLED_USERS_FILE


def _ensure_runtime_file():
    """Ensure the runtime JSON file exists, seeding it from the bundled file on Vercel."""
    if os.environ.get('VERCEL') and not os.path.exists(_RUNTIME_USERS_FILE):
        if os.path.exists(_BUNDLED_USERS_FILE):
            try:
                shutil.copy2(_BUNDLED_USERS_FILE, _RUNTIME_USERS_FILE)
            except OSError:
                pass


def load_users_from_file():
    """Load all saved user records (patients, doctors, admin) from the JSON store."""
    _ensure_runtime_file()
    if not os.path.exists(_RUNTIME_USERS_FILE):
        return []
    try:
        with open(_RUNTIME_USERS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def save_users_to_file(users_list):
    """Persist the full list of user records to the JSON store."""
    target_dir = os.path.dirname(_RUNTIME_USERS_FILE)
    if target_dir:
        os.makedirs(target_dir, exist_ok=True)
    with open(_RUNTIME_USERS_FILE, 'w', encoding='utf-8') as f:
        json.dump(users_list, f, indent=2)


def serialize_user(user, doctor_profile=None):
    """Convert a User (and optional DoctorProfile) into a JSON-serializable dict."""
    record = {
        'name': user.name,
        'email': user.email.strip().lower(),
        'password_hash': user.password_hash,
        'role': user.role,
        'phone': user.phone or '',
    }
    profile = doctor_profile or getattr(user, 'doctor_profile', None)
    if user.role == 'doctor' and profile is not None:
        record['doctor_profile'] = {
            'specialty': profile.specialty or '',
            'qualification': profile.qualification or '',
            'experience_years': profile.experience_years or 0,
            'consultation_fee': profile.consultation_fee or 0.0,
            'bio': profile.bio or '',
            'rating': profile.rating or 0.0,
            'total_reviews': profile.total_reviews or 0,
            'location': profile.location or '',
            'available_days': profile.available_days or 'Mon,Tue,Wed,Thu,Fri',
        }
    return record


def find_user_in_file(email):
    """Find a user record by email (case-insensitive) in the JSON store."""
    target = (email or '').strip().lower()
    if not target:
        return None
    for entry in load_users_from_file():
        if (entry.get('email') or '').strip().lower() == target:
            return entry
    return None


def upsert_user_in_file(user, doctor_profile=None):
    """Insert or update a user record in the JSON store."""
    users = load_users_from_file()
    record = serialize_user(user, doctor_profile)
    target_email = record['email']

    updated = False
    for idx, entry in enumerate(users):
        if (entry.get('email') or '').strip().lower() == target_email:
            users[idx] = record
            updated = True
            break

    if not updated:
        users.append(record)

    try:
        save_users_to_file(users)
    except OSError:
        pass


def sync_db_to_file(User):
    """Export all DB users (and doctor profiles) to the JSON store if missing."""
    existing = load_users_from_file()
    existing_emails = {(u.get('email') or '').strip().lower() for u in existing}
    changed = False
    for user in User.query.all():
        email = (user.email or '').strip().lower()
        if email and email not in existing_emails:
            existing.append(serialize_user(user, user.doctor_profile))
            existing_emails.add(email)
            changed = True
    if changed or not os.path.exists(_RUNTIME_USERS_FILE):
        try:
            save_users_to_file(existing)
        except OSError:
            pass


def create_user_from_record(record, db, User, DoctorProfile):
    """Create a User (and DoctorProfile if doctor) in the DB from a file record."""
    user = User(
        name=record.get('name', 'User'),
        email=(record.get('email') or '').strip().lower(),
        password_hash=record.get('password_hash'),
        role=record.get('role', 'patient'),
        phone=record.get('phone', ''),
    )
    db.session.add(user)
    db.session.flush()

    prof_data = record.get('doctor_profile')
    if user.role == 'doctor' and isinstance(prof_data, dict):
        profile = DoctorProfile(
            user_id=user.id,
            specialty=prof_data.get('specialty', ''),
            qualification=prof_data.get('qualification', ''),
            experience_years=int(prof_data.get('experience_years') or 0),
            consultation_fee=float(prof_data.get('consultation_fee') or 0.0),
            bio=prof_data.get('bio', ''),
            rating=float(prof_data.get('rating') or 0.0),
            total_reviews=int(prof_data.get('total_reviews') or 0),
            location=prof_data.get('location', ''),
            available_days=prof_data.get('available_days', 'Mon,Tue,Wed,Thu,Fri'),
        )
        db.session.add(profile)
    return user


def sync_users_from_file_to_db(db, User, DoctorProfile):
    """Ensure every user/doctor in the JSON store exists in the active database."""
    users = load_users_from_file()
    changed = False
    for record in users:
        email = (record.get('email') or '').strip().lower()
        if not email:
            continue
        existing = User.query.filter_by(email=email).first()
        if not existing:
            create_user_from_record(record, db, User, DoctorProfile)
            changed = True
        elif existing.role == 'doctor' and not existing.doctor_profile and isinstance(record.get('doctor_profile'), dict):
            prof_data = record['doctor_profile']
            profile = DoctorProfile(
                user_id=existing.id,
                specialty=prof_data.get('specialty', ''),
                qualification=prof_data.get('qualification', ''),
                experience_years=int(prof_data.get('experience_years') or 0),
                consultation_fee=float(prof_data.get('consultation_fee') or 0.0),
                bio=prof_data.get('bio', ''),
                rating=float(prof_data.get('rating') or 0.0),
                total_reviews=int(prof_data.get('total_reviews') or 0),
                location=prof_data.get('location', ''),
                available_days=prof_data.get('available_days', 'Mon,Tue,Wed,Thu,Fri'),
            )
            db.session.add(profile)
            changed = True
    if changed:
        db.session.commit()
