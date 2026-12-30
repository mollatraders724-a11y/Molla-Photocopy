import os, io, sqlite3, secrets, hmac
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory, abort, make_response, jsonify
from werkzeug.utils import secure_filename
import qrcode

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
MAX_MB = int(os.environ.get('MAX_UPLOAD_MB', '50'))
app.config['MAX_CONTENT_LENGTH'] = MAX_MB * 1024 * 1024
SHOP = 'মোল্লা ট্রেডার্স এন্ড ফটোকপি সেন্টার'
DATA_DIR = Path(os.environ.get('DATA_DIR', '/tmp/molla-smart-data'))
UPLOAD_DIR = DATA_DIR / 'uploads'
DB_PATH = DATA_DIR / 'molla.sqlite3'
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ADMIN_USER = os.environ.get('ADMIN_USER', 'admin')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'ChangeMe-2468!')
UPLOAD_CODE = os.environ.get('UPLOAD_CODE', 'molla-upload')
PRINT_AGENT_TOKEN = os.environ.get('PRINT_AGENT_TOKEN', '')
ALLOWED = {'.pdf','.png','.jpg','.jpeg','.webp','.gif','.bmp','.doc','.docx','.xls','.xlsx','.ppt','.pptx','.txt','.csv'}
WAITING, APPROVED, PRINTING, DONE, REJECTED, FAILED = 'অনুমোদনের অপেক্ষায়', 'অনুমোদিত', 'প্রিন্ট হচ্ছে', 'সম্পন্ন', 'প্রত্যাখ্যাত', 'প্রিন্ট ব্যর্থ'

