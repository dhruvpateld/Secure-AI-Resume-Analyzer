from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import smtplib, random, os
from datetime import datetime, timedelta
from dotenv import load_dotenv
from services.resume_processor import extract_text_from_pdf, score_resume_simple, analyze_resume_details
from flask_sqlalchemy import SQLAlchemy

# Load environment variables from .env
load_dotenv()

app = Flask(__name__)
app.secret_key = "supersecretkey"

# PostgreSQL config
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:admin@localhost:5432/resume'
# app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:root@localhost:5433/resume'
app.config['UPLOAD_FOLDER'] = 'uploads'

db = SQLAlchemy(app)

# Database model
class Users(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    otp = db.Column(db.String(6))
    otp_expiry = db.Column(db.DateTime)
    role = db.Column(db.String(50), nullable=False, default='user') 

class Job(db.Model):
    __tablename__ = 'job'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(250), nullable=False)
    description = db.Column(db.Text, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    resumes = db.relationship('Resume', backref='job', lazy=True, cascade='all, delete-orphan')

class Resume(db.Model):
    __tablename__ = 'resume'
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey('job.id'), nullable=False)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    filename = db.Column(db.String(300), nullable=False)
    filepath = db.Column(db.String(1024), nullable=False)
    extracted_text = db.Column(db.Text, nullable=True)
    score = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(20), default='pending')  # 'approved' or 'rejected' or 'pending'
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    detailed_analysis = db.Column(db.Text, nullable=True)  # JSON string for detailed analysis

# Route: Login Page
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = Users.query.filter_by(email=email).first()

        if user and check_password_hash(user.password_hash, password):
            # Generate OTP
            otp = str(random.randint(100000, 999999))
            user.otp = otp
            user.otp_expiry = datetime.now() + timedelta(minutes=5)
            db.session.commit()

            send_otp_email(email, otp)
            session['email'] = email
            flash("OTP sent to your email.", "info")
            return redirect(url_for('otp_verify'))
        else:
            flash("Invalid email or password.", "danger")
    return render_template('login.html')


# Route: OTP Verification
@app.route('/otp', methods=['GET', 'POST'])
def otp_verify():
    if request.method == 'POST':
        entered_otp = request.form['otp']
        user = Users.query.filter_by(email=session.get('email')).first()

        if user and user.otp == entered_otp and datetime.now() < user.otp_expiry:
            # Store user data in session
            session['user'] = {
                'id': user.id,
                'email': user.email,
                'role': user.role
            }
            flash("Login successful!", "success")
            return redirect(url_for('success'))
        else:
            flash("Invalid or expired OTP.", "danger")
            return redirect(url_for('otp_verify'))
    return render_template('otp.html')

# ✅ NEW: Resend OTP Route
@app.route('/resend_otp')
def resend_otp():
    email = session.get('email')
    if not email:
        flash("Session expired. Please login again.", "warning")
        return redirect(url_for('login'))

    user = Users.query.filter_by(email=email).first()
    if user:
        # Generate new OTP
        new_otp = str(random.randint(100000, 999999))
        user.otp = new_otp
        user.otp_expiry = datetime.now() + timedelta(minutes=5)
        db.session.commit()

        send_otp_email(email, new_otp)
        flash("A new OTP has been sent to your email.", "info")
    else:
        flash("User not found. Please login again.", "danger")
        return redirect(url_for('login'))

    return redirect(url_for('otp_verify'))


@app.route('/success')
def success():
    # Get user from session
    user = session.get('user')
    if not user:
        flash("Session expired. Please login again.", "warning")
        return redirect(url_for('login'))
    
    # Render success page with user role for JavaScript redirect
    return render_template('success.html', user_role=user.get('role'))


# Function to send OTP
def send_otp_email(to_email, otp):
    sender = os.getenv("EMAIL_USER")
    password = os.getenv("EMAIL_PASS")

    if not sender or not password:
        raise ValueError("Email credentials are missing in .env file")

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(sender, password)
        message = f"Subject: OTP Code for Resume App\n\nYour OTP code is {otp}. It expires in 5 minutes."
        server.sendmail(sender, to_email, message)


