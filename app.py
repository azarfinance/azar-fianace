import os
from flask import Flask, render_template, request, redirect, url_for, session, Response
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from io import StringIO
import csv

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY","azar-secret")
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///azar.db'
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True)
    password = db.Column(db.String(50))
    role = db.Column(db.String(20))

class Loan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    phone = db.Column(db.String(20))
    amount = db.Column(db.Float)
    interest = db.Column(db.Float)
    fees = db.Column(db.Float)
    total = db.Column(db.Float)
    status = db.Column(db.String(20))
    assigned_collector = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        db.session.add_all([
            User(username='admin', password='1234', role='admin'),
            User(username='alice', password='alice123', role='collector'),
            User(username='bob', password='bob123', role='collector')
        ])
        db.session.commit()

@app.route('/', methods=['GET','POST'])
def login():
    if request.method=='POST':
        user=User.query.filter_by(username=request.form['username'],password=request.form['password']).first()
        if user:
            session['username']=user.username
            session['role']=user.role
            return redirect(url_for(user.role))
        return "Invalid credentials"
    return render_template('index.html')

@app.route('/apply', methods=['POST'])
def apply():
    name=request.form['name']
    phone=request.form['phone']
    amount=40000
    interest=round(amount*0.028)
    total_repayment=60000
    fees=round(total_repayment - amount - interest)
    total=amount+interest+fees
    loan=Loan(name=name,phone=phone,amount=amount,interest=interest,fees=fees,total=total,status='pending')
    db.session.add(loan)
    db.session.commit()
    due_date=loan.created_at+timedelta(days=7)
    disburse_ussd=f"*165*1*{amount}#"
    repay_ussd=f"*165*3*1*{phone}*{total}#"
    return render_template('loan_success.html',loan=loan,due_date=due_date,disburse_ussd=disburse_ussd,repay_ussd=repay_ussd)

@app.route('/admin')
def admin():
    loans=Loan.query.all()
    profit=sum(l.interest+l.fees for l in loans)
    return render_template('admin.html',loans=loans,profit=profit)

@app.route('/collector')
def collector():
    loans=Loan.query.filter_by(assigned_collector=session.get('username')).all()
    return render_template('collector.html',loans=loans)

@app.route('/paid/<int:loan_id>')
def mark_paid(loan_id):
    loan=Loan.query.get(loan_id)
    due_date=loan.created_at+timedelta(days=7)
    late_fee=0
    if datetime.utcnow()>due_date:
        late_fee=(datetime.utcnow()-due_date).days*2500
        loan.total+=late_fee
    loan.status='paid'
    db.session.commit()
    return redirect(request.referrer)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__=="__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)))