def db():
    con = sqlite3.connect(DB_PATH, timeout=20)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT, original_name TEXT NOT NULL,
            stored_name TEXT NOT NULL, customer_name TEXT, size INTEGER NOT NULL,
            created_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'অনুমোদনের অপেক্ষায়',
            print_error TEXT, print_attempts INTEGER NOT NULL DEFAULT 0,
            approved_at TEXT, printed_at TEXT)""")
        cols = {r['name'] for r in con.execute('PRAGMA table_info(files)').fetchall()}
        for name, ddl in [('print_error','TEXT'),('print_attempts','INTEGER NOT NULL DEFAULT 0'),('approved_at','TEXT'),('printed_at','TEXT')]:
            if name not in cols: con.execute(f'ALTER TABLE files ADD COLUMN {name} {ddl}')
        con.execute("UPDATE files SET status=? WHERE status='নতুন'", (WAITING,))
init_db()

def base_url():
    configured = os.environ.get('PUBLIC_BASE_URL', '').strip().rstrip('/')
    return configured or request.url_root.rstrip('/')

def admin_required(): return session.get('admin') is True

def agent_required():
    supplied = request.headers.get('Authorization', '')
    token = supplied[7:] if supplied.startswith('Bearer ') else request.headers.get('X-Print-Agent-Token', '')
    return bool(PRINT_AGENT_TOKEN and token and hmac.compare_digest(token, PRINT_AGENT_TOKEN))

def get_file(file_id):
    with db() as con: return con.execute('SELECT * FROM files WHERE id=?', (file_id,)).fetchone()

@app.after_request
def secure_headers(resp):
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['Referrer-Policy'] = 'same-origin'
    resp.headers['X-Frame-Options'] = 'SAMEORIGIN'
    return resp

@app.route('/')
def home(): return redirect(url_for('dashboard') if admin_required() else url_for('login'))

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
        valid = [f for f in request.files.getlist('files') if f and f.filename]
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
                con.execute('INSERT INTO files(original_name,stored_name,customer_name,size,created_at,status) VALUES(?,?,?,?,?,?)',
                    (original, stored, request.form.get('customer_name','').strip()[:100], path.stat().st_size, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), WAITING))
            saved += 1
        flash(f'{saved}টি ফাইল সফলভাবে পাঠানো হয়েছে। অ্যাডমিন অনুমোদনের পর প্রিন্ট হবে।' if saved else 'সমর্থিত ফাইল নির্বাচন করুন।')
    return render_template('upload.html', shop=SHOP, max_mb=MAX_MB)

@app.route('/qr.png')
def qr():
    target = base_url() + url_for('upload') + '?' + urlencode({'code': UPLOAD_CODE})
    img = qrcode.make(target); buf = io.BytesIO(); img.save(buf, format='PNG'); buf.seek(0)
    return make_response((buf.getvalue(), 200, {'Content-Type':'image/png','Cache-Control':'no-store'}))

@app.route('/dashboard')
def dashboard():
    if not admin_required(): return redirect(url_for('login'))
    with db() as con:
        items = con.execute('SELECT * FROM files ORDER BY id DESC LIMIT 250').fetchall()
        total = con.execute('SELECT COUNT(*) FROM files').fetchone()[0]
        today = datetime.now().strftime('%Y-%m-%d')
        today_count = con.execute('SELECT COUNT(*) FROM files WHERE created_at LIKE ?', (today+'%',)).fetchone()[0]
        waiting = con.execute('SELECT COUNT(*) FROM files WHERE status IN (?,?)', (WAITING, FAILED)).fetchone()[0]
        completed = con.execute('SELECT COUNT(*) FROM files WHERE status=?', (DONE,)).fetchone()[0]
    upload_url = base_url() + url_for('upload') + '?' + urlencode({'code': UPLOAD_CODE})
    return render_template('dashboard.html', shop=SHOP, items=items, total=total, today_count=today_count,
        waiting=waiting, completed=completed, upload_url=upload_url, base=base_url(),
        waiting_status=WAITING, approved_status=APPROVED, printing_status=PRINTING,
        done_status=DONE, rejected_status=REJECTED, failed_status=FAILED, agent_configured=bool(PRINT_AGENT_TOKEN))

@app.route('/file/<int:file_id>/approve', methods=['POST'])
def approve_file(file_id):
    if not admin_required(): abort(403)
    with db() as con:
        cur = con.execute('UPDATE files SET status=?, approved_at=?, print_error=NULL WHERE id=? AND status IN (?,?)',
            (APPROVED, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), file_id, WAITING, FAILED))
    flash('ফাইল অনুমোদিত হয়েছে। Print Agent অনলাইনে থাকলে স্বয়ংক্রিয়ভাবে প্রিন্ট হবে।' if cur.rowcount else 'এই ফাইলটি অনুমোদনের অপেক্ষায় নেই।')
    return redirect(url_for('dashboard'))

@app.route('/file/<int:file_id>/reject', methods=['POST'])
def reject_file(file_id):
    if not admin_required(): abort(403)
    with db() as con: con.execute('UPDATE files SET status=?, print_error=NULL WHERE id=? AND status=?', (REJECTED, file_id, WAITING))
    flash('ফাইল প্রত্যাখ্যান করা হয়েছে।')
    return redirect(url_for('dashboard'))

@app.route('/file/<int:file_id>/download')
def download(file_id):
    if not admin_required(): abort(403)
    return serve_file(file_id, True)

@app.route('/file/<int:file_id>/view')
def view_file(file_id):
    if not admin_required(): abort(403)
    return serve_file(file_id, False)

def serve_file(file_id, as_attachment):
    item = get_file(file_id)
    if not item: abort(404)
    if not (UPLOAD_DIR / item['stored_name']).is_file(): return 'ফাইলটি পাওয়া যাচ্ছে না। স্থায়ী স্টোরেজ কনফিগার করা আছে কি না দেখুন।', 410
    return send_from_directory(UPLOAD_DIR, item['stored_name'], as_attachment=as_attachment, download_name=item['original_name'])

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

# Authenticated API used only by the Windows computer inside the shop.
@app.route('/agent/claim', methods=['POST'])
def agent_claim():
    if not agent_required(): abort(401)
    with db() as con:
        con.execute('BEGIN IMMEDIATE')
        item = con.execute('SELECT * FROM files WHERE status=? ORDER BY approved_at,id LIMIT 1', (APPROVED,)).fetchone()
        if not item:
            con.commit(); return jsonify({'job': None})
        con.execute('UPDATE files SET status=?, print_attempts=print_attempts+1 WHERE id=? AND status=?', (PRINTING, item['id'], APPROVED))
        con.commit()
    return jsonify({'job': {'id': item['id'], 'filename': item['original_name'], 'download_url': url_for('agent_file', file_id=item['id'], _external=True)}})

@app.route('/agent/file/<int:file_id>')
def agent_file(file_id):
    if not agent_required(): abort(401)
    item = get_file(file_id)
    if not item or item['status'] != PRINTING: abort(404)
    return send_from_directory(UPLOAD_DIR, item['stored_name'], as_attachment=True, download_name=item['original_name'])

@app.route('/agent/complete/<int:file_id>', methods=['POST'])
def agent_complete(file_id):
    if not agent_required(): abort(401)
    with db() as con:
        con.execute('UPDATE files SET status=?, printed_at=?, print_error=NULL WHERE id=? AND status=?',
            (DONE, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), file_id, PRINTING))
    return jsonify({'ok': True})

@app.route('/agent/fail/<int:file_id>', methods=['POST'])
def agent_fail(file_id):
    if not agent_required(): abort(401)
    message = (request.json or {}).get('error', 'Print failed')[:500]
    with db() as con: con.execute('UPDATE files SET status=?, print_error=? WHERE id=? AND status=?', (FAILED, message, file_id, PRINTING))
    return jsonify({'ok': True})

@app.errorhandler(413)
def too_large(_): return f'ফাইলের আকার বেশি। সর্বোচ্চ {MAX_MB} MB পর্যন্ত পাঠানো যাবে।', 413

if __name__ == '__main__': app.run(host='0.0.0.0', port=int(os.environ.get('PORT','5000')))
