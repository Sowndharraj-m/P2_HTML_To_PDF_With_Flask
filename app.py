from flask import Flask, render_template, request, redirect, url_for, flash, make_response
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import io

# Try to import weasyprint for PDF generation
try:
    from weasyprint import HTML
    WEASYPRINT_AVAILABLE = True
except ImportError:
    WEASYPRINT_AVAILABLE = False

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///tuition_fees.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Student Model
class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    fee_amount = db.Column(db.Float, nullable=False)
    paid_amount = db.Column(db.Float, default=0.0)
    paid_date = db.Column(db.Date, nullable=True)
    balance = db.Column(db.Float, default=0.0)
    paid_status = db.Column(db.String(20), default='Not Done')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Student {self.name}>'

# Create database tables
with app.app_context():
    db.create_all()

# Home Page - List all students
@app.route('/')
def index():
    students = Student.query.order_by(Student.created_at.desc()).all()
    
    # Calculate statistics
    total_students = len(students)
    total_fees = sum(s.fee_amount for s in students)
    total_paid = sum(s.paid_amount for s in students)
    total_balance = sum(s.balance for s in students)
    paid_count = len([s for s in students if s.paid_status == 'Done'])
    
    return render_template('index.html', 
                         students=students,
                         total_students=total_students,
                         total_fees=total_fees,
                         total_paid=total_paid,
                         total_balance=total_balance,
                         paid_count=paid_count)

# Add new student
@app.route('/add', methods=['GET', 'POST'])
def add_student():
    if request.method == 'POST':
        name = request.form['name']
        fee_amount = float(request.form['fee_amount'])
        paid_amount = float(request.form.get('paid_amount', 0))
        paid_date_str = request.form.get('paid_date', '')
        
        # Calculate balance
        balance = fee_amount - paid_amount
        
        # Determine payment status
        if balance <= 0:
            paid_status = 'Done'
            balance = 0
        else:
            paid_status = 'Not Done'
        
        # Parse paid date
        paid_date = None
        if paid_date_str:
            paid_date = datetime.strptime(paid_date_str, '%Y-%m-%d').date()
        
        # Create new student record
        new_student = Student(
            name=name,
            fee_amount=fee_amount,
            paid_amount=paid_amount,
            paid_date=paid_date,
            balance=balance,
            paid_status=paid_status
        )
        
        db.session.add(new_student)
        db.session.commit()
        
        flash(f'Student "{name}" added successfully!', 'success')
        return redirect(url_for('index'))
    
    return render_template('add.html')

# Edit student
@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_student(id):
    student = Student.query.get_or_404(id)
    
    if request.method == 'POST':
        student.name = request.form['name']
        student.fee_amount = float(request.form['fee_amount'])
        student.paid_amount = float(request.form.get('paid_amount', 0))
        paid_date_str = request.form.get('paid_date', '')
        
        # Calculate balance
        student.balance = student.fee_amount - student.paid_amount
        
        # Determine payment status
        if student.balance <= 0:
            student.paid_status = 'Done'
            student.balance = 0
        else:
            student.paid_status = 'Not Done'
        
        # Parse paid date
        if paid_date_str:
            student.paid_date = datetime.strptime(paid_date_str, '%Y-%m-%d').date()
        else:
            student.paid_date = None
        
        db.session.commit()
        
        flash(f'Student "{student.name}" updated successfully!', 'success')
        return redirect(url_for('index'))
    
    return render_template('edit.html', student=student)

# Delete student
@app.route('/delete/<int:id>')
def delete_student(id):
    student = Student.query.get_or_404(id)
    name = student.name
    
    db.session.delete(student)
    db.session.commit()
    
    flash(f'Student "{name}" deleted successfully!', 'danger')
    return redirect(url_for('index'))

# Update payment status (quick toggle)
@app.route('/toggle_status/<int:id>')
def toggle_status(id):
    student = Student.query.get_or_404(id)
    
    if student.paid_status == 'Done':
        student.paid_status = 'Not Done'
    else:
        student.paid_status = 'Done'
        student.paid_amount = student.fee_amount
        student.balance = 0
        student.paid_date = datetime.now().date()
    
    db.session.commit()
    
    flash(f'Payment status updated for "{student.name}"!', 'info')
    return redirect(url_for('index'))

# Generate PDF Report
@app.route('/export_pdf')
def export_pdf():
    students = Student.query.order_by(Student.created_at.desc()).all()
    
    # Calculate statistics
    total_students = len(students)
    total_fees = sum(s.fee_amount for s in students)
    total_paid = sum(s.paid_amount for s in students)
    total_balance = sum(s.balance for s in students)
    paid_count = len([s for s in students if s.paid_status == 'Done'])
    
    # Render the PDF template
    html_content = render_template('pdf_report.html',
                                   students=students,
                                   total_students=total_students,
                                   total_fees=total_fees,
                                   total_paid=total_paid,
                                   total_balance=total_balance,
                                   paid_count=paid_count,
                                   generated_date=datetime.now().strftime('%d-%m-%Y %H:%M'))
    
    if WEASYPRINT_AVAILABLE:
        # Generate PDF using WeasyPrint
        pdf = HTML(string=html_content).write_pdf()
        
        response = make_response(pdf)
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = 'attachment; filename=tuition_fee_report.pdf'
        return response
    else:
        # Return printable HTML page (user can print to PDF from browser)
        return html_content

if __name__ == '__main__':
    app.run(debug=True)
