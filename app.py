from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import secrets
import random
import qrcode
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'replace_this_with_strong_secret'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///attendance.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class Guest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    pin = db.Column(db.String(10), nullable=False)
    token = db.Column(db.String(255), unique=True, index=True)
    attendances = db.relationship('Attendance', backref='guest', lazy=True)

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    guest_id = db.Column(db.Integer, db.ForeignKey('guest.id'), nullable=False)
    attended_at = db.Column(db.DateTime, default=datetime.utcnow)

with app.app_context():
    db.create_all()

@app.route('/register/<token>', methods=['GET', 'POST'])
def register(token):
    guest = Guest.query.filter_by(token=token).first()
    if not guest:
        return "Invalid link", 404

    if request.method == 'POST':
        entered_pin = request.form.get('pin')
        if entered_pin == guest.pin:
            # سجل حضور جديد
            attendance = Attendance(guest_id=guest.id)
            db.session.add(attendance)
            db.session.commit()
            return f"✅ Attendance recorded! تاريخ ووقت: {attendance.attended_at.strftime('%Y-%m-%d %H:%M:%S')}"
        else:
            flash("Wrong PIN!", "error")

    return render_template('register.html', guest=guest)

@app.route('/admin')
def admin():
    name_filter = request.args.get('name', '').strip()
    date_filter = request.args.get('date', '').strip()

    query = Guest.query

    if name_filter:
        query = query.filter(Guest.name.contains(name_filter))

    guests = query.all()

    data = []
    for guest in guests:
        if date_filter:
            attendances = [a for a in guest.attendances if a.attended_at.strftime('%Y-%m-%d') == date_filter]
        else:
            attendances = guest.attendances

        if attendances:
            data.append({
                'guest': guest,
                'attendances': attendances
            })

    return render_template('admin.html', data=data, name_filter=name_filter, date_filter=date_filter)

@app.route('/generate/<name>')
def generate_invite(name):
    pin = str(random.randint(1000, 9999))
    token = secrets.token_urlsafe(8)
    guest = Guest(name=name, pin=pin, token=token)
    db.session.add(guest)
    db.session.commit()

    link = url_for('register', token=token, _external=True)
    img = qrcode.make(link)
    qr_path = f'static/{guest.id}_qr.png'
    img.save(qr_path)

    return f"""
    Guest: {name}<br>PIN: {pin}<br>
    Link: <a href="{link}">{link}</a><br>
    <img src="/{qr_path}">
    """

if __name__ == '__main__':
    app.run(debug=True)
