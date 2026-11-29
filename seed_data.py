import os
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")
from datetime import datetime, date, timedelta
import random
from werkzeug.security import generate_password_hash

from models import db, User, DoctorProfile, Appointment, Prescription, Review


def populate_seed_data():
    """Populate initial demo data if no doctors exist in the database yet."""
    if DoctorProfile.query.first() is not None:
        return False

    with db.session.no_autoflush:

        today = date.today()

        # ==========================================
        # 1. Admin User
        # ==========================================
        admin = User(
            name='Admin User',
            email='admin@medcare.com',
            password_hash=generate_password_hash('admin123'),
            role='admin',
            phone='9998887770',
            created_at=datetime.utcnow() - timedelta(days=60)
        )
        db.session.add(admin)

        # ==========================================
        # 2. Doctors and Doctor Profiles
        # ==========================================
        doctors_data = [
            {
                'name': 'Dr. Rajesh Sharma',
                'email': 'dr.sharma@medcare.com',
                'specialty': 'Cardiology',
                'qualification': 'MBBS, MD - Cardiology',
                'experience_years': 15,
                'consultation_fee': 500.0,
                'location': 'Delhi',
                'rating': 4.5,
                'total_reviews': 8,
                'bio': 'Senior Cardiologist specializing in preventive cardiology, coronary interventions, and comprehensive cardiovascular care with over 15 years of clinical excellence.',
                'phone': '9811122231',
                'available_days': 'Mon,Tue,Wed,Thu,Fri'
            },
            {
                'name': 'Dr. Priya Patel',
                'email': 'dr.patel@medcare.com',
                'specialty': 'Dermatology',
                'qualification': 'MBBS, MD - Dermatology',
                'experience_years': 10,
                'consultation_fee': 400.0,
                'location': 'Mumbai',
                'rating': 4.3,
                'total_reviews': 6,
                'bio': 'Board-certified Dermatologist offering advanced aesthetic and clinical dermatology treatments, acne care, eczema therapies, and laser skin solutions.',
                'phone': '9811122232',
                'available_days': 'Mon,Wed,Fri,Sat'
            },
            {
                'name': 'Dr. Amit Kumar',
                'email': 'dr.kumar@medcare.com',
                'specialty': 'Orthopedics',
                'qualification': 'MBBS, MS - Orthopedics',
                'experience_years': 20,
                'consultation_fee': 600.0,
                'location': 'Bangalore',
                'rating': 4.7,
                'total_reviews': 10,
                'bio': 'Renowned Orthopedic Surgeon dedicated to joint replacements, arthroscopy, sports trauma, and chronic arthritis rehabilitation.',
                'phone': '9811122233',
                'available_days': 'Mon,Tue,Thu,Fri'
            },
            {
                'name': 'Dr. Sneha Reddy',
                'email': 'dr.reddy@medcare.com',
                'specialty': 'Neurology',
                'qualification': 'MBBS, DM - Neurology',
                'experience_years': 12,
                'consultation_fee': 700.0,
                'location': 'Hyderabad',
                'rating': 4.4,
                'total_reviews': 5,
                'bio': 'Specialist in clinical neurology, stroke prevention, chronic migraine management, Parkinson’s disease, and neurological rehabilitation.',
                'phone': '9811122234',
                'available_days': 'Tue,Wed,Thu,Fri'
            },
            {
                'name': 'Dr. Vikram Singh',
                'email': 'dr.singh@medcare.com',
                'specialty': 'Pediatrics',
                'qualification': 'MBBS, MD - Pediatrics',
                'experience_years': 8,
                'consultation_fee': 350.0,
                'location': 'Delhi',
                'rating': 4.6,
                'total_reviews': 7,
                'bio': 'Dedicated Pediatrician focusing on neonatology, newborn care, childhood vaccinations, and pediatric nutrition guidance.',
                'phone': '9811122235',
                'available_days': 'Mon,Tue,Wed,Thu,Sat'
            },
            {
                'name': 'Dr. Anita Desai',
                'email': 'dr.desai@medcare.com',
                'specialty': 'General Medicine',
                'qualification': 'MBBS',
                'experience_years': 5,
                'consultation_fee': 300.0,
                'location': 'Mumbai',
                'rating': 4.2,
                'total_reviews': 4,
                'bio': 'Compassionate General Physician addressing common fevers, infections, diabetes, hypertension screening, and holistic preventive lifestyle care.',
                'phone': '9811122236',
                'available_days': 'Mon,Tue,Wed,Thu,Fri'
            },
            {
                'name': 'Dr. Suresh Nair',
                'email': 'dr.nair@medcare.com',
                'specialty': 'ENT',
                'qualification': 'MBBS, MS - ENT',
                'experience_years': 14,
                'consultation_fee': 450.0,
                'location': 'Chennai',
                'rating': 4.5,
                'total_reviews': 6,
                'bio': 'Experienced ENT specialist treating chronic sinus infections, allergic rhinitis, hearing deficiencies, and tonsillar issues.',
                'phone': '9811122237',
                'available_days': 'Mon,Wed,Thu,Fri'
            },
            {
                'name': 'Dr. Meera Joshi',
                'email': 'dr.joshi@medcare.com',
                'specialty': 'Ophthalmology',
                'qualification': 'MBBS, MS - Ophthalmology',
                'experience_years': 11,
                'consultation_fee': 500.0,
                'location': 'Pune',
                'rating': 4.3,
                'total_reviews': 5,
                'bio': 'Expert Ophthalmologist focused on comprehensive eye examinations, glaucoma management, diabetic retinopathy screening, and refractive errors.',
                'phone': '9811122238',
                'available_days': 'Mon,Tue,Thu,Sat'
            }
        ]

        doctors = []
        for d in doctors_data:
            doc_user = User(
                name=d['name'],
                email=d['email'],
                password_hash=generate_password_hash('doctor123'),
                role='doctor',
                phone=d['phone'],
                created_at=datetime.utcnow() - timedelta(days=45)
            )
            db.session.add(doc_user)
            db.session.flush()

            profile = DoctorProfile(
                user_id=doc_user.id,
                specialty=d['specialty'],
                qualification=d['qualification'],
                experience_years=d['experience_years'],
                consultation_fee=d['consultation_fee'],
                bio=d['bio'],
                rating=d['rating'],
                total_reviews=d['total_reviews'],
                location=d['location'],
                available_days=d['available_days']
            )
            db.session.add(profile)
            doctors.append(doc_user)

        # ==========================================
        # 3. Patients
        # ==========================================
        patients_data = [
            {'name': 'Rahul Verma', 'email': 'rahul@example.com', 'phone': '9876543210'},
            {'name': 'Priya Singh', 'email': 'priya@example.com', 'phone': '9876543211'},
            {'name': 'Arjun Nair', 'email': 'arjun@example.com', 'phone': '9876543212'}
        ]

        patients = []
        for p in patients_data:
            patient_user = User(
                name=p['name'],
                email=p['email'],
                password_hash=generate_password_hash('patient123'),
                role='patient',
                phone=p['phone'],
                created_at=datetime.utcnow() - timedelta(days=40)
            )
            db.session.add(patient_user)
            patients.append(patient_user)

        db.session.flush()

        # ==========================================
        # 4. ~15 Appointments (Past & Future)
        # ==========================================
        # Past appointments: completed or cancelled
        # Future appointments: pending or confirmed
        appointments_plan = [
            # Past appointments (completed)
            {
                'patient': patients[0],
                'doctor': doctors[0],  # Dr. Sharma (Cardiology)
                'date': today - timedelta(days=22),
                'time_slot': '10:00 AM',
                'status': 'completed',
                'reason': 'Routine heart checkup and blood pressure monitoring',
                'notes': 'BP slightly elevated at 135/88. Advised low sodium diet and regular brisk walking.'
            },
            {
                'patient': patients[1],
                'doctor': doctors[1],  # Dr. Patel (Dermatology)
                'date': today - timedelta(days=18),
                'time_slot': '11:30 AM',
                'status': 'completed',
                'reason': 'Acne breakout and dry skin irritation',
                'notes': 'Contact dermatitis diagnosed. Prescribed topical soothing lotion and mild cleanser.'
            },
            {
                'patient': patients[2],
                'doctor': doctors[2],  # Dr. Kumar (Orthopedics)
                'date': today - timedelta(days=14),
                'time_slot': '2:30 PM',
                'status': 'completed',
                'reason': 'Persistent right knee pain while climbing stairs',
                'notes': 'Mild ligament strain. Recommended physiotherapy exercises and knee support sleeve.'
            },
            {
                'patient': patients[0],
                'doctor': doctors[4],  # Dr. Singh (Pediatrics)
                'date': today - timedelta(days=10),
                'time_slot': '10:30 AM',
                'status': 'completed',
                'reason': 'Child fever, persistent coughing, and loss of appetite',
                'notes': 'Seasonal flu diagnosed. Prescribed pediatric paracetamol suspension and saline drops.'
            },
            {
                'patient': patients[1],
                'doctor': doctors[5],  # Dr. Desai (General Medicine)
                'date': today - timedelta(days=7),
                'time_slot': '9:30 AM',
                'status': 'completed',
                'reason': 'Body ache, mild fever, and weakness',
                'notes': 'Viral flu. Hydration and rest advised. Follow-up if temperature exceeds 101 F.'
            },
            {
                'patient': patients[2],
                'doctor': doctors[6],  # Dr. Nair (ENT)
                'date': today - timedelta(days=4),
                'time_slot': '12:00 PM',
                'status': 'completed',
                'reason': 'Ear ache and mild hearing fullness',
                'notes': 'Impacted cerumen removed safely. Normal ear canal integrity observed.'
            },
            # Past appointments (cancelled)
            {
                'patient': patients[0],
                'doctor': doctors[3],  # Dr. Reddy (Neurology)
                'date': today - timedelta(days=12),
                'time_slot': '3:00 PM',
                'status': 'cancelled',
                'reason': 'Severe headache and light sensitivity',
                'notes': 'Patient had to reschedule due to urgent out-of-town travel.'
            },
            {
                'patient': patients[1],
                'doctor': doctors[7],  # Dr. Meera Joshi (Ophthalmology)
                'date': today - timedelta(days=5),
                'time_slot': '4:00 PM',
                'status': 'cancelled',
                'reason': 'Blurry vision and eye strain after work',
                'notes': 'Cancelled by patient.'
            },
            # Today's appointments (for doctor dashboard display)
            {
                'patient': patients[0],
                'doctor': doctors[0],  # Dr. Sharma
                'date': today,
                'time_slot': '10:00 AM',
                'status': 'confirmed',
                'reason': 'Cardiology follow-up after low salt diet trial',
                'notes': None
            },
            {
                'patient': patients[2],
                'doctor': doctors[0],  # Dr. Sharma
                'date': today,
                'time_slot': '11:00 AM',
                'status': 'pending',
                'reason': 'Occasional palpitations after heavy exercise',
                'notes': None
            },
            {
                'patient': patients[1],
                'doctor': doctors[2],  # Dr. Kumar (Orthopedics)
                'date': today,
                'time_slot': '2:00 PM',
                'status': 'confirmed',
                'reason': 'Shoulder stiffness and mobility check',
                'notes': None
            },
            # Future appointments (pending / confirmed)
            {
                'patient': patients[1],
                'doctor': doctors[3],  # Dr. Reddy (Neurology)
                'date': today + timedelta(days=2),
                'time_slot': '11:30 AM',
                'status': 'confirmed',
                'reason': 'Recurring migraine consultations',
                'notes': None
            },
            {
                'patient': patients[0],
                'doctor': doctors[2],  # Dr. Kumar
                'date': today + timedelta(days=3),
                'time_slot': '3:30 PM',
                'status': 'pending',
                'reason': 'Lower back discomfort after gym workout',
                'notes': None
            },
            {
                'patient': patients[2],
                'doctor': doctors[5],  # Dr. Desai
                'date': today + timedelta(days=4),
                'time_slot': '10:00 AM',
                'status': 'confirmed',
                'reason': 'Annual general wellness checkup and blood tests',
                'notes': None
            },
            {
                'patient': patients[1],
                'doctor': doctors[7],  # Dr. Joshi
                'date': today + timedelta(days=6),
                'time_slot': '4:30 PM',
                'status': 'pending',
                'reason': 'Routine eye power check and new prescription glasses',
                'notes': None
            }
        ]

        created_appointments = []
        for appt_info in appointments_plan:
            appt = Appointment(
                patient_id=appt_info['patient'].id,
                doctor_id=appt_info['doctor'].id,
                date=appt_info['date'],
                time_slot=appt_info['time_slot'],
                status=appt_info['status'],
                reason=appt_info['reason'],
                notes=appt_info['notes'],
                created_at=datetime.combine(appt_info['date'] - timedelta(days=2), datetime.min.time())
            )
            db.session.add(appt)
            created_appointments.append((appt, appt_info))

        db.session.flush()

        # Filter completed appointments for reviews & prescriptions
        completed_appts = [a for a, info in created_appointments if info['status'] == 'completed']

        # ==========================================
        # 5. 5 Reviews for Completed Appointments
        # ==========================================
        reviews_data = [
            {
                'appointment': completed_appts[0],  # Dr. Sharma with Rahul
                'rating': 5,
                'comment': 'Dr. Sharma is extremely patient, knowledgeable, and caring. He explained everything about my heart health clearly and relieved my anxiety.'
            },
            {
                'appointment': completed_appts[1],  # Dr. Patel with Priya
                'rating': 5,
                'comment': 'Very experienced doctor! Her diagnosis of my skin allergy was accurate and the prescribed cream resolved the irritation within 3 days.'
            },
            {
                'appointment': completed_appts[2],  # Dr. Kumar with Arjun
                'rating': 4,
                'comment': 'Prompt consultation and genuine advice. Did not prescribe unnecessary tests. The physiotherapy recommendation helped my knee pain.'
            },
            {
                'appointment': completed_appts[3],  # Dr. Singh with Rahul
                'rating': 5,
                'comment': 'Wonderful pediatrician! Extremely gentle with my toddler and answered all our parenting concerns with warmth and patience.'
            },
            {
                'appointment': completed_appts[4],  # Dr. Desai with Priya
                'rating': 4,
                'comment': 'Thorough general checkup. Dr. Desai took time to understand my daily routine and gave great lifestyle tips alongside medicines.'
            }
        ]

        for r in reviews_data:
            rev = Review(
                patient_id=r['appointment'].patient_id,
                doctor_id=r['appointment'].doctor_id,
                appointment_id=r['appointment'].id,
                rating=r['rating'],
                comment=r['comment'],
                created_at=datetime.utcnow() - timedelta(days=2)
            )
            db.session.add(rev)

        # ==========================================
        # 6. 3 Prescriptions for Completed Appointments
        # ==========================================
        prescriptions_data = [
            {
                'appointment': completed_appts[0],  # Dr. Sharma with Rahul
                'medications': '1. Telmisartan 40mg (1 tablet once daily in morning)\n2. Atorvastatin 10mg (1 tablet at bedtime)\n3. CoQ10 100mg (1 capsule daily after lunch)',
                'diagnosis': 'Stage 1 Essential Hypertension with mild dyslipidemia',
                'instructions': 'Monitor blood pressure every 3 days. Reduce salt intake to under 5g/day. Walk for at least 30 minutes 5 days a week. Follow up after 4 weeks.'
            },
            {
                'appointment': completed_appts[1],  # Dr. Patel with Priya
                'medications': '1. Desonide Lotion 0.05% (apply thin layer twice daily)\n2. Cetirizine 10mg (1 tablet at bedtime for 7 days)\n3. Gentle Hydrating Cleanser (use twice daily)',
                'diagnosis': 'Mild Contact Dermatitis & Xerosis Cutis',
                'instructions': 'Avoid hot water on face. Do not use harsh scented soaps or scrubs. Keep skin hydrated with unscented moisturizers.'
            },
            {
                'appointment': completed_appts[3],  # Dr. Singh with Rahul
                'medications': '1. Paracetamol 250mg/5ml Suspension (5ml every 6 hours if temp > 100 F)\n2. Saline Nasal Spray (2 drops in each nostril thrice daily)\n3. Zincovit syrup (5ml once daily after breakfast for 10 days)',
                'diagnosis': 'Acute Viral Upper Respiratory Infection (Seasonal Flu)',
                'instructions': 'Ensure adequate fluid intake. Keep the child well rested. If fever persists past 3 days or breathing difficulty occurs, visit clinic immediately.'
            }
        ]

        for p in prescriptions_data:
            presc = Prescription(
                appointment_id=p['appointment'].id,
                doctor_id=p['appointment'].doctor_id,
                patient_id=p['appointment'].patient_id,
                medications=p['medications'],
                diagnosis=p['diagnosis'],
                instructions=p['instructions'],
                created_at=datetime.utcnow() - timedelta(days=5)
            )
            db.session.add(presc)

        db.session.commit()
        print('Database seeded successfully!')
        return True


def seed():
    from app import app
    with app.app_context():
        db.drop_all()
        db.create_all()
        populate_seed_data()


if __name__ == '__main__':
    seed()
