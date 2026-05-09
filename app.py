from flask import Flask, render_template, request, redirect, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
import smtplib
from email.mime.text import MIMEText

def ai_reply(message):
    try:
        api_key = os.getenv("OPENAI_API_KEY")

        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": "gpt-3.5-turbo",
                "messages": [
                    {"role": "system", "content": "You are an LMS assistant."},
                    {"role": "user", "content": message}
                ]
            }
        )

        result = response.json()
        print(result)

        if 'choices' in result:
            return result['choices'][0]['message']['content']
        else:
            return "⚠️ AI service error. Check API key or quota."

    except Exception as e:
        return f"Error: {str(e)}"
app = Flask(__name__)
app.secret_key 

app.secret_key = os.urandom(24)

UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

LECTURE_FOLDER = 'static/lectures'
app.config['LECTURE_FOLDER'] = LECTURE_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

if not os.path.exists(LECTURE_FOLDER):
    os.makedirs(LECTURE_FOLDER)
    
# -------------------------
# Database initialization
# -------------------------
def init_db():
    conn = sqlite3.connect('database.db')
    conn.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        email TEXT UNIQUE,
        password TEXT,
        role TEXT DEFAULT 'student'
    )
    ''')
    conn.execute('''
    CREATE TABLE IF NOT EXISTS courses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        description TEXT
    )
    ''')
    conn.execute('''
    CREATE TABLE IF NOT EXISTS enrollments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        course_id INTEGER
    )
    ''')
    
    
    conn.execute('''
CREATE TABLE IF NOT EXISTS lectures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER,
    title TEXT,
    file TEXT,
    video_link TEXT
)
''')
    
    
    conn.execute('''
CREATE TABLE IF NOT EXISTS assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER,
    username TEXT,
    file TEXT
)
''')
    
    conn.execute('''
CREATE TABLE IF NOT EXISTS marks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    course_id INTEGER,
    marks INTEGER
)
''')
    
    conn.execute('''
CREATE TABLE IF NOT EXISTS course_assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER,
    title TEXT,
    file TEXT
)
''')
    conn.execute('''
CREATE TABLE IF NOT EXISTS quizzes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER,
    title TEXT
)
''')

    conn.execute('''
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER,
    question TEXT,
    option1 TEXT,
    option2 TEXT,
    option3 TEXT,
    option4 TEXT,
    correct_option INTEGER
)
''')

    conn.execute('''
