# QuickBooks-Style System (Modern UI + POS + Roles + Deployment Ready)
# Stack: Flask + SQLite + Bootstrap (Modern UI)

from flask import Flask, request, redirect, session, send_file
import sqlite3, hashlib

app = Flask(__name__)
app.secret_key = "securekey"
DB = "system.db"

# ---------------- HELPERS ----------------
def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

# ---------------- DATABASE ----------------
def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS inventory (
        id INTEGER PRIMARY KEY,
        item TEXT,
        quantity INTEGER,
        price REAL
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS sales (
        id INTEGER PRIMARY KEY,
        item TEXT,
        quantity INTEGER,
        total REAL
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS ledger (
        id INTEGER PRIMARY KEY,
        account TEXT,
        debit REAL,
        credit REAL
    )""")

    conn.commit()
    conn.close()

# ---------------- ROLE CHECK ----------------
def check_role(roles):
    return 'user' in session and session.get('role') in roles

# ---------------- LOGIN ----------------
@app.route('/', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        u = request.form['username']
        p = hash_pw(request.form['password'])

        conn = sqlite3.connect(DB)
        c = conn.cursor()
        c.execute("SELECT username, role FROM users WHERE username=? AND password=?", (u,p))
        user = c.fetchone()
        conn.close()

        if user:
            session['user'] = user[0]
            session['role'] = user[1]
            return redirect('/dashboard')

    return """
    <link rel='stylesheet' href='https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css'>
    <div class='container mt-5'>
    <h2>Login</h2>
    <form method='post'>
    <input class='form-control mb-2' name='username' placeholder='Username'>
    <input class='form-control mb-2' type='password' name='password' placeholder='Password'>
    <button class='btn btn-primary'>Login</button>
    </form></div>
    """

# ---------------- DASHBOARD ----------------
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/')

    return f"""
    <link rel='stylesheet' href='https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css'>
    <div class='container-fluid'>
    <h2>Dashboard ({session['role']})</h2>
    <div class='row'>
        <div class='col'><a class='btn btn-success w-100' href='/pos'>POS Sales</a></div>
        <div class='col'><a class='btn btn-info w-100' href='/inventory'>Inventory</a></div>
        <div class='col'><a class='btn btn-warning w-100' href='/accounting'>Accounting</a></div>
        <div class='col'><a class='btn btn-secondary w-100' href='/reports'>Reports</a></div>
    </div>
    </div>
    """

# ---------------- POS SCREEN ----------------
@app.route('/pos', methods=['GET','POST'])
def pos():
    if not check_role(['Admin','Salesperson']):
        return "Access Denied"

    conn = sqlite3.connect(DB)
    c = conn.cursor()

    items = c.execute("SELECT item, price FROM inventory").fetchall()

    if request.method == 'POST':
        item = request.form['item']
        qty = int(request.form['qty'])

        price = c.execute("SELECT price FROM inventory WHERE item=?", (item,)).fetchone()[0]
        total = price * qty

        c.execute("INSERT INTO sales VALUES (NULL,?,?,?)", (item,qty,total))
        c.execute("INSERT INTO ledger (account,debit,credit) VALUES ('Cash',?,0)", (total,))
        c.execute("INSERT INTO ledger (account,debit,credit) VALUES ('Revenue',0,?)", (total,))

        conn.commit()

    conn.close()

    options = ''.join([f"<option>{i[0]}</option>" for i in items])

    return f"""
    <link rel='stylesheet' href='https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css'>
    <div class='container'>
    <h2>POS Sales</h2>
    <form method='post'>
    <select name='item' class='form-control mb-2'>{options}</select>
    <input name='qty' class='form-control mb-2' placeholder='Quantity'>
    <button class='btn btn-success'>Sell</button>
    </form>
    </div>
    """

# ---------------- INVENTORY ----------------
@app.route('/inventory', methods=['GET','POST'])
def inventory():
    if not check_role(['Admin','Accountant']):
        return "Access Denied"

    conn = sqlite3.connect(DB)
    c = conn.cursor()

    if request.method == 'POST':
        c.execute("INSERT INTO inventory VALUES (NULL,?,?,?)",
                  (request.form['item'], request.form['qty'], request.form['price']))
        conn.commit()

    data = c.execute("SELECT * FROM inventory").fetchall()
    conn.close()

    rows = ''.join([f"<tr><td>{d[1]}</td><td>{d[2]}</td><td>{d[3]}</td></tr>" for d in data])

    return f"""
    <link rel='stylesheet' href='https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css'>
    <div class='container'>
    <h2>Inventory</h2>
    <form method='post'>
    <input name='item' placeholder='Item' class='form-control mb-2'>
    <input name='qty' placeholder='Qty' class='form-control mb-2'>
    <input name='price' placeholder='Price' class='form-control mb-2'>
    <button class='btn btn-primary'>Add</button>
    </form>
    <table class='table mt-3'><tr><th>Item</th><th>Qty</th><th>Price</th></tr>{rows}</table>
    </div>
    """

# ---------------- ACCOUNTING ----------------
@app.route('/accounting')
def accounting():
    if not check_role(['Admin','Accountant']):
        return "Access Denied"

    conn = sqlite3.connect(DB)
    data = conn.execute("SELECT * FROM ledger").fetchall()
    conn.close()

    rows = ''.join([f"<tr><td>{d[1]}</td><td>{d[2]}</td><td>{d[3]}</td></tr>" for d in data])

    return f"""
    <link rel='stylesheet' href='https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css'>
    <div class='container'>
    <h2>Ledger</h2>
    <table class='table'><tr><th>Account</th><th>Debit</th><th>Credit</th></tr>{rows}</table>
    </div>
    """

# ---------------- REPORTS ----------------
@app.route('/reports')
def reports():
    conn = sqlite3.connect(DB)

    revenue = conn.execute("SELECT SUM(total) FROM sales").fetchone()[0] or 0
    expenses = conn.execute("SELECT SUM(debit) FROM ledger WHERE account='Expense'").fetchone()[0] or 0

    conn.close()

    return f"""
    <link rel='stylesheet' href='https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css'>
    <div class='container'>
    <h2>Reports</h2>
    <p>Revenue: {revenue}</p>
    <p>Expenses: {expenses}</p>
    <p>Profit: {revenue - expenses}</p>
    </div>
    """

# ---------------- RUN ----------------
if __name__ == '__main__':
    init_db()
    app.run(debug=True)
