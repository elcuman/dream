from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import psycopg2
from psycopg2.extras import RealDictCursor
import os

app = Flask(__name__)
app.secret_key = 'gizli_anahtar'

def get_db_connection():
    conn = psycopg2.connect(
        host=os.environ.get('DB_HOST'),
        database=os.environ.get('DB_NAME'),
        user=os.environ.get('DB_USER'),
        password=os.environ.get('DB_PASSWORD'),
        cursor_factory=RealDictCursor
    )
    return conn

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            username TEXT UNIQUE,
            password TEXT,
            is_admin INTEGER DEFAULT 0
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS talep (
            id SERIAL PRIMARY KEY,
            username TEXT,
            talep_metni TEXT,
            telefon TEXT,
            tarih TEXT,
            talep_tipi TEXT CHECK(talep_tipi IN ('alım', 'satım'))
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS talep_mesaj (
            id SERIAL PRIMARY KEY,
            talep_id INTEGER REFERENCES talep(id) ON DELETE CASCADE,
            gonderen TEXT,
            mesaj TEXT,
            tarih TEXT
        )
    ''')

    admin_password = generate_password_hash("admin123")
    try:
        c.execute("INSERT INTO users (username, password, is_admin) VALUES (%s, %s, 1)", ("admin", admin_password))
    except:
        pass

    conn.commit()
    conn.close()

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])
        conn = get_db_connection()
        c = conn.cursor()
        try:
            c.execute('INSERT INTO users (username, password, is_admin) VALUES (%s, %s, 0)', (username, password))
            conn.commit()
        except:
            return "Kullanıcı adı zaten mevcut."
        conn.close()
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        c = conn.cursor()
        c.execute('SELECT * FROM users WHERE username = %s', (username,))
        user = c.fetchone()
        conn.close()
        if user and check_password_hash(user['password'], password):
            session['username'] = username
            session['is_admin'] = user['is_admin']
            return redirect(url_for('admin_home' if user['is_admin'] else 'user_home'))
        else:
            return "Geçersiz kullanıcı adı veya şifre."
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/user_home')
def user_home():
    if 'username' not in session or session.get('is_admin'):
        return redirect(url_for('login'))
    return render_template('user_home.html', username=session['username'])

@app.route('/admin_home')
def admin_home():
    if 'username' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM talep WHERE talep_tipi = 'alım' ORDER BY tarih DESC")
    alim_talepler = c.fetchall()
    c.execute("SELECT * FROM talep WHERE talep_tipi = 'satım' ORDER BY tarih DESC")
    satim_talepler = c.fetchall()
    conn.close()
    return render_template('admin_home.html', alim_talepler=alim_talepler, satim_talepler=satim_talepler)

@app.route('/tum_talepler')
def tum_talepler():
    if 'username' not in session or session.get('is_admin'):
        return redirect(url_for('login'))
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM talep ORDER BY tarih DESC")
    talepler = c.fetchall()
    conn.close()
    return render_template('tum_talepler.html', talepler=talepler)

@app.route('/talep/<int:talep_id>', methods=['GET', 'POST'])
def talep_detay(talep_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM talep WHERE id = %s", (talep_id,))
    talep = c.fetchone()
    if not talep:
        conn.close()
        return "Talep bulunamadı.", 404
    if request.method == 'POST':
        mesaj = request.form['mesaj']
        gonderen = session['username']
        tarih = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        c.execute('INSERT INTO talep_mesaj (talep_id, gonderen, mesaj, tarih) VALUES (%s, %s, %s, %s)',
                  (talep_id, gonderen, mesaj, tarih))
        conn.commit()
    c.execute("SELECT * FROM talep_mesaj WHERE talep_id = %s ORDER BY tarih ASC", (talep_id,))
    mesajlar = c.fetchall()
    conn.close()
    return render_template('talep_detay.html', talep=talep, mesajlar=mesajlar)

@app.route('/alim_talep', methods=['GET', 'POST'])
def alim_talep():
    if 'username' not in session or session.get('is_admin'):
        return redirect(url_for('login'))
    if request.method == 'POST':
        metin = request.form['talep_metni']
        telefon = request.form['telefon']
        tarih = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        conn = get_db_connection()
        c = conn.cursor()
        c.execute('INSERT INTO talep (username, talep_metni, telefon, tarih, talep_tipi) VALUES (%s, %s, %s, %s, %s)',
                  (session['username'], metin, telefon, tarih, "alım"))
        conn.commit()
        conn.close()
        return redirect(url_for('user_home'))
    return render_template('alim_talep.html')

@app.route('/satim_talep', methods=['GET', 'POST'])
def satim_talep():
    if 'username' not in session or session.get('is_admin'):
        return redirect(url_for('login'))
    if request.method == 'POST':
        metin = request.form['talep_metni']
        telefon = request.form['telefon']
        tarih = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        conn = get_db_connection()
        c = conn.cursor()
        c.execute('INSERT INTO talep (username, talep_metni, telefon, tarih, talep_tipi) VALUES (%s, %s, %s, %s, %s)',
                  (session['username'], metin, telefon, tarih, "satım"))
        conn.commit()
        conn.close()
        return redirect(url_for('user_home'))
    return render_template('satim_talep.html')

@app.route('/talep_sil/<int:talep_id>', methods=['POST'])
def talep_sil(talep_id):
    if 'username' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('DELETE FROM talep_mesaj WHERE talep_id = %s', (talep_id,))
    c.execute('DELETE FROM talep WHERE id = %s', (talep_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_home'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