# Route: Register Page
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        confirm = request.form['confirm']
        role = request.form['role']  # Get role from form

        # Check if passwords match
        if password != confirm:
            flash("Passwords do not match.", "danger")
            return redirect(url_for('register'))

        # Check if user already exists
        if Users.query.filter_by(email=email).first():
            flash("Email already registered.", "warning")
            return redirect(url_for('register'))

        # Hash password and create new user
        hashed_pw = generate_password_hash(password)
        new_user = Users(email=email, password_hash=hashed_pw, role=role)
        db.session.add(new_user)
        db.session.commit()

        flash(f"Account created successfully as {role}! Please login.", "success")
        return redirect(url_for('login'))

    return render_template('register.html')


# Route: Forgot Password
@app.route('/forgot', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form['email']
        user = Users.query.filter_by(email=email).first()

        if not user:
            flash("Email not found.", "danger")
            return redirect(url_for('forgot_password'))

        # Generate OTP
        otp = str(random.randint(100000, 999999))
        user.otp = otp
        user.otp_expiry = datetime.now() + timedelta(minutes=5)
        db.session.commit()

        send_otp_email(email, otp)
        session['reset_email'] = email
        flash("An OTP has been sent to your email.", "info")
        return redirect(url_for('reset_password'))

    return render_template('forgot_password.html')


# Route: Reset Password
@app.route('/reset', methods=['GET', 'POST'])
def reset_password():
    if request.method == 'POST':
        entered_otp = request.form['otp']
        new_password = request.form['password']
        confirm_password = request.form['confirm']

        email = session.get('reset_email')
        user = Users.query.filter_by(email=email).first()

        if not user:
            flash("Session expired or invalid request.", "danger")
            return redirect(url_for('forgot_password'))

        if user.otp != entered_otp or datetime.now() > user.otp_expiry:
            flash("Invalid or expired OTP.", "danger")
            return redirect(url_for('reset_password'))

        if new_password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for('reset_password'))

        # Update password
        user.password_hash = generate_password_hash(new_password)
        user.otp = None
        user.otp_expiry = None
        db.session.commit()

        flash("Password reset successful! You can now log in.", "success")
        return redirect(url_for('login'))

    return render_template('reset_password.html')

@app.route('/resend-reset-otp', methods=['POST'])
def resend_reset_otp():
    email = session.get('reset_email')  # make sure you store this in session
    user = Users.query.filter_by(email=email).first()

    if user:
        otp = str(random.randint(100000, 999999))
        user.otp = otp
        user.otp_expiry = datetime.now() + timedelta(minutes=5)
        db.session.commit()

        send_otp_email(email, otp)
        flash("A new OTP has been sent to your email.", "info")
    else:
        flash("Something went wrong. Please try again.", "danger")

    return redirect(url_for('reset_password'))


# ==================== ADMIN ROUTES ====================

def require_admin():
    u = session.get('user')
    if not u or u.get('role') != 'admin':
        abort(403)

@app.route('/admin/jobs')
def admin_list_jobs():
    require_admin()
    jobs = Job.query.order_by(Job.created_at.desc()).all()
    return render_template('admin_jobs.html', jobs=jobs)

@app.route('/admin/job/create', methods=['POST'])
def admin_create_job():
    require_admin()
    title = request.form.get('title')
    description = request.form.get('description')
    job = Job(title=title, description=description, created_by=session['user']['id'])
    db.session.add(job)
    db.session.commit()
    return redirect(url_for('admin_list_jobs'))

@app.route('/admin/job/<int:job_id>/resumes')
def admin_view_resumes(job_id):
    require_admin()
    job = Job.query.get_or_404(job_id)
    resumes = job.resumes
    return render_template('admin_job_resumes.html', job=job, resumes=resumes)

@app.route('/admin/job/<int:job_id>/edit', methods=['GET'])
def admin_edit_job(job_id):
    require_admin()
    job = Job.query.get_or_404(job_id)
    return render_template('admin_edit_job.html', job=job)

