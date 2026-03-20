import os  # كانت مكتوبة I كابيتال وصلحتها
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, send_file
from flask_sqlalchemy import SQLAlchemy
import pandas as pd

app = Flask(__name__)

# إعدادات قاعدة البيانات والمجلدات
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'hr_master_v2.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

db = SQLAlchemy(app)

# --- الجداول --- (نفس اللي عندك)
class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    national_id = db.Column(db.String(14), unique=True, nullable=False)
    birth_date = db.Column(db.String(20))
    phone = db.Column(db.String(15))
    address = db.Column(db.Text)
    hiring_year = db.Column(db.Integer)
    military_status = db.Column(db.String(50))
    basic_salary = db.Column(db.Float, default=0.0)
    photo = db.Column(db.String(200))
    mil_cert = db.Column(db.String(200))
    birth_cert = db.Column(db.String(200))
    grad_cert = db.Column(db.String(200))
    investigations = db.relationship('Investigation', backref='employee', lazy=True)

class Investigation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    emp_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    inv_date = db.Column(db.String(20))
    reason = db.Column(db.Text)
    action = db.Column(db.Text)
    deduction_amount = db.Column(db.Float, default=0.0)

class GeneralFile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100))
    filename = db.Column(db.String(200))
    upload_date = db.Column(db.DateTime, default=datetime.utcnow)

def get_birth_from_id(nid):
    try:
        century = "19" if nid[0] == "2" else "20"
        return f"{nid[5:7]}-{nid[3:5]}-{century}{nid[1:3]}"
    except: return "غير معروف"

# --- المسارات ---

@app.route('/')
def index():
    search = request.args.get('search')
    query = Employee.query
    if search:
        query = query.filter((Employee.name.like(f'%{search}%')) | (Employee.national_id == search) | (Employee.phone == search))
    return render_template('index.html', employees=query.all())

@app.route('/add_employee', methods=['GET', 'POST'])
def add_employee():
    if request.method == 'POST':
        nid = request.form['national_id']
        files = {}
        for f in ['photo', 'mil_cert', 'birth_cert', 'grad_cert']:
            file = request.files.get(f)
            if file and file.filename != '':
                filename = f"{nid}_{f}_{file.filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                files[f] = filename
        
        new_emp = Employee(
            name=request.form['name'], national_id=nid,
            birth_date=get_birth_from_id(nid), phone=request.form['phone'],
            address=request.form['address'], hiring_year=request.form['hiring_year'],
            military_status=request.form['military_status'],
            basic_salary=float(request.form.get('basic_salary', 0)), **files
        )
        db.session.add(new_emp)
        db.session.commit()
        return redirect(url_for('index'))
    return render_template('add_employee.html')

# السطر اللي كان ناقصك ومسبب الـ 404
@app.route('/export')
def export():
    emps = Employee.query.all()
    data = []
    for e in emps:
        data.append({
            'الاسم': e.name,
            'الرقم القومي': e.national_id,
            'الموبايل': e.phone,
            'الراتب الأساسي': e.basic_salary
        })
    df = pd.DataFrame(data)
    path = os.path.join(app.config['UPLOAD_FOLDER'], 'HR_Report.xlsx')
    df.to_excel(path, index=False)
    return send_file(path, as_attachment=True)

@app.route('/payroll')
def payroll():
    emps = Employee.query.all()
    payroll_data = []
    for e in emps:
        total_deductions = sum([inv.deduction_amount for inv in e.investigations])
        net_salary = e.basic_salary - total_deductions
        payroll_data.append({
            'name': e.name,
            'basic': e.basic_salary,
            'deductions': total_deductions,
            'net': net_salary
        })
    return render_template('payroll.html', payroll=payroll_data)

@app.route('/investigate', methods=['POST'])
def investigate():
    new_inv = Investigation(
        emp_id=request.form['emp_id'], 
        inv_date=request.form['inv_date'],
        reason=request.form['reason'], 
        action=request.form['action'],
        deduction_amount=float(request.form.get('deduction', 0))
    )
    db.session.add(new_inv)
    db.session.commit()
    return redirect(url_for('index'))

@app.route('/archive', methods=['GET', 'POST'])
def archive():
    if request.method == 'POST':
        file = request.files.get('file')
        if file:
            filename = f"doc_{datetime.now().timestamp()}_{file.filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            db.session.add(GeneralFile(title=request.form['title'], filename=filename))
            db.session.commit()
    return render_template('archive.html', files=GeneralFile.query.all())

@app.route('/update_salary', methods=['POST'])
def update_salary():
    emp_name = request.form['emp_name']
    new_salary = float(request.form['new_salary'])
    emp = Employee.query.filter_by(name=emp_name).first()
    if emp:
        emp.basic_salary = new_salary
        db.session.commit()
    return redirect(url_for('payroll'))

if __name__ == '__main__':
    with app.app_context(): db.create_all()
    app.run(debug=True)