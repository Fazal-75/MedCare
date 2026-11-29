import os
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")
import json
import datetime
from functools import wraps

from flask import Flask, render_template, request, jsonify, redirect, url_for, abort, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager,
    login_user,
    logout_user,
    login_required,
    current_user,
)
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from sqlalchemy import or_, func

from models import db, User, DoctorProfile, Appointment, Prescription, Review
from user_store import (
    find_user_in_file,
    upsert_user_in_file,
    sync_db_to_file,
    create_user_from_record,
    sync_users_from_file_to_db,
)

# Setup Flask application
app = Flask(__name__)

database_url = os.environ.get('DATABASE_URL') or os.environ.get('POSTGRES_URL')
if database_url:
    if database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
elif os.environ.get('VERCEL'):
    database_url = 'sqlite:////tmp/medcare.db'
else:
    database_url = 'sqlite:///medcare.db'

secret_key = (os.environ.get('SECRET_KEY') or '').strip() or 'medcare-secret-key-2024'
app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SECRET_KEY'] = secret_key
app.secret_key = secret_key
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# Flask-Login configuration
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


@login_manager.user_loader
def load_user(user_id):
    user = db.session.get(User, int(user_id)) if hasattr(db.session, 'get') else User.query.get(int(user_id))
    if user:
        return user

    snapshot = session.get('user_snapshot')
    if snapshot and snapshot.get('email'):
        email = snapshot['email'].strip().lower()
        user = User.query.filter_by(email=email).first()
        if user:
            return user
        file_record = find_user_in_file(email)
        if file_record:
            user = create_user_from_record(file_record, db, User, DoctorProfile)
            db.session.commit()
            return user
        user = User(
            name=snapshot.get('name', 'User'),
            email=email,
            role=snapshot.get('role', 'patient'),
            phone=snapshot.get('phone', ''),
        )
        db.session.add(user)
        db.session.commit()
        return user
    return None


@login_manager.unauthorized_handler
def unauthorized():
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Unauthorized, login required'}), 401
    return redirect('/login')


with app.app_context():
    db.create_all()
    from seed_data import populate_seed_data
    populate_seed_data()
    sync_users_from_file_to_db(db, User, DoctorProfile)
    sync_db_to_file(User)


# Helper Decorators & Utilities
def role_required(role):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated or current_user.role != role:
                return jsonify({'error': f'Access denied: {role} role required'}), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def get_doctor_dict(user):
    doc = user.to_dict()
    profile = user.doctor_profile
    if profile:
        prof_dict = profile.to_dict()
        for k, v in prof_dict.items():
            if k not in ['id', 'user_id']:
                doc[k] = v
        doc['profile_id'] = prof_dict.get('id')
    return doc


# ==========================================
# PAGE ROUTES (HTML Templates)
# ==========================================

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/login')
def login():
    if current_user.is_authenticated:
        if current_user.role == 'doctor':
            return redirect('/doctor/dashboard')
        elif current_user.role == 'admin':
            return redirect('/admin/dashboard')
        else:
            return redirect('/patient/dashboard')
    return render_template('login.html')


@app.route('/register')
def register():
    if current_user.is_authenticated:
        return redirect('/login')
    return render_template('register.html')


@app.route('/forgot-password')
def forgot_password():
    if current_user.is_authenticated:
        return redirect('/login')
    return render_template('forgot_password.html')


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/patient/dashboard')
@login_required
def patient_dashboard():
    return render_template('patient/dashboard.html')


@app.route('/patient/find-doctors')
@login_required
def patient_find_doctors():
    return render_template('patient/find_doctors.html')


@app.route('/patient/book/<int:doctor_id>')
@login_required
def patient_book(doctor_id):
    return render_template('patient/book.html', doctor_id=doctor_id)


@app.route('/patient/appointments')
@login_required
def patient_appointments():
    return render_template('patient/appointments.html')


@app.route('/patient/medical-history')
@login_required
def patient_medical_history():
    return render_template('patient/history.html')