@app.route('/admin/job/<int:job_id>/update', methods=['POST'])
def admin_update_job(job_id):
    require_admin()
    job = Job.query.get_or_404(job_id)

    job.title = request.form.get('title')
    job.description = request.form.get('description')
    db.session.commit()

    flash('Job updated successfully!', 'success')
    return redirect(url_for('admin_list_jobs'))


@app.route('/admin/job/<int:job_id>/delete', methods=['POST'])
def admin_delete_job(job_id):
    require_admin()
    job = Job.query.get_or_404(job_id)
    db.session.delete(job)
    db.session.commit()
    return redirect(url_for('admin_list_jobs'))


# ==================== HR ROUTES ====================

def require_hr():
    u = session.get('user')
    if not u or u.get('role') != 'hr':
        abort(403)

ALLOWED_EXTENSIONS = {'pdf'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/hr/jobs')
def hr_list_jobs():
    require_hr()
    jobs = Job.query.order_by(Job.created_at.desc()).all()
    return render_template('hr_jobs.html', jobs=jobs)

@app.route('/hr/job/<int:job_id>/upload', methods=['POST'])
def hr_upload_resume(job_id):
    require_hr()
    if 'resume' not in request.files:
        return 'No file part', 400
    file = request.files['resume']
    if file.filename == '':
        return 'No selected file', 400
    if file and allowed_file(file.filename):
        filename = secure_filename(f"{session['user']['id']}_{file.filename}")
        upload_dir = app.config['UPLOAD_FOLDER']
        os.makedirs(upload_dir, exist_ok=True)
        save_path = os.path.join(upload_dir, filename)
        file.save(save_path)

        extracted_text = extract_text_from_pdf(save_path) or ''
        job = Job.query.get_or_404(job_id)
        # score_percent, sim = score_resume_tfidf(extracted_text, job.description)
        score_percent, sim = score_resume_simple(extracted_text, job.description)
        
        # Get detailed analysis
        detailed_analysis = analyze_resume_details(extracted_text, job.description)
        import json
        detailed_analysis_json = json.dumps(detailed_analysis)
        
        threshold = float(request.form.get('threshold', 40.0))
        status = 'approved' if score_percent >= threshold else 'rejected'

        resume = Resume(job_id=job_id, uploaded_by=session['user']['id'],
                        filename=filename, filepath=save_path,
                        extracted_text=extracted_text, score=round(score_percent,2), status=status,
                        detailed_analysis=detailed_analysis_json)
        db.session.add(resume)
        db.session.commit()
        return redirect(url_for('hr_list_jobs'))
    return 'File type not allowed', 400

@app.route('/hr/uploads/<path:filename>')
def hr_uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)

@app.route('/admin/debug-resume/<int:resume_id>')
def debug_resume(resume_id):
    """Debug route to check resume data"""
    require_admin()
    try:
        resume = Resume.query.get_or_404(resume_id)
        return {
            'id': resume.id,
            'filename': resume.filename,
            'has_detailed_analysis': bool(resume.detailed_analysis),
            'detailed_analysis_length': len(resume.detailed_analysis) if resume.detailed_analysis else 0,
            'detailed_analysis_preview': resume.detailed_analysis[:200] if resume.detailed_analysis else None
        }
    except Exception as e:
        return {'error': str(e)}

@app.route('/admin/regenerate-analysis/<int:resume_id>', methods=['POST'])
def regenerate_analysis(resume_id):
    """Regenerate detailed analysis for an existing resume"""
    require_admin()
    try:
        resume = Resume.query.get_or_404(resume_id)
        job = Job.query.get_or_404(resume.job_id)
        
        # Regenerate detailed analysis
        detailed_analysis = analyze_resume_details(resume.extracted_text, job.description)
        import json
        detailed_analysis_json = json.dumps(detailed_analysis)
        
        # Update the resume with new analysis
        resume.detailed_analysis = detailed_analysis_json
        db.session.commit()
        
        return {'success': True, 'message': 'Analysis regenerated successfully'}
    
    except Exception as e:
        print(f"[ERROR] Regenerate analysis failed: {e}")
        return {'success': False, 'error': str(e)}


if __name__ == "__main__":
    app.run(debug=True)
