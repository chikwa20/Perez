from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "save_a_paw_secret"

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///saveapaw.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    address = db.Column(db.String(256), nullable=False)#here
    password_hash = db.Column(db.String(256), nullable=False)


    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Dog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    breed = db.Column(db.String(150))
    gender = db.Column(db.String(150))
    age = db.Column(db.Integer)
    description = db.Column(db.Text)
    added_by = db.Column(db.String(150))  # Username of who added


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/contact')
def contact():
    return render_template('contact.html')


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

        new_user = User(username=username, email=email, address=address)
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()

        session['username'] = username
        return redirect(url_for('choose'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session['username'] = username
            return redirect(url_for('choose'))
        else:
            return render_template('login.html', error="Invalid username or password.")

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('username', None)
    session.pop('is_staff', None)
    return redirect(url_for('home'))


@app.route('/dashboard')
def dashboard():
    if 'username' not in session or not session.get('is_staff', False):
        return redirect(url_for('login'))

    dogs = Dog.query.all()
    return render_template('dashboard.html', username=session['username'], dogs=dogs)


@app.route('/add_dog', methods=['POST'])
def add_dog():
    if 'username' not in session:
        return redirect(url_for('must_login'))

    name = request.form.get('name')
    breed = request.form.get('breed')
    gender = request.form.get('gender')
    age = request.form.get('age') or None
    description = request.form.get('description')

    new_dog = Dog(name=name, breed=breed, gender=gender, age=age, description=description, added_by=session['username'])
    db.session.add(new_dog)
    db.session.commit()

    return redirect(url_for('dashboard'))


@app.route('/update_dog/<int:dog_id>', methods=['POST'])
def update_dog(dog_id):
    if 'username' not in session or not session.get('is_staff', False):
        return redirect(url_for('login'))

    dog = Dog.query.get_or_404(dog_id)
    dog.name = request.form.get('name')
    dog.breed = request.form.get('breed')
    dog.gender = request.form.get('gender')
    dog.age = request.form.get('age') or None
    dog.description = request.form.get('description')
    db.session.commit()

    return redirect(url_for('dashboard'))


@app.route('/delete_dog/<int:dog_id>')
def delete_dog(dog_id):
    if 'username' not in session or not session.get('is_staff', False):
        return redirect(url_for('login'))

    dog = Dog.query.get_or_404(dog_id)
    db.session.delete(dog)
    db.session.commit()
    return redirect(url_for('dashboard'))


@app.route('/must_login')
def must_login():
    return render_template('must_login.html')


@app.route('/choose')
def choose():
    if 'username' not in session:
        return redirect(url_for('login'))
    return render_template('choose.html')



@app.route('/staff_login', methods=['GET', 'POST'])
def staff_login():
    if request.method == 'POST':
        pw = request.form.get('password')
        if pw == 'staff123':
            session['is_staff'] = True
            return redirect(url_for('dashboard'))
        else:
            return render_template('staff_login.html', error="Incorrect staff password.")

    return render_template('staff_login.html')

@app.route('/customer')
def customer():
    dogs = Dog.query.all()
    return render_template('customer.html', dogs=dogs)

@app.route('/transaction')
def transaction():
    dogs = Dog.query.all()
    return render_template('transaction.html', )


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    #app.run(debug=True)
    app.run(host='0.0.0.0', port=5000, debug=True)