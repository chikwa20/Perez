from flask import Flask, render_template, request, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = "save_a_paw_secret"

# ------------------ DATABASE ------------------
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///saveapaw.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

# ------------------ UPLOAD CONFIG ------------------
UPLOAD_FOLDER = os.path.join('static', 'uploads')
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER


# ------------------ USER MODEL ------------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    address = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(50), nullable=False, default='customer')
    is_approved = db.Column(db.Boolean, default=False)
    password_hash = db.Column(db.String(256), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


# ------------------ DOG MODEL ------------------
class Dog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    breed = db.Column(db.String(150))
    gender = db.Column(db.String(150))
    age = db.Column(db.Integer)
    description = db.Column(db.Text)
    photo = db.Column(db.String(256))
    added_by = db.Column(db.String(150))
    adopted = db.Column(db.Boolean, default=False)


# ------------------ TRANSACTION MODEL ------------------
class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    dog_id = db.Column(db.Integer, db.ForeignKey('dog.id'))
    date = db.Column(db.DateTime, default=datetime.utcnow)
    description = db.Column(db.Text)

    user = db.relationship('User')
    dog = db.relationship('Dog')


# ------------------ UPDATE DOG ------------------
@app.route('/update_dog/<int:dog_id>', methods=['POST'])
def update_dog(dog_id):
    # Allow both staff and admin to update dogs
    if 'username' not in session or session.get('role') not in ['staff', 'admin']:
        return redirect(url_for('login'))

    dog = Dog.query.get_or_404(dog_id)

    dog.name = request.form.get('name')
    dog.breed = request.form.get('breed')
    dog.gender = request.form.get('gender')
    dog.age = request.form.get('age')
    dog.description = request.form.get('description')

    photo_file = request.files.get('photo')
    if photo_file and photo_file.filename != '':
        filename = secure_filename(photo_file.filename)
        photo_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        dog.photo = f"uploads/{filename}"

    db.session.commit()

    # Redirect based on role
    if session.get('role') == 'admin':
        return redirect(url_for('admin_panel'))
    else:
        return redirect(url_for('dashboard'))


# ------------------ DELETE DOG ------------------
@app.route('/delete_dog/<int:dog_id>', methods=['GET'])
def delete_dog(dog_id):
    # Allow both staff and admin to delete dogs
    if 'username' not in session or session.get('role') not in ['staff', 'admin']:
        return redirect(url_for('login'))

    dog = Dog.query.get_or_404(dog_id)
    db.session.delete(dog)
    db.session.commit()

    # Redirect based on role
    if session.get('role') == 'admin':
        return redirect(url_for('admin_panel'))
    else:
        return redirect(url_for('dashboard'))


# ------------------ ROUTES ------------------
@app.route('/')
def home():
    return render_template('index.html')


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/contact')
def contact():
    return render_template('contact.html')


# ------------------ REGISTER (CUSTOMER ONLY) ------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        address = request.form['address']
        password = request.form['password']

        existing_user = User.query.filter(
            (User.username == username) | (User.email == email)
        ).first()

        if existing_user:
            return render_template('register.html', error="Username or email already exists.")

        # All registrations become customers by default
        new_user = User(username=username, email=email, address=address, role='customer', is_approved=True)
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()

        session['username'] = username
        session['role'] = 'customer'

        return redirect(url_for('customer'))

    return render_template('register.html')


# ------------------ LOGIN ------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session['username'] = username
            session['role'] = user.role

            if user.role == 'admin':
                return redirect(url_for('admin_panel'))
            elif user.role == 'staff':
                return redirect(url_for('dashboard'))
            else:
                return redirect(url_for('customer'))
        else:
            return render_template('login.html', error="Invalid username or password.")

    return render_template('login.html')


# ------------------ LOGOUT ------------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))


# ------------------ DASHBOARD (STAFF) ------------------
@app.route('/dashboard')
def dashboard():
    if 'username' not in session or session.get('role') != 'staff':
        return redirect(url_for('login'))

    dogs = Dog.query.all()
    return render_template('dashboard.html', username=session['username'], dogs=dogs)


# ------------------ ADD DOG ------------------
@app.route('/add_dog', methods=['POST'])
def add_dog():
    # Allow both staff and admin to add dogs
    if 'username' not in session or session.get('role') not in ['staff', 'admin']:
        return redirect(url_for('login'))

    name = request.form.get('name')
    breed = request.form.get('breed')
    gender = request.form.get('gender')
    age = request.form.get('age') or None
    description = request.form.get('description')

    photo_file = request.files.get('photo')
    photo_filename = None
    if photo_file and photo_file.filename != '':
        filename = secure_filename(photo_file.filename)
        photo_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        photo_filename = f"uploads/{filename}"

    new_dog = Dog(
        name=name,
        breed=breed,
        gender=gender,
        age=age,
        description=description,
        photo=photo_filename,
        added_by=session['username']
    )
    db.session.add(new_dog)
    db.session.commit()

    # Redirect based on role
    if session.get('role') == 'admin':
        return redirect(url_for('admin_panel'))
    else:
        return redirect(url_for('dashboard'))


# ------------------ CUSTOMER ------------------
@app.route('/customer')
def customer():
    if 'username' not in session or session.get('role') != 'customer':
        return redirect(url_for('login'))

    user = User.query.filter_by(username=session['username']).first()
    dogs = Dog.query.all()

    my_transactions = Transaction.query.filter_by(user_id=user.id).order_by(Transaction.date.desc()).all()

    return render_template('customer.html', dogs=dogs, my_transactions=my_transactions)


# ------------------ ADOPT DOG ------------------
@app.route('/adopt/<int:dog_id>', methods=['POST'])
def adopt_dog(dog_id):
    if 'username' not in session or session.get('role') != 'customer':
        return redirect(url_for('login'))

    dog = Dog.query.get_or_404(dog_id)

    if dog.adopted:
        return "<h2>This dog has already been adopted.</h2>"

    dog.adopted = True
    db.session.commit()

    user = User.query.filter_by(username=session['username']).first()
    description = f"{user.username} adopted {dog.name} ({dog.breed})"
    transaction = Transaction(user_id=user.id, dog_id=dog.id, description=description)
    db.session.add(transaction)
    db.session.commit()

    return redirect(url_for('transaction'))


# ------------------ ADMIN PANEL ------------------
@app.route('/admin', methods=['GET', 'POST'])
def admin_panel():
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    if request.method == 'POST':
        staff_id = request.form.get('staff_id')
        action = request.form.get('action')
        staff_user = User.query.get(staff_id)

        if staff_user and staff_user.role == 'staff':
            if action == "approve":
                staff_user.is_approved = True
                db.session.commit()
            elif action == "decline":
                db.session.delete(staff_user)
                db.session.commit()

    total_users = User.query.count()
    total_customers = User.query.filter_by(role='customer').count()
    total_staff = User.query.filter_by(role='staff').count()
    total_dogs = Dog.query.count()
    total_transactions = Transaction.query.count()
    pending_staff = User.query.filter_by(role='staff', is_approved=False).count()

    transactions = Transaction.query.order_by(Transaction.date.desc()).all()
    unapproved_staff = User.query.filter_by(role='staff', is_approved=False).all()
    users = User.query.all()
    dogs = Dog.query.all()

    return render_template('admin.html',
                           username=session['username'],
                           total_users=total_users,
                           total_customers=total_customers,
                           total_staff=total_staff,
                           total_dogs=total_dogs,
                           pending_staff=pending_staff,
                           transactions=transactions,
                           unapproved_staff=unapproved_staff,
                           total_transactions=total_transactions,
                           users=users,
                           dogs=dogs)


# ------------------ TRANSACTIONS ------------------
@app.route('/transactions')
def transaction():
    if 'username' not in session or session.get('role') != 'customer':
        return redirect(url_for('login'))

    user = User.query.filter_by(username=session['username']).first()

    user_transactions = Transaction.query.filter_by(user_id=user.id).order_by(Transaction.date.asc()).all()
    all_transactions = Transaction.query.order_by(Transaction.date.asc()).all()

    transaction_index_map = {tx.id: i + 1 for i, tx in enumerate(all_transactions)}

    return render_template('transaction.html',
                           transactions=user_transactions,
                           transaction_index_map=transaction_index_map)


# ------------------ RUN APP ------------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()

        # Create default admin account
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin', email='admin@saveapaw.com', address='N/A', role='admin', is_approved=True)
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()

        # Create default staff account
        if not User.query.filter_by(username='staff').first():
            staff = User(username='staff', email='staff@saveapaw.com', address='N/A', role='staff', is_approved=True)
            staff.set_password('staff123')
            db.session.add(staff)
            db.session.commit()

    app.run(host='0.0.0.0', port=5000, debug=True)