CREATE TABLE IF NOT EXISTS results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    quiz_id INTEGER,
    score INTEGER
)
''')

    conn.close()

init_db()

# -------------------------
# Email function
# -------------------------
def send_email(to_email, subject, message):
    sender = os.getenv("EMAIL")
    password = os.getenv("EMAIL_PASS")

    if not sender or not password:
        print("Email credentials missing")
        return

    msg = MIMEText(message)
    msg['Subject'] = subject
    msg['From'] = sender
    msg['To'] = to_email

    try:
        server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
        server.login(sender, password)
        server.send_message(msg)
        server.quit()
    except Exception as e:
        print("Email failed:", e)

# -------------------------
# Routes
# -------------------------

@app.route('/')
def index():
    if 'user' in session:
        return redirect('/home')
    return render_template('welcome.html')

@app.route('/home')
def home():
    if 'user' in session:
        return render_template('home.html', user=session['user'])
    flash("Please login first ❌")
    return redirect('/')

# -------------------------
# Register
# -------------------------
@app.route('/register', methods=['POST'])
def register():
    username = request.form['username']
    email = request.form['email']
    password = request.form['password']

    pwd_hash = generate_password_hash(password)

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM users WHERE email=?", (email,))
    if cursor.fetchone():
        flash("Email already exists ❌")
        return redirect('/')

    cursor.execute(
        "INSERT INTO users (username, email, password, role) VALUES (?, ?, ?, ?)",
        (username, email, pwd_hash, "student")
    )

    conn.commit()
    conn.close()

    flash("Registered Successfully ✅")
    return redirect('/')

# -------------------------
# Login
# -------------------------
@app.route('/login', methods=['POST'])
def login():
    email = request.form['email']
    password = request.form['password']

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM users WHERE email=?", (email,))
    user = cursor.fetchone()
    conn.close()

    if user and check_password_hash(user[3], password):

        # ✅ direct login (NO OTP)
        session['user'] = user[1]
        session['role'] = user[4]
        print("ROLE:", session['role'])
        flash("Login successful ✅")
        return redirect('/home')

    flash("Invalid Email or Password ❌")
    return redirect('/')
# -------------------------
# Logout
# -------------------------
@app.route('/logout')
def logout():
    session.pop('user', None)
    session.pop('role', None)
    flash("Logged out successfully ✅" , "login")
    return redirect('/')

# -------------------------
# Dashboard
# -------------------------
@app.route('/dashboard')
def dashboard():
    if 'user' in session:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()

        # 👇 ye line already thi
        cursor.execute("SELECT COUNT(*) FROM users")
        total_users = cursor.fetchone()[0]

        # 👇 NEW ADD karo
        cursor.execute("SELECT COUNT(*) FROM courses")
        total_courses = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM enrollments")
        total_enrollments = cursor.fetchone()[0]

        conn.close()

        return render_template(
            'dashboard.html',
            user=session['user'],
            total=total_users,
            courses=total_courses,          # 👈 NEW
            enrollments=total_enrollments  # 👈 NEW
        )

    flash("Login first ❌")
    return redirect('/')
# -------------------------
# Profile
# -------------------------
@app.route('/profile')
def profile():
    if 'user' in session:
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], session['user'] + '.jpg')
        image_exists = os.path.exists(image_path)
        return render_template(
            'profile.html',
            user=session['user'],
            image_exists=image_exists
        )

    flash("Login first ❌")
    return redirect('/')

# -------------------------
# Update username
# -------------------------
@app.route('/update', methods=['POST'])
def update():
    if 'user' in session:
        new_username = request.form['username']

        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET username=? WHERE username=?",
            (new_username, session['user'])
        )
        conn.commit()
        conn.close()

        session['user'] = new_username
        flash("Username updated ✅")
        return redirect('/profile')

    return redirect('/')

# -------------------------
# Delete own account
# -------------------------
@app.route('/delete')
def delete():
    if 'user' in session:
        conn = sqlite3.connect('database.db')
        conn.execute("DELETE FROM users WHERE username=?", (session['user'],))
        conn.commit()
        conn.close()

        session.pop('user', None)
        session.pop('role', None)

        flash("Account deleted ❌")
        return redirect('/')

    return redirect('/')

# -------------------------
# Upload image
# -------------------------
from werkzeug.utils import secure_filename

@app.route('/upload', methods=['POST'])
def upload():
    if 'user' in session:
        file = request.files['file']

        if file and file.filename.endswith('.jpg'):
            filename = secure_filename(session['user'] + ".jpg")
            path = os.path.join(app.config['UPLOAD_FOLDER'], filename)

            if os.path.exists(path):
                os.remove(path)

            file.save(path)
            flash("Image uploaded ✅", "profile")

        else:
            flash("Only .jpg allowed ❌", "profile")

        return redirect('/profile')

    return redirect('/')
# -------------------------
# Change password
# -------------------------
@app.route('/change_password', methods=['POST'])
def change_password():
    if 'user' in session:
        old_pwd = request.form['old_password']
        new_pwd = request.form['new_password']

        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username=?", (session['user'],))
        user = cursor.fetchone()

        if user and check_password_hash(user[3], old_pwd):  # FIXED
            new_hash = generate_password_hash(new_pwd)
            cursor.execute(
                "UPDATE users SET password=? WHERE username=?",
                (new_hash, session['user'])
            )
            conn.commit()
            flash("Password changed successfully ✅", "profile")
        else:
            flash("Old password incorrect ❌", "profile")

        conn.close()
        return redirect('/profile')

    return redirect('/')

# -------------------------
# Users list
# -------------------------
@app.route('/users', methods=['GET', 'POST'])
def users():
    if 'user' in session:

        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()

        if request.method == 'POST':
            search = request.form['search']
            cursor.execute(
                "SELECT username, role FROM users WHERE username LIKE ?",
                ('%' + search + '%',)
            )
        else:
            cursor.execute("SELECT username, role FROM users")

        all_users = cursor.fetchall()
        conn.close()

        return render_template('users.html', users=all_users, role=session.get('role'))

    return redirect('/')

# -------------------------
# Delete user (ADMIN ONLY)
# -------------------------


def create_owner():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM users WHERE role='owner'")
    if not cursor.fetchone():
        password = generate_password_hash("admin123")

        cursor.execute(
            "INSERT INTO users (username, email, password, role) VALUES (?, ?, ?, ?)",
            ("owner", "owner@gmail.com", password, "owner")
        )
        conn.commit()

    conn.close()

create_owner()

@app.route('/change_role/<username>/<new_role>')
def change_role(username, new_role):

    if session.get('role') != 'owner':
        flash("Only owner can change roles ❌", "login")
        return redirect('/home')

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # 🚨 BLOCK OWNER ROLE CHANGE
    cursor.execute("SELECT role FROM users WHERE username=?", (username,))
    user = cursor.fetchone()

    if user and user[0] == 'owner':
        flash("Owner role cannot be changed ❌", "login")
        return redirect('/users')

    if new_role not in ['admin', 'student']:
        flash("Invalid role ❌", "login")
        return redirect('/users')

    cursor.execute(
        "UPDATE users SET role=? WHERE username=?",
        (new_role, username)
    )

    conn.commit()
    conn.close()

    flash("Role updated ✅", "login")
    return redirect('/users')



@app.route('/delete_user/<username>')
def delete_user(username):

    if session.get('role') != 'owner':
        flash("Access denied ❌", "login")
        return redirect('/home')

    # 🚨 BLOCK OWNER DELETE
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("SELECT role FROM users WHERE username=?", (username,))
    user = cursor.fetchone()

    if user and user[0] == 'owner':
        flash("Owner cannot be deleted ❌", "login")
        return redirect('/users')

    cursor.execute("DELETE FROM users WHERE username=?", (username,))
    conn.commit()
    conn.close()

    flash("User deleted ✅", "login")
    return redirect('/users')



@app.route('/add_course', methods=['POST'])
def add_course():
    if session.get('role') != 'admin':
        flash("Only admin can add courses ❌", "login")
        return redirect('/home')

    title = request.form['title']
    desc = request.form['description']

    conn = sqlite3.connect('database.db')
    conn.execute(
        "INSERT INTO courses (title, description) VALUES (?, ?)",
        (title, desc)
    )
    conn.commit()
    conn.close()

    return redirect('/courses')



@app.route('/courses')
def courses():
    if 'user' not in session:
        return redirect('/')

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM courses")
    courses = cursor.fetchall()

    conn.close()

    return render_template('courses.html', courses=courses, role=session.get('role'))


@app.route('/enroll/<int:course_id>')
def enroll(course_id):

    if session.get('role') != 'student':
        flash("Only students can enroll ❌", "login")
        return redirect('/courses')

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM enrollments 
        WHERE username=? AND course_id=?
    """, (session['user'], course_id))

    if cursor.fetchone():
        flash("Already enrolled ⚠️", "profile")
    else:
        cursor.execute("""
            INSERT INTO enrollments (username, course_id)
            VALUES (?, ?)
        """, (session['user'], course_id))

        conn.commit()
        flash("Enrolled successfully ✅", "profile")

    conn.close()
    return redirect('/courses')



@app.route('/my_courses')
def my_courses():

    if 'user' not in session:
        return redirect('/')

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("""
SELECT 
    courses.id,
    courses.title, 
    marks.marks,

    CASE 
        WHEN assignments.id IS NOT NULL THEN 1
        ELSE 0
    END as assignment_done,

    IFNULL(SUM(results.score), 0) as quiz_score

FROM enrollments

JOIN courses 
ON enrollments.course_id = courses.id

LEFT JOIN marks 
ON marks.course_id = courses.id 
AND marks.username = enrollments.username

LEFT JOIN assignments
ON assignments.course_id = courses.id
AND assignments.username = enrollments.username

LEFT JOIN quizzes
ON quizzes.course_id = courses.id

LEFT JOIN results  
ON results.quiz_id = quizzes.id 
AND results.username = enrollments.username

WHERE enrollments.username=?

GROUP BY courses.id
""", (session['user'],))

    data = cursor.fetchall()
    conn.close()

    return render_template('my_courses.html', courses=data)



from werkzeug.utils import secure_filename

@app.route('/add_lecture/<int:course_id>', methods=['POST'])
def add_lecture(course_id):

    if session.get('role') != 'admin':
        flash("Only admin can add lectures ❌", "login")
        return redirect('/courses')

    title = request.form['title']
    file = request.files.get('file')
    video = request.form.get('video')
    # YouTube link fix
    if video and "watch?v=" in video:
        video = video.replace("watch?v=", "embed/")

    filename = ""

    if file and file.filename != "":
        filename = secure_filename(file.filename)
        file.save(os.path.join(app.config['LECTURE_FOLDER'], filename))

    conn = sqlite3.connect('database.db')
    conn.execute(
        "INSERT INTO lectures (course_id, title, file, video_link) VALUES (?, ?, ?, ?)",
        (course_id, title, filename, video)
    )
    conn.commit()
    conn.close()

    flash("Lecture added ✅", "login")
    return redirect(f'/course/{course_id}')


@app.route('/course/<int:course_id>')
def course_detail(course_id):

    if 'user' not in session:
        return redirect('/')

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM courses WHERE id=?", (course_id,))
    course = cursor.fetchone()

    cursor.execute("SELECT * FROM lectures WHERE course_id=?", (course_id,))
    lectures = cursor.fetchall()
    
    cursor.execute("""
    SELECT * FROM course_assignments WHERE course_id=?
""", (course_id,))
    assignments = cursor.fetchall()
    
    cursor.execute("SELECT * FROM quizzes WHERE course_id=?", (course_id,))
    quizzes = cursor.fetchall()
    
    # check assignment submitted
    cursor.execute("""
        SELECT * FROM assignments
        WHERE username=? AND course_id=?
    """, (session['user'], course_id))

    assignment = cursor.fetchone()
    assignment_submitted = assignment is not None
    
    assignment_exists = len(assignments) > 0
    # 📊 get marks
    cursor.execute("""
    SELECT marks FROM marks 
    WHERE username=? AND course_id=?
""", (session['user'], course_id))
    
    

    marks = cursor.fetchone()
    conn.close()

    return render_template(
        'course_detail.html',
        course=course,
        lectures=lectures,
        marks=marks,
        role=session.get('role'),
        assignments=assignments,
        assignment_exists=assignment_exists,
        assignment_submitted=assignment_submitted,
        quizzes=quizzes
    )


ASSIGN_FOLDER = 'static/assignments'
app.config['ASSIGN_FOLDER'] = ASSIGN_FOLDER

if not os.path.exists(ASSIGN_FOLDER):
    os.makedirs(ASSIGN_FOLDER)




from werkzeug.utils import secure_filename

@app.route('/submit_assignment/<int:course_id>', methods=['POST'])
def submit_assignment(course_id):

    if session.get('role') != 'student':
        return redirect('/courses')

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # 🚨 CHECK duplicate
    cursor.execute("""
        SELECT * FROM assignments 
        WHERE username=? AND course_id=?
    """, (session['user'], course_id))

    if cursor.fetchone():
        flash("Already submitted ❌")
        conn.close()
        return redirect(f'/course/{course_id}')

    file = request.files.get('file')

    if not file or file.filename == "":
        flash("No file ❌")
        conn.close()
        return redirect(f'/course/{course_id}')

    filename = secure_filename(session['user'] + "_" + file.filename)
    file.save(os.path.join(app.config['ASSIGN_FOLDER'], filename))

    cursor.execute("""
        INSERT INTO assignments (course_id, username, file)
        VALUES (?, ?, ?)
    """, (course_id, session['user'], filename))

    conn.commit()
    conn.close()

    flash("Submitted ✅")
    return redirect(f'/course/{course_id}')



@app.route('/add_marks/<username>/<int:course_id>', methods=['POST'])
def add_marks(username, course_id):

    if session.get('role') != 'admin':
        return redirect('/home')

    marks = request.form['marks']

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # check if already exists
    cursor.execute("""
        SELECT * FROM marks WHERE username=? AND course_id=?
    """, (username, course_id))

    existing = cursor.fetchone()

    if existing:
        cursor.execute("""
            UPDATE marks SET marks=? 
            WHERE username=? AND course_id=?
        """, (marks, username, course_id))
    else:
        cursor.execute("""
            INSERT INTO marks (username, course_id, marks)
            VALUES (?, ?, ?)
        """, (username, course_id, marks))

    conn.commit()
    conn.close()

    flash("Marks saved ✅")
    return redirect('/courses')



@app.route('/check_assignments/<int:course_id>')
def check_assignments(course_id):

    if session.get('role') != 'admin':
        return redirect('/courses')

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute(
        "SELECT username, file FROM assignments WHERE course_id=?",
        (course_id,)
    )

    data = cursor.fetchall()
    conn.close()

    return render_template('check_assignments.html', data=data, course_id=course_id)




@app.route('/teacher_dashboard')
def teacher_dashboard():

    if session.get('role') != 'admin':
        flash("Access denied ❌", "login")
        return redirect('/home')

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM courses")
    courses = cursor.fetchall()

    conn.close()

    return render_template('teacher_dashboard.html', courses=courses)

@app.route('/analytics')
def analytics():

    if session.get('role') != 'admin':
        return redirect('/home')

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # total users
    cursor.execute("SELECT COUNT(*) FROM users")
    users = cursor.fetchone()[0]

    # total courses
    cursor.execute("SELECT COUNT(*) FROM courses")
    courses = cursor.fetchone()[0]

    # total enrollments
    cursor.execute("SELECT COUNT(*) FROM enrollments")
    enrollments = cursor.fetchone()[0]

    conn.close()

    return render_template(
        'analytics.html',
        users=users,
        courses=courses,
        enrollments=enrollments
    )



@app.route('/login_page')
def login_page():
    return render_template('login_page.html')

@app.route('/register_page')
def register_page():
    return render_template('register_page.html')




@app.route('/chat', methods=['GET', 'POST'])
def chat():

    response = ""

    # 👤 optional: user name (if logged in)
    user = session.get('user', 'Student')

    if request.method == 'POST':
        msg = request.form['msg'].lower().strip()

        # ---------------- GREETING ----------------
        if any(word in msg for word in ["hi", "hello", "hey"]):
            response = f"👋 Hello {user}! I am your LMS Assistant. Ask me anything."

        # ---------------- COURSES ----------------
        elif "course" in msg:
            if "enroll" in msg:
                response = "📌 Go to Courses page and click 'Enroll' button."
            elif "add" in msg:
                response = "👨‍🏫 Admin can add courses from Teacher Dashboard."
            else:
                response = "📚 You can explore all courses in the Courses page."

        # ---------------- LOGIN / REGISTER ----------------
        elif "login" in msg:
            response = "🔐 Use your email & password to login."

        elif "register" in msg or "signup" in msg:
            response = "📝 Create account from Register page."

        # ---------------- ASSIGNMENT ----------------
        elif "assignment" in msg or "homework" in msg:
            if "submit" in msg:
                response = "📤 Upload your assignment inside course detail page."
            else:
                response = "📄 Assignments are inside each course."

        # ---------------- MARKS ----------------
        elif "marks" in msg or "result" in msg or "grade" in msg:
            response = "📊 Check your marks in 'My Courses' section."

        # ---------------- PROFILE ----------------
        elif "profile" in msg:
            response = "👤 Go to Profile page to update your info and image."

        # ---------------- ADMIN ----------------
        elif "admin" in msg or "teacher" in msg:
            response = "👨‍🏫 Admin manages courses, users, lectures and marks."

        # ---------------- ENROLL ----------------
        elif "enroll" in msg:
            response = "📌 Open Courses page and click Enroll."

        # ---------------- HELP (SMART) ----------------
        elif "help" in msg:
            response = "🤖 Try: courses, login, assignment, marks, profile, enroll"

        # ---------------- THANKS ----------------
        elif any(word in msg for word in ["thanks", "thank you"]):
            response = f"😊 You're welcome {user}! Happy learning."

        # ---------------- DEFAULT SMART FALLBACK ----------------
        else:
         response = ai_reply(msg)
    return render_template('chat.html', response=response)


from flask import send_from_directory

@app.route('/preview/<filename>')
def preview_file(filename):
    return send_from_directory(
        app.config['LECTURE_FOLDER'],
        filename,
        as_attachment=False  # 🔥 force open
    )


@app.route('/add_assignment/<int:course_id>', methods=['POST'])
def add_assignment(course_id):

    if session.get('role') != 'admin':
        return redirect('/home')

    title = request.form['title']
    file = request.files.get('file')

    filename = ""

    if file and file.filename != "":
        filename = secure_filename(file.filename)
        file.save(os.path.join(app.config['ASSIGN_FOLDER'], filename))

    conn = sqlite3.connect('database.db')
    conn.execute(
        "INSERT INTO course_assignments (course_id, title, file) VALUES (?, ?, ?)",
        (course_id, title, filename)
    )
    conn.commit()
    conn.close()

    return redirect(f'/course/{course_id}')



@app.route('/add_quiz/<int:course_id>', methods=['POST'])
def add_quiz(course_id):

    if session.get('role') != 'admin':
        return redirect('/home')

    title = request.form['title']

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO quizzes (course_id, title) VALUES (?, ?)",
        (course_id, title)
    )

    quiz_id = cursor.lastrowid   # 🔥 IMPORTANT

    conn.commit()
    conn.close()

    return redirect(f'/add_questions/{quiz_id}')

@app.route('/add_question/<int:quiz_id>', methods=['POST'])
def add_question(quiz_id):

    if session.get('role') != 'admin':
        return redirect('/home')

    q = request.form['question']
    o1 = request.form['o1']
    o2 = request.form['o2']
    o3 = request.form['o3']
    o4 = request.form['o4']
    correct = request.form['correct']

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # 🔥 get course_id from quiz
    cursor.execute("SELECT course_id FROM quizzes WHERE id=?", (quiz_id,))
    course = cursor.fetchone()
    course_id = course[0]

    cursor.execute("""
        INSERT INTO questions 
        (quiz_id, question, option1, option2, option3, option4, correct_option)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (quiz_id, q, o1, o2, o3, o4, correct))

    conn.commit()
    conn.close()
    flash("Question added ✅")
    return redirect(f'/add_questions/{quiz_id}')

@app.route('/quiz/<int:quiz_id>', methods=['GET', 'POST'])
def quiz(quiz_id):

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # questions
    cursor.execute("SELECT * FROM questions WHERE quiz_id=?", (quiz_id,))
    questions = cursor.fetchall()

    # quiz info
    cursor.execute("SELECT course_id FROM quizzes WHERE id=?", (quiz_id,))
    course_id = cursor.fetchone()[0]

    # SUBMIT (students only)
    if request.method == 'POST':

        if session.get('role') == 'admin':
            return render_template("not_allowed.html")

        score = 0

        for q in questions:
            selected = request.form.get(str(q[0]))
            if selected and int(selected) == q[7]:
                score += 1

        cursor.execute("""
            INSERT INTO results (username, quiz_id, score)
            VALUES (?, ?, ?)
        """, (session['user'], quiz_id, score))

        conn.commit()
        conn.close()

        percentage = int((score / len(questions)) * 100)

        return render_template("result.html",
                               score=score,
                               total=len(questions),
                               percentage=percentage)

    conn.close()

    return render_template(
        "quiz.html",
        questions=questions,
        quiz_id=quiz_id,
        role=session.get('role')
    )


@app.route('/add_questions/<int:quiz_id>')
def add_questions_page(quiz_id):

    if session.get('role') != 'admin':
        return redirect('/home')

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM quizzes WHERE id=?", (quiz_id,))
    quiz = cursor.fetchone()

    conn.close()

    return render_template('add_questions.html', quiz=quiz)


@app.route('/finish_quiz/<int:quiz_id>')
def finish_quiz(quiz_id):

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("SELECT course_id FROM quizzes WHERE id=?", (quiz_id,))
    course_id = cursor.fetchone()[0]

    conn.close()

    flash("Quiz Created Successfully ✅")
    return redirect(f'/course/{course_id}')


# -------------------------
# Run
# -------------------------
if __name__ == '__main__':
    app.run(debug=True)