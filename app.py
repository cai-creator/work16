from flask import Flask, request, redirect, url_for, render_template_string, session
import hashlib
import time
import sqlite3
import smtplib
from email.mime.text import MIMEText

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'
DATABASE = 'users.db'

def init_db():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  username TEXT UNIQUE NOT NULL,
                  password TEXT NOT NULL,
                  email TEXT UNIQUE NOT NULL,
                  verified INTEGER DEFAULT 0,
                  code TEXT,
                  create_time INTEGER)''')
    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def generate_code(username):
    return hashlib.md5((username + str(time.time())).encode()).hexdigest()[:6].upper()

app.config['MAIL_SERVER'] = 'smtp.qq.com'
app.config['MAIL_PORT'] = 587
app.config['DEBUG_MODE'] = False

def send_email(sender_email, sender_password, to_email, username, code):
    url = f"http://127.0.0.1:5000/verify?user={username}&code={code}"
    
    subject = "账户激活"
    body = f"点击以下链接激活您的账户：\n{url}\n\n链接有效期为1小时。"
    
    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = sender_email
    msg['To'] = to_email
    
    try:
        server = smtplib.SMTP(app.config['MAIL_SERVER'], app.config['MAIL_PORT'])
        server.starttls()
        server.login(sender_email, sender_password)
        server.send_message(msg)
        server.quit()
        return (True, None)
    except Exception as e:
        print(f"邮件发送失败: {e}")
        return (False, str(e))

@app.route('/')
def index():
    return render_template_string('''
        <h1>用户注册系统</h1>
        <form method="POST" action="/register">
            <label>昵称:</label>
            <input type="text" name="username" required><br>
            <label>QQ邮箱:</label>
            <input type="email" name="email" required><br>
            <label>SMTP授权码:</label>
            <input type="password" name="password" required><br>
            <button type="submit">提交</button>
        </form>
    ''')

@app.route('/register', methods=['POST'])
def register():
    username = request.form['username']
    password = request.form['password']
    email = request.form['email']
    
    conn = get_db()
    c = conn.cursor()
    
    try:
        c.execute("SELECT * FROM users WHERE username=?", (username,))
        existing = c.fetchone()
        if existing:
            if existing['verified'] == 0 and (time.time() - existing['create_time'] < 3600):
                return "该昵称已被注册，请在1小时后重试或检查邮箱激活"
            elif existing['verified'] == 0 and (time.time() - existing['create_time'] >= 3600):
                c.execute("DELETE FROM users WHERE username=?", (username,))
            else:
                return "该昵称已被注册"
        
        c.execute("SELECT * FROM users WHERE email=?", (email,))
        existing_email = c.fetchone()
        if existing_email:
            return "该邮箱已被注册"
        
        code = generate_code(username)
        create_time = int(time.time())
        
        c.execute('INSERT INTO users (username, password, email, code, create_time) VALUES (?, ?, ?, ?, ?)',
                  (username, password, email, code, create_time))
        conn.commit()
        
        result = send_email(email, password, email, username, code)
        if result[0]:
            return "注册成功！请检查邮箱激活账户"
        else:
            c.execute("DELETE FROM users WHERE username=?", (username,))
            conn.commit()
            return f"邮件发送失败: {result[1]}"
    except Exception as e:
        return str(e)
    finally:
        conn.close()

@app.route('/verify')
def verify():
    username = request.args.get('user')
    code = request.args.get('code')
    
    conn = get_db()
    c = conn.cursor()
    
    try:
        c.execute("SELECT * FROM users WHERE username=?", (username,))
        user = c.fetchone()
        
        if not user:
            return "用户不存在"
        
        if user['verified'] == 1:
            return "账户已激活"
        
        if time.time() - user['create_time'] >= 3600:
            c.execute("DELETE FROM users WHERE username=?", (username,))
            conn.commit()
            return "激活链接已过期，请重新注册"
        
        if user['code'] == code:
            c.execute("UPDATE users SET verified=1 WHERE username=?", (username,))
            conn.commit()
            return "激活成功！您已成为会员"
        else:
            return "验证码错误"
    except Exception as e:
        return str(e)
    finally:
        conn.close()

if __name__ == '__main__':
    init_db()
    app.run(debug=True)