@app.route('/doctor/dashboard')
@login_required
def doctor_dashboard():
    return render_template('doctor/dashboard.html')


@app.route('/doctor/schedule')
@login_required
def doctor_schedule():
    return render_template('doctor/schedule.html')


@app.route('/doctor/patients')
@login_required
def doctor_patients():
    return render_template('doctor/patients.html')


@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    return render_template('admin/dashboard.html')


# ==========================================
# API ROUTES (JSON Responses)
# ==========================================

@app.route('/api/login', methods=['POST'])
def api_login():
    try:
        data = request.get_json() or {}
        email = data.get('email', '').strip().lower()
        password = data.get('password', '')

        if not email or not password:
            return jsonify({'error': 'Email and password required'}), 400

        user = User.query.filter_by(email=email).first()
        file_record = find_user_in_file(email)

        if not user and file_record:
            if file_record.get('password_hash') and check_password_hash(file_record['password_hash'], password):
                user = create_user_from_record(file_record, db, User, DoctorProfile)
                db.session.commit()

        if not user or not user.password_hash or not check_password_hash(user.password_hash, password):
            return jsonify({'error': 'Invalid credentials'}), 401

        upsert_user_in_file(user, user.doctor_profile)
        login_user(user)
        session['user_snapshot'] = {
            'id': user.id,
            'name': user.name,
            'email': user.email,
            'role': user.role,
            'phone': user.phone or '',
        }
        return jsonify({
            'success': True,
            'user': {
                'id': user.id,
                'name': user.name,
                'email': user.email,
                'role': user.role
            }
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/register', methods=['POST'])
def api_register():
    try:
        data = request.get_json() or {}
        name = data.get('name', '').strip()
        email = data.get('email', '').strip().lower()
        password = data.get('password', '')
        role = data.get('role', 'patient').strip().lower()
        phone = data.get('phone', '').strip()

        if not name or not email or not password:
            return jsonify({'error': 'Name, email, and password are required'}), 400

        if User.query.filter_by(email=email).first() or find_user_in_file(email):
            return jsonify({'error': 'Email already registered'}), 400

        user = User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password),
            role=role,
            phone=phone
        )
        db.session.add(user)
        db.session.flush()

        profile = None
        if role == 'doctor':
            raw_exp = data.get('experience_years') if data.get('experience_years') is not None else data.get('experience')
            raw_fee = data.get('consultation_fee') if data.get('consultation_fee') is not None else data.get('fee')

            try:
                experience_years = int(raw_exp or 0)
            except (ValueError, TypeError):
                experience_years = 0

            try:
                consultation_fee = float(raw_fee or 0.0)
            except (ValueError, TypeError):
                consultation_fee = 0.0

            profile = DoctorProfile(
                user_id=user.id,
                specialty=data.get('specialty', ''),
                qualification=data.get('qualification', ''),
                experience_years=experience_years,
                consultation_fee=consultation_fee,
                location=data.get('location', ''),
                bio=data.get('bio', '')
            )
            db.session.add(profile)

        db.session.commit()
        upsert_user_in_file(user, profile)

        return jsonify({
            'success': True,
            'message': 'Registration successful! Please login.',
            'user': {
                'id': user.id,
                'name': user.name,
                'email': user.email,
                'role': user.role
            }
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/logout', methods=['POST'])
def api_logout():
    try:
        logout_user()
        session.pop('user_snapshot', None)
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/forgot-password', methods=['POST'])
def api_forgot_password():
    try:
        data = request.get_json() or {}
        email = data.get('email', '').strip().lower()
        if not email:
            return jsonify({'error': 'Email address is required'}), 400

        user = User.query.filter_by(email=email).first()
        if not user:
            file_record = find_user_in_file(email)
            if file_record:
                user = create_user_from_record(file_record, db, User, DoctorProfile)
                db.session.commit()
        if not user:
            return jsonify({'error': 'No account found with that email address'}), 404

        serializer = URLSafeTimedSerializer(app.config['SECRET_KEY'])
        reset_token = serializer.dumps(user.email, salt='password-reset')
        return jsonify({
            'success': True,
            'reset_token': reset_token,
            'message': 'Account verified. Please set your new password.'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/reset-password', methods=['POST'])
def api_reset_password():
    try:
        data = request.get_json() or {}
        token = data.get('token', '').strip()
        new_password = data.get('new_password', '')

        if not token or not new_password:
            return jsonify({'error': 'Reset token and new password are required'}), 400

        if len(new_password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters long'}), 400

        serializer = URLSafeTimedSerializer(app.config['SECRET_KEY'])
        try:
            email = serializer.loads(token, salt='password-reset', max_age=900)
        except SignatureExpired:
            return jsonify({'error': 'Reset session expired. Please verify your email again.'}), 400
        except BadSignature:
            return jsonify({'error': 'Invalid reset token. Please try again.'}), 400

        user = User.query.filter_by(email=email).first()
        if not user:
            return jsonify({'error': 'User account not found'}), 404

        user.password_hash = generate_password_hash(new_password)
        db.session.commit()
        upsert_user_in_file(user, user.doctor_profile)
        return jsonify({'success': True, 'message': 'Password updated successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/me', methods=['GET'])
def api_me():
    try:
        if current_user.is_authenticated:
            user_data = current_user.to_dict()
            if current_user.role == 'doctor' and current_user.doctor_profile:
                user_data['doctor_profile'] = current_user.doctor_profile.to_dict()
            return jsonify({'authenticated': True, 'user': user_data})
        return jsonify({'authenticated': False})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/doctors', methods=['GET'])
def api_get_doctors():
    try:
        sync_users_from_file_to_db(db, User, DoctorProfile)
        search = request.args.get('search', '').strip()
        specialty = request.args.get('specialty', '').strip()
        location = request.args.get('location', '').strip()

        query = User.query.join(DoctorProfile, User.id == DoctorProfile.user_id).filter(User.role == 'doctor')

        if search:
            query = query.filter(
                or_(
                    User.name.ilike(f'%{search}%'),
                    DoctorProfile.specialty.ilike(f'%{search}%')
                )
            )
        if specialty:
            query = query.filter(DoctorProfile.specialty == specialty)
        if location:
            query = query.filter(DoctorProfile.location.ilike(f'%{location}%'))

        doctors = query.all()
        return jsonify([get_doctor_dict(d) for d in doctors])
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/doctors/<int:id>', methods=['GET'])
def api_get_doctor_detail(id):
    try:
        doctor = User.query.filter_by(id=id, role='doctor').first()
        if not doctor:
            return jsonify({'error': 'Doctor not found'}), 404

        doctor_data = get_doctor_dict(doctor)
        available_days_str = (
            doctor.doctor_profile.available_days
            if doctor.doctor_profile and doctor.doctor_profile.available_days
            else 'Mon,Tue,Wed,Thu,Fri'
        )
        available_days = [d.strip() for d in available_days_str.split(',') if d.strip()]

        slots_template = [
            '9:00 AM', '9:30 AM', '10:00 AM', '10:30 AM',
            '11:00 AM', '11:30 AM', '12:00 PM', '12:30 PM',
            '2:00 PM', '2:30 PM', '3:00 PM', '3:30 PM',
            '4:00 PM', '4:30 PM', '5:00 PM'
        ]

        today = datetime.date.today()
        available_slots = {}

        for i in range(7):
            current_day = today + datetime.timedelta(days=i)
            day_name = current_day.strftime('%a')
            date_str = current_day.isoformat()

            if day_name in available_days:
                booked = Appointment.query.filter(
                    Appointment.doctor_id == id,
                    Appointment.date == current_day,
                    Appointment.status != 'cancelled'
                ).all()
                booked_slots = {b.time_slot for b in booked}
                free_slots = [slot for slot in slots_template if slot not in booked_slots]
                available_slots[date_str] = free_slots
            else:
                available_slots[date_str] = []

        return jsonify({
            'doctor': doctor_data,
            'available_slots': available_slots
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/appointments', methods=['POST'])
@login_required
def api_create_appointment():
    try:
        data = request.get_json() or {}
        doctor_id = data.get('doctor_id')
        date_str = data.get('date')
        time_slot = data.get('time_slot')
        reason = data.get('reason', '')

        if not doctor_id or not date_str or not time_slot:
            return jsonify({'error': 'doctor_id, date, and time_slot are required'}), 400

        parsed_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()

        # Check for slot conflict
        conflict = Appointment.query.filter(
            Appointment.doctor_id == int(doctor_id),
            Appointment.date == parsed_date,
            Appointment.time_slot == time_slot,
            Appointment.status != 'cancelled'
        ).first()

        if conflict:
            return jsonify({'error': 'Selected time slot is already booked for this doctor'}), 409

        appointment = Appointment(
            patient_id=current_user.id,
            doctor_id=int(doctor_id),
            date=parsed_date,
            time_slot=time_slot,
            reason=reason,
            status='pending'
        )
        db.session.add(appointment)
        db.session.commit()

        return jsonify({'success': True, 'appointment': appointment.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/my-appointments', methods=['GET'])
@login_required
def api_my_appointments():
    try:
        appointments = (
            Appointment.query.filter_by(patient_id=current_user.id)
            .order_by(Appointment.date.desc(), Appointment.id.desc())
            .all()
        )
        enriched = []
        for appt in appointments:
            data = appt.to_dict()
            doc = User.query.get(appt.doctor_id)
            data['doctor_name'] = doc.name if doc else 'Doctor'
            data['doctor_specialty'] = (
                doc.doctor_profile.specialty if doc and doc.doctor_profile else 'General'
            )
            data['doctor_location'] = (
                doc.doctor_profile.location if doc and doc.doctor_profile else ''
            )
            data['doctor_phone'] = doc.phone if doc else ''

            presc = Prescription.query.filter_by(appointment_id=appt.id).first()
            data['prescription'] = presc.to_dict() if presc else None

            rev = Review.query.filter_by(appointment_id=appt.id).first()
            data['review'] = rev.to_dict() if rev else None

            enriched.append(data)

        return jsonify(enriched)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/appointments/<int:id>/cancel', methods=['POST'])
@login_required
def api_cancel_appointment(id):
    try:
        appointment = Appointment.query.get(id)
        if not appointment:
            return jsonify({'error': 'Appointment not found'}), 404

        if appointment.patient_id != current_user.id and current_user.role != 'admin':
            return jsonify({'error': 'Unauthorized to cancel this appointment'}), 403

        appointment.status = 'cancelled'
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/medical-history', methods=['GET'])
@login_required
def api_medical_history():
    try:
        completed = (
            Appointment.query.filter_by(patient_id=current_user.id, status='completed')
            .order_by(Appointment.date.desc(), Appointment.id.desc())
            .all()
        )
        result = []
        for appt in completed:
            data = appt.to_dict()
            doc = User.query.get(appt.doctor_id)
            data['doctor_name'] = doc.name if doc else 'Doctor'
            data['doctor_specialty'] = (
                doc.doctor_profile.specialty if doc and doc.doctor_profile else 'General'
            )

            presc = Prescription.query.filter_by(appointment_id=appt.id).first()
            data['prescription'] = presc.to_dict() if presc else None

            result.append(data)

        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/reviews', methods=['POST'])
@login_required
def api_create_review():
    try:
        data = request.get_json() or {}
        appointment_id = data.get('appointment_id')
        rating = data.get('rating')
        comment = data.get('comment', '')

        if not appointment_id or rating is None:
            return jsonify({'error': 'appointment_id and rating are required'}), 400

        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return jsonify({'error': 'Appointment not found'}), 404

        if appointment.patient_id != current_user.id:
            return jsonify({'error': 'You can only review your own appointments'}), 403

        existing = Review.query.filter_by(appointment_id=appointment.id).first()
        if existing:
            existing.rating = int(rating)
            existing.comment = comment
            review = existing
        else:
            review = Review(
                patient_id=current_user.id,
                doctor_id=appointment.doctor_id,
                appointment_id=appointment.id,
                rating=int(rating),
                comment=comment
            )
            db.session.add(review)

        db.session.flush()

        # Recalculate doctor avg rating
        all_reviews = Review.query.filter_by(doctor_id=appointment.doctor_id).all()
        if all_reviews:
            avg_rating = round(sum(r.rating for r in all_reviews) / len(all_reviews), 2)
            total_reviews = len(all_reviews)
            doc_user = User.query.get(appointment.doctor_id)
            if doc_user and doc_user.doctor_profile:
                doc_user.doctor_profile.rating = avg_rating
                doc_user.doctor_profile.total_reviews = total_reviews

        db.session.commit()
        return jsonify({'success': True, 'review': review.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/doctor/dashboard', methods=['GET'])
@login_required
def api_doctor_dashboard():
    try:
        if current_user.role != 'doctor':
            return jsonify({'error': 'Doctor role required'}), 403

        today = datetime.date.today()
        today_appointments = (
            Appointment.query.filter_by(doctor_id=current_user.id, date=today)
            .order_by(Appointment.time_slot)
            .all()
        )

        today_list = []
        for appt in today_appointments:
            d = appt.to_dict()
            pat = User.query.get(appt.patient_id)
            d['patient_name'] = pat.name if pat else 'Patient'
            d['patient_phone'] = pat.phone if pat else ''
            d['patient_email'] = pat.email if pat else ''
            today_list.append(d)

        all_doc_appts = Appointment.query.filter_by(doctor_id=current_user.id).all()
        unique_patients = len(set(a.patient_id for a in all_doc_appts))
        total_appts = len(all_doc_appts)
        completed_count = sum(1 for a in all_doc_appts if a.status == 'completed')
        pending_count = sum(1 for a in all_doc_appts if a.status == 'pending')

        stats = {
            'total_patients': unique_patients,
            'total_appointments': total_appts,
            'completed_count': completed_count,
            'pending_count': pending_count
        }

        reviews = (
            Review.query.filter_by(doctor_id=current_user.id)
            .order_by(Review.created_at.desc())
            .limit(5)
            .all()
        )
        recent_reviews = []
        for r in reviews:
            rd = r.to_dict()
            pat = User.query.get(r.patient_id)
            rd['patient_name'] = pat.name if pat else 'Patient'
            recent_reviews.append(rd)

        return jsonify({
            'today_appointments': today_list,
            'stats': stats,
            'recent_reviews': recent_reviews
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/doctor/appointments', methods=['GET'])
@login_required
def api_doctor_appointments():
    try:
        if current_user.role != 'doctor':
            return jsonify({'error': 'Doctor role required'}), 403

        appointments = (
            Appointment.query.filter_by(doctor_id=current_user.id)
            .order_by(Appointment.date.desc(), Appointment.id.desc())
            .all()
        )
        enriched = []
        for a in appointments:
            d = a.to_dict()
            pat = User.query.get(a.patient_id)
            d['patient_name'] = pat.name if pat else 'Patient'
            d['patient_phone'] = pat.phone if pat else ''
            d['patient_email'] = pat.email if pat else ''

            presc = Prescription.query.filter_by(appointment_id=a.id).first()
            d['prescription'] = presc.to_dict() if presc else None

            rev = Review.query.filter_by(appointment_id=a.id).first()
            d['review'] = rev.to_dict() if rev else None

            enriched.append(d)

        return jsonify(enriched)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/doctor/appointments/<int:id>/complete', methods=['POST'])
@login_required
def api_complete_appointment(id):
    try:
        if current_user.role != 'doctor':
            return jsonify({'error': 'Doctor role required'}), 403

        appointment = Appointment.query.get(id)
        if not appointment:
            return jsonify({'error': 'Appointment not found'}), 404

        if appointment.doctor_id != current_user.id:
            return jsonify({'error': 'Unauthorized to modify this appointment'}), 403

        data = request.get_json() or {}
        appointment.status = 'completed'
        if 'notes' in data:
            appointment.notes = data.get('notes')

        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/doctor/prescriptions', methods=['POST'])
@login_required
def api_create_prescription():
    try:
        if current_user.role != 'doctor':
            return jsonify({'error': 'Doctor role required'}), 403

        data = request.get_json() or {}
        appointment_id = data.get('appointment_id')
        medications = data.get('medications', '')
        diagnosis = data.get('diagnosis', '')
        instructions = data.get('instructions', '')

        if not appointment_id:
            return jsonify({'error': 'appointment_id is required'}), 400

        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return jsonify({'error': 'Appointment not found'}), 404

        if appointment.doctor_id != current_user.id:
            return jsonify({'error': 'Unauthorized for this appointment'}), 403

        prescription = Prescription.query.filter_by(appointment_id=appointment.id).first()
        if prescription:
            prescription.medications = medications
            prescription.diagnosis = diagnosis
            prescription.instructions = instructions
        else:
            prescription = Prescription(
                appointment_id=appointment.id,
                doctor_id=current_user.id,
                patient_id=appointment.patient_id,
                medications=medications,
                diagnosis=diagnosis,
                instructions=instructions
            )
            db.session.add(prescription)

        db.session.commit()
        return jsonify({'success': True, 'prescription': prescription.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/doctor/schedule', methods=['GET', 'POST'])
@login_required
def api_doctor_schedule():
    try:
        if current_user.role != 'doctor':
            return jsonify({'error': 'Doctor role required'}), 403

        profile = current_user.doctor_profile

        if request.method == 'POST':
            data = request.get_json() or {}
            available_days = data.get('available_days')
            if not available_days:
                return jsonify({'error': 'available_days is required'}), 400

            if not profile:
                profile = DoctorProfile(user_id=current_user.id, available_days=available_days)
                db.session.add(profile)
            else:
                profile.available_days = available_days

            db.session.commit()
            return jsonify({'success': True})

        # GET request
        available_days = (
            profile.available_days
            if profile and profile.available_days
            else 'Mon,Tue,Wed,Thu,Fri'
        )

        today = datetime.date.today()
        upcoming = (
            Appointment.query.filter(
                Appointment.doctor_id == current_user.id,
                Appointment.date >= today,
                Appointment.status != 'cancelled'
            )
            .order_by(Appointment.date.asc(), Appointment.time_slot.asc())
            .all()
        )

        upcoming_booked = []
        for appt in upcoming:
            pat = User.query.get(appt.patient_id)
            upcoming_booked.append({
                'id': appt.id,
                'date': appt.date.isoformat(),
                'time_slot': appt.time_slot,
                'patient_name': pat.name if pat else 'Patient',
                'status': appt.status,
                'reason': appt.reason
            })

        return jsonify({
            'available_days': available_days,
            'upcoming_appointments': upcoming_booked
        })
    except Exception as e:
        if request.method == 'POST':
            db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/doctor/patients', methods=['GET'])
@login_required
def api_doctor_patients():
    try:
        if current_user.role != 'doctor':
            return jsonify({'error': 'Doctor role required'}), 403

        appts = Appointment.query.filter_by(doctor_id=current_user.id).all()
        patient_map = {}

        for a in appts:
            pid = a.patient_id
            if pid not in patient_map:
                patient = User.query.get(pid)
                patient_map[pid] = {
                    'patient_id': pid,
                    'name': patient.name if patient else 'Unknown',
                    'email': patient.email if patient else '',
                    'phone': patient.phone if patient else '',
                    'visit_count': 0,
                    'last_visit': None
                }
            patient_map[pid]['visit_count'] += 1
            if patient_map[pid]['last_visit'] is None or a.date > patient_map[pid]['last_visit']:
                patient_map[pid]['last_visit'] = a.date

        result = []
        for pid, pdata in patient_map.items():
            item = dict(pdata)
            item['last_visit'] = item['last_visit'].isoformat() if item['last_visit'] else None
            result.append(item)

        result.sort(key=lambda x: x['visit_count'], reverse=True)
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/admin/stats', methods=['GET'])
@login_required
def api_admin_stats():
    try:
        if current_user.role != 'admin':
            return jsonify({'error': 'Admin role required'}), 403

        total_doctors = User.query.filter_by(role='doctor').count()
        total_patients = User.query.filter_by(role='patient').count()
        total_appointments = Appointment.query.count()

        status_counts = {
            'pending': Appointment.query.filter_by(status='pending').count(),
            'confirmed': Appointment.query.filter_by(status='confirmed').count(),
            'completed': Appointment.query.filter_by(status='completed').count(),
            'cancelled': Appointment.query.filter_by(status='cancelled').count()
        }

        specialty_query = (
            db.session.query(DoctorProfile.specialty, func.count(Appointment.id))
            .join(User, DoctorProfile.user_id == User.id)
            .join(Appointment, Appointment.doctor_id == User.id)
            .group_by(DoctorProfile.specialty)
            .all()
        )
        appointments_by_specialty = [
            {'specialty': spec or 'General', 'count': count}
            for spec, count in specialty_query
        ]

        doctors = User.query.filter_by(role='doctor').all()
        doc_stats = []
        for d in doctors:
            prof = d.doctor_profile
            appt_count = Appointment.query.filter_by(doctor_id=d.id).count()
            doc_stats.append({
                'id': d.id,
                'name': d.name,
                'specialty': prof.specialty if prof else 'General',
                'rating': prof.rating if prof else 0.0,
                'total_reviews': prof.total_reviews if prof else 0,
                'total_appointments': appt_count
            })
        top_doctors = sorted(doc_stats, key=lambda x: (x['rating'], x['total_appointments']), reverse=True)[:5]

        recent = (
            Appointment.query.order_by(Appointment.created_at.desc(), Appointment.id.desc())
            .limit(10)
            .all()
        )
        recent_appointments = []
        for a in recent:
            pat = User.query.get(a.patient_id)
            doc = User.query.get(a.doctor_id)
            ad = a.to_dict()
            ad['patient_name'] = pat.name if pat else 'Patient'
            ad['doctor_name'] = doc.name if doc else 'Doctor'
            ad['doctor_specialty'] = (
                doc.doctor_profile.specialty if doc and doc.doctor_profile else 'General'
            )
            recent_appointments.append(ad)

        return jsonify({
            'total_doctors': total_doctors,
            'total_patients': total_patients,
            'total_appointments': total_appointments,
            'appointments_by_status': status_counts,
            'appointments_by_specialty': appointments_by_specialty,
            'top_doctors': top_doctors,
            'recent_appointments': recent_appointments
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/admin/doctors', methods=['GET'])
@login_required
def api_admin_doctors():
    try:
        if current_user.role != 'admin':
            return jsonify({'error': 'Admin role required'}), 403

        doctors = User.query.filter_by(role='doctor').all()
        return jsonify([get_doctor_dict(d) for d in doctors])
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/admin/appointments', methods=['GET'])
@login_required
def api_admin_appointments():
    try:
        if current_user.role != 'admin':
            return jsonify({'error': 'Admin role required'}), 403

        appointments = (
            Appointment.query.order_by(Appointment.date.desc(), Appointment.id.desc())
            .all()
        )
        result = []
        for a in appointments:
            d = a.to_dict()
            pat = User.query.get(a.patient_id)
            doc = User.query.get(a.doctor_id)
            d['patient_name'] = pat.name if pat else 'Patient'
            d['patient_email'] = pat.email if pat else ''
            d['patient_phone'] = pat.phone if pat else ''
            d['doctor_name'] = doc.name if doc else 'Doctor'
            d['doctor_specialty'] = (
                doc.doctor_profile.specialty if doc and doc.doctor_profile else 'General'
            )
            result.append(d)

        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    app.run(debug=True, port=5000)
