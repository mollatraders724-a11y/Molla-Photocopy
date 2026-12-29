import os, io, sqlite3, secrets
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory, abort, make_response
from werkzeug.utils import secure_filename
import qrcode

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
SHOP = 'মোল্লা ট্রেডার্স এন্ড ফটোকপি সেন্টার'
DATA_DIR = Path(os.environ.get('DATA_DIR', '/tmp/molla-smart-data'))
UPLOAD_DIR = DATA_DIR / 'uploads'
DB_PATH = DATA_DIR / 'molla.sqlite3'
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_MB = int(os.environ.get('MAX_UPLOAD_MB', '50'))
app.config['MAX_CONTENT_LENGTH'] = MAX_MB * 1024 * 1024
ADMIN_USER = os.environ.get('ADMIN_USER', 'admin')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'ChangeMe-2468!')
UPLOAD_CODE = os.environ.get('UPLOAD_CODE', 'molla-upload')
ALLOWED = {'.pdf','.png','.jpg','.jpeg','.webp','.gif','.bmp','.doc','.docx','.xls','.xlsx','.ppt','.pptx','.txt','.csv'}

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute('''CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY AUTOINCREMENT, original_name TEXT NOT NULL, stored_name TEXT NOT NULL, customer_name TEXT, size INTEGER NOT NULL, created_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'নতুন')''')
init_db()

def base_url():
    configured = os.environ.get('PUBLIC_BASE_URL', '').strip().rstrip('/')
    if configured: return configured
    return request.url_root.rstrip('/')

def admin_required():
    return session.get('admin') is True

@app.after_request
def no_cache(resp):
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['Referrer-Policy'] = 'same-origin'
    return resp

@app.route('/')
def home():
    return redirect(url_for('dashboard') if admin_required() else url_for('login'))

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        if request.form.get('username','') == ADMIN_USER and secrets.compare_digest(request.form.get('password',''), ADMIN_PASSWORD):
            session.clear(); session['admin'] = True
            return redirect(url_for('dashboard'))
        flash('ইউজারনেম অথবা পাসওয়ার্ড সঠিক নয়।')
    return render_template('login.html', shop=SHOP)

@app.route('/logout', methods=['POST'])
def logout():
    session.clear(); return redirect(url_for('login'))

@app.route('/upload', methods=['GET','POST'])
def upload():
    if request.args.get('code') != UPLOAD_CODE:
        return 'এই আপলোড লিংকটি সঠিক নয়। দোকান থেকে পাওয়া QR কোড স্ক্যান করুন।', 403
    if request.method == 'POST':
        incoming = request.files.getlist('files')
        valid = [f for f in incoming if f and f.filename]
        if not valid:
            flash('অন্তত একটি ফাইল নির্বাচন করুন।')
            return render_template('upload.html', shop=SHOP, max_mb=MAX_MB)
        saved = 0
        for f in valid:
            original = f.filename[:240]
            safe = secure_filename(original)
            ext = Path(safe).suffix.lower()
            if not safe or ext not in ALLOWED: continue
            stored = secrets.token_hex(16) + ext
            path = UPLOAD_DIR / stored
            f.save(path)
            with db() as con:
                con.execute('INSERT INTO files(original_name,stored_name,customer_name,size,created_at,status) VALUES(?,?,?,?,?,?)', (original, stored, request.form.get('customer_name','').strip()[:100], path.stat().st_size, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'নতুন'))
            saved += 1
        flash(f'{saved}টি ফাইল সফলভাবে পাঠানো হয়েছে।' if saved else 'সমর্থিত ফাইল নির্বাচন করুন।')
    return render_template('upload.html', shop=SHOP, max_mb=MAX_MB)

@app.route('/qr.png')
def qr():
    target = base_url() + url_for('upload') + '?' + urlencode({'code': UPLOAD_CODE})
    img = qrcode.make(target)
    buf = io.BytesIO(); img.save(buf, format='PNG'); buf.seek(0)
    return send_from_directory if False else make_response((buf.getvalue(), 200, {'Content-Type':'image/png','Cache-Control':'no-store'}))

@app.route('/dashboard')
def dashboard():
    if not admin_required(): return redirect(url_for('login'))
    with db() as con:
        items = con.execute('SELECT * FROM files ORDER BY id DESC LIMIT 200').fetchall()
        total = con.execute('SELECT COUNT(*) FROM files').fetchone()[0]
        today = datetime.now().strftime('%Y-%m-%d')
        today_count = con.execute('SELECT COUNT(*) FROM files WHERE created_at LIKE ?', (today+'%',)).fetchone()[0]
    upload_url = base_url() + url_for('upload') + '?' + urlencode({'code': UPLOAD_CODE})
    return render_template('dashboard.html', shop=SHOP, items=items, total=total, today_count=today_count, upload_url=upload_url, base=base_url())

@app.route('/file/<int:file_id>/download')
def download(file_id):
    if not admin_required(): abort(403)
    return serve_file(file_id, as_attachment=True)

@app.route('/file/<int:file_id>/view')
def view_file(file_id):
    if not admin_required(): abort(403)
    return serve_file(file_id, as_attachment=False)

def serve_file(file_id, as_attachment):
    with db() as con: item = con.execute('SELECT * FROM files WHERE id=?', (file_id,)).fetchone()
    if not item: abort(404)
    path = UPLOAD_DIR / item['stored_name']
    if not path.is_file(): return 'এই ফাইলটি Free Hosting-এর অস্থায়ী স্টোরেজ রিসেটের কারণে আর পাওয়া যাচ্ছে না।', 410
    return send_from_directory(UPLOAD_DIR, item['stored_name'], as_attachment=as_attachment, download_name=item['original_name'])

@app.route('/file/<int:file_id>/status', methods=['POST'])
def update_status(file_id):
    if not admin_required(): abort(403)
    status = request.form.get('status')
    if status not in {'নতুন','প্রিন্ট হচ্ছে','সম্পন্ন'}: abort(400)
    with db() as con: con.execute('UPDATE files SET status=? WHERE id=?', (status,file_id))
    return redirect(url_for('dashboard'))

@app.route('/file/<int:file_id>/delete', methods=['POST'])
def delete_file(file_id):
    if not admin_required(): abort(403)
    with db() as con:
        item = con.execute('SELECT stored_name FROM files WHERE id=?', (file_id,)).fetchone()
        if item:
            try: (UPLOAD_DIR / item['stored_name']).unlink(missing_ok=True)
            except OSError: pass
            con.execute('DELETE FROM files WHERE id=?', (file_id,))
    flash('ফাইল মুছে ফেলা হয়েছে।')
    return redirect(url_for('dashboard'))

@app.errorhandler(413)
def too_large(_): return f'ফাইলের আকার বেশি। সর্বোচ্চ {MAX_MB} MB পর্যন্ত পাঠানো যাবে।', 413

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT','5000')))
