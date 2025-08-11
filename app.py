from flask import Flask, render_template, request, redirect, url_for, session, flash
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
app.config['ADMIN_PASSWORD'] = '1300' 

db = SQLAlchemy(app)

#  data class = row of data 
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



@app.route('/')
def index():
    return render_template('index.html')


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
            return render_template(
                'final.html',
                name=guest.name,
                time=attendance.attended_at.strftime('%Y-%m-%d %H:%M:%S')
            )
        else:
            flash("Wrong PIN!", "error")

    return render_template('register.html', guest=guest)


@app.route('/admin')
def admin():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    
    Attendance.query.delete()
    Guest.query.delete()
    db.session.commit()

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

    return render_template(
        'admin.html',
        data=data,
        name_filter=name_filter,
        date_filter=date_filter
    )


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        password = request.form.get('password')
        if password == app.config['ADMIN_PASSWORD']:
            session['admin_logged_in'] = True
            return redirect(url_for('admin'))
        else:
            flash('Incorrect password', 'error')

    return render_template('admin_login.html')


@app.route('/generate/<name>')
def generate_invite(name):
    pin = str(random.randint(1000, 9999))
    token = secrets.token_urlsafe(8)
    
    guest = Guest(name=name, pin=pin, token=token)
    db.session.add(guest)
    db.session.commit()

    link = url_for('register', token=token, _external=True)

    # Generate QR code and save
    img = qrcode.make(link)
    qr_path = f'static/{guest.id}_qr.png'
    img.save(qr_path)

    return render_template(
        'generated.html',
        name=name,
        pin=pin,
        link=link,
        qr_path=qr_path
    )

    

@app.route('/go-to-generate', methods=['GET'])
def go_to_generate():
    name = request.args.get('name', '').strip()
    if name:
        return redirect(url_for('generate_invite', name=name))
    else:
        flash('Name is required!', 'error')
        return redirect(url_for('index'))
    
    
    
if __name__ == '__main__':
    app.run(debug=True)
