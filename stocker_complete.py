import os, uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError
from flask import Flask, request, redirect, session, flash, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "CHANGE-ME-before-deployment")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "false").lower() == "true")

REGION = os.environ.get("AWS_REGION", "ap-south-1")
LOCAL = os.environ.get("USE_LOCAL_STORE", "true").lower() == "true"
USERS_TABLE = os.environ.get("USERS_TABLE", "StockerUsers")
STOCKS_TABLE = os.environ.get("STOCKS_TABLE", "StockerStocks")
TX_TABLE = os.environ.get("TX_TABLE", "StockerTransactions")
SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@stocker.local").lower()
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "ChangeMe123!")

# Demonstration prices only; not live market quotes.
DEFAULT_STOCKS = {
    "TCS": ("Tata Consultancy Services", Decimal("3500.00")),
    "INFY": ("Infosys", Decimal("1600.00")),
    "RELIANCE": ("Reliance Industries", Decimal("2900.00")),
    "HDFCBANK": ("HDFC Bank", Decimal("1700.00")),
    "ITC": ("ITC Limited", Decimal("450.00")),
}
local_users = {}
local_stocks = {s: {"symbol": s, "name": n, "price": p, "active": True}
                for s, (n, p) in DEFAULT_STOCKS.items()}
local_transactions = []

if not LOCAL:
    db = boto3.resource("dynamodb", region_name=REGION)
    users_table, stocks_table, tx_table = (db.Table(USERS_TABLE), db.Table(STOCKS_TABLE), db.Table(TX_TABLE))
sns = boto3.client("sns", region_name=REGION) if SNS_TOPIC_ARN else None

def dec(v):
    return Decimal(str(v)).quantize(Decimal("0.01"))

def notify(message):
    if sns:
        try:
            sns.publish(TopicArn=SNS_TOPIC_ARN, Subject="Stocker notification", Message=message)
        except Exception as exc:
            print("SNS notification failed:", exc)

def get_user(email):
    if LOCAL:
        return local_users.get(email)
    return users_table.get_item(Key={"email": email}).get("Item")

def put_user(user):
    if LOCAL:
        local_users[user["email"]] = user
    else:
        users_table.put_item(Item=user)

def get_stock(symbol):
    if LOCAL:
        return local_stocks.get(symbol)
    return stocks_table.get_item(Key={"symbol": symbol}).get("Item")

def save_stock(stock):
    if LOCAL:
        local_stocks[stock["symbol"]] = stock
    else:
        stocks_table.put_item(Item=stock)

def all_stocks():
    items = list(local_stocks.values()) if LOCAL else stocks_table.scan().get("Items", [])
    return sorted(items, key=lambda x: x["symbol"])

def save_tx(tx):
    if LOCAL:
        local_transactions.append(tx)
    else:
        tx_table.put_item(Item=tx)

def user_txs(email):
    if LOCAL:
        return sorted([x for x in local_transactions if x["email"] == email],
                      key=lambda x: x["timestamp"], reverse=True)
    return tx_table.query(KeyConditionExpression=Key("email").eq(email),
                          ScanIndexForward=False, Limit=100).get("Items", [])

def create_admin():
    if not get_user(ADMIN_EMAIL):
        put_user({"email": ADMIN_EMAIL, "name": "Stocker Admin",
                  "password_hash": generate_password_hash(ADMIN_PASSWORD),
                  "role": "admin", "cash": Decimal("0.00"),
                  "holdings": {}, "average_cost": {}})
create_admin()

def current_user():
    return get_user(session["email"]) if session.get("email") else None

def auth(admin=False):
    user = current_user()
    if not user:
        flash("Please log in first.", "error")
        return False
    if admin and user.get("role") != "admin":
        flash("Administrator access required.", "error")
        return False
    return True

BASE = """
<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Stocker</title><style>
*{box-sizing:border-box}body{margin:0;background:#f2f5fa;color:#172033;font:15px Arial}
header{background:#101b35;color:white;padding:18px 5%;display:flex;justify-content:space-between;flex-wrap:wrap}
header a{color:white;text-decoration:none;margin:0 8px}.brand{font-size:22px;font-weight:bold;letter-spacing:2px}
main{max-width:1050px;margin:28px auto;padding:0 16px}.card{background:white;padding:20px;border-radius:12px;margin:15px 0;box-shadow:0 4px 18px #14213d0d}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}.metric{font-size:25px;font-weight:bold;margin-top:8px}
input,select{width:100%;padding:11px;border:1px solid #ccd4df;border-radius:7px;margin:5px 0 12px}
label{font-weight:bold}button{background:#2459d3;color:white;border:0;border-radius:7px;padding:11px 16px;cursor:pointer}
.sell{background:#b93838}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:10px;border-bottom:1px solid #e7ebf1}
.flash{padding:12px;margin:10px 0;border-radius:7px}.success{background:#e4f8ed;color:#12633b}.error{background:#ffeded;color:#9a2525}
.auth{max-width:440px;margin:45px auto}.muted{color:#69758a}.positive{color:green}.negative{color:#b22}
footer{text-align:center;color:#788397;padding:25px}
</style></head><body><header><a class="brand" href="/">STOCKER</a><nav>
{% if user %}<a href="/dashboard">Dashboard</a><a href="/transactions">Transactions</a>{% if user.role=='admin' %}<a href="/admin">Admin</a>{% endif %}<a href="/logout">Logout</a>
{% else %}<a href="/login">Login</a><a href="/register">Register</a>{% endif %}</nav></header>
<main>{% with msgs=get_flashed_messages(with_categories=true) %}{% for c,m in msgs %}<div class="flash {{c}}">{{m}}</div>{% endfor %}{% endwith %}{{ body|safe }}</main>
<footer>Educational virtual trading simulator · No real-money trades</footer></body></html>
"""
def page(body, user=None):
    return render_template_string(BASE, body=body, user=user)

@app.route("/")
def home():
    return redirect("/dashboard" if session.get("email") else "/login")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name=request.form.get("name","").strip()
        email=request.form.get("email","").strip().lower()
        password=request.form.get("password","")
        if not name or "@" not in email or len(password)<8:
            flash("Enter name, valid email and password of at least 8 characters.", "error")
            return redirect("/register")
        if get_user(email):
            flash("Email already registered.", "error"); return redirect("/register")
        put_user({"email":email,"name":name,"password_hash":generate_password_hash(password),
                  "role":"trader","cash":Decimal("100000.00"),"holdings":{},"average_cost":{}})
        session.clear(); session["email"]=email
        notify(f"Welcome {name}! Your Stocker virtual account is ready.")
        flash("Registration successful. ₹1,00,000 virtual cash added.", "success")
        return redirect("/dashboard")
    return page("""<section class="card auth"><h2>Create account</h2><form method="post">
    <label>Name</label><input name="name" required><label>Email</label><input name="email" type="email" required>
    <label>Password (8+ characters)</label><input name="password" type="password" minlength="8" required>
    <button>Register</button></form><p>Already registered? <a href="/login">Login</a></p></section>""")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        email=request.form.get("email","").strip().lower()
        user=get_user(email)
        if user and check_password_hash(user["password_hash"],request.form.get("password","")):
            session.clear(); session["email"]=email
            return redirect("/admin" if user.get("role")=="admin" else "/dashboard")
        flash("Invalid email or password.", "error")
    return page("""<section class="card auth"><h2>Login</h2><form method="post">
    <label>Email</label><input name="email" type="email" required><label>Password</label>
    <input name="password" type="password" required><button>Login</button></form>
    <p>New user? <a href="/register">Register</a></p></section>""")

@app.route("/logout")
def logout():
    session.clear(); return redirect("/login")

@app.route("/dashboard")
def dashboard():
    if not auth(): return redirect("/login")
    u=current_user()
    if u.get("role")=="admin": return redirect("/admin")
    holdings=u.get("holdings",{}); avg=u.get("average_cost",{})
    value=Decimal("0"); cost=Decimal("0"); rows=""
    for sym,q0 in holdings.items():
        st=get_stock(sym)
        if not st: continue
        q=int(q0); price=dec(st["price"]); basis=dec(avg.get(sym,price))
        value+=price*q; cost+=basis*q
        rows+=f"<tr><td>{sym}</td><td>{q}</td><td>₹{price}</td><td>₹{price*q}</td><td>₹{basis*q}</td></tr>"
    stocks=[s for s in all_stocks() if s.get("active",True)]
    opts="".join(f'<option value="{s["symbol"]}">{s["symbol"]} — ₹{s["price"]}</option>' for s in stocks)
    stockrows="".join(f'<tr><td>{s["symbol"]}</td><td>{s["name"]}</td><td>₹{s["price"]}</td></tr>' for s in stocks)
    pnl=value-cost
    body=f"""<h2>Welcome, {u['name']}</h2><p class="muted">Virtual trading dashboard</p>
    <div class="grid"><section class="card">Available virtual cash<div class="metric">₹{u['cash']}</div></section>
    <section class="card">Portfolio market value<div class="metric">₹{value}</div></section>
    <section class="card">Unrealised profit/loss<div class="metric {'positive' if pnl>=0 else 'negative'}">₹{pnl}</div></section></div>
    <section class="card"><h3>Buy / Sell stocks</h3><form method="post" action="/trade">
    <label>Stock</label><select name="symbol" required>{opts}</select><label>Quantity</label>
    <input type="number" name="quantity" min="1" max="100000" value="1" required>
    <button name="side" value="buy">Buy</button> <button class="sell" name="side" value="sell">Sell</button></form></section>
    <section class="card"><h3>Available stocks (demo prices)</h3><table><tr><th>Symbol</th><th>Company</th><th>Price</th></tr>{stockrows}</table></section>
    <section class="card"><h3>My portfolio</h3><table><tr><th>Stock</th><th>Qty</th><th>Price</th><th>Value</th><th>Cost</th></tr>
    {rows or '<tr><td colspan="5">No holdings yet.</td></tr>'}</table></section>"""
    return page(body,u)

@app.route("/trade",methods=["POST"])
def trade():
    if not auth(): return redirect("/login")
    u=current_user()
    if u.get("role")!="trader": return redirect("/admin")
    symbol=request.form.get("symbol","").upper(); side=request.form.get("side","").lower()
    try:
        qty=int(request.form.get("quantity","0"))
        if qty<1 or qty>100000: raise ValueError
    except ValueError:
        flash("Enter a valid positive quantity.","error"); return redirect("/dashboard")
    st=get_stock(symbol)
    if not st or not st.get("active",True) or side not in ("buy","sell"):
        flash("Invalid or unavailable stock.","error"); return redirect("/dashboard")
    price=dec(st["price"]); total=price*qty
    holdings=dict(u.get("holdings",{})); avg=dict(u.get("average_cost",{}))
    old=int(holdings.get(symbol,0)); cash=dec(u["cash"])
    if side=="buy":
        if cash<total: flash("Insufficient virtual cash.","error"); return redirect("/dashboard")
        oldavg=dec(avg.get(symbol,price)); new=old+qty
        avg[symbol]=(oldavg*old+total)/Decimal(new); holdings[symbol]=new; cash-=total
    else:
        if old<qty: flash("You do not own enough shares.","error"); return redirect("/dashboard")
        new=old-qty; cash+=total
        if new: holdings[symbol]=new
        else: holdings.pop(symbol,None); avg.pop(symbol,None)
    u["cash"]=cash; u["holdings"]=holdings; u["average_cost"]=avg; put_user(u)
    stamp=datetime.now(timezone.utc).isoformat()
    save_tx({"transaction_id":str(uuid.uuid4()),"email":u["email"],"timestamp":stamp,
             "symbol":symbol,"side":side,"quantity":qty,"price":price,"total":total})
    notify(f"{side.upper()} {qty} shares of {symbol} at ₹{price}. Virtual trade only.")
    flash(f"{side.title()} successful: {qty} {symbol}, total ₹{total}.","success")
    return redirect("/dashboard")

@app.route("/transactions")
def transactions():
    if not auth(): return redirect("/login")
    u=current_user()
    if u.get("role")=="admin": return redirect("/admin")
    rows="".join(f"<tr><td>{t['timestamp']}</td><td>{t['side'].upper()}</td><td>{t['symbol']}</td><td>{t['quantity']}</td><td>₹{t['price']}</td><td>₹{t['total']}</td></tr>" for t in user_txs(u["email"]))
    return page(f"""<section class="card"><h2>Transaction history</h2><table>
    <tr><th>Time (UTC)</th><th>Type</th><th>Stock</th><th>Qty</th><th>Price</th><th>Total</th></tr>
    {rows or '<tr><td colspan="6">No transactions yet.</td></tr>'}</table></section>""",u)

@app.route("/admin")
def admin():
    if not auth(admin=True): return redirect("/dashboard")
    u=current_user()
    rows=""
    for s in all_stocks():
        status="Active" if s.get("active",True) else "Disabled"
        rows+=f"""<tr><td>{s['symbol']}</td><td>{s['name']}</td><td>₹{s['price']}</td><td>{status}</td>
        <td><form method="post" action="/admin/toggle"><input type="hidden" name="symbol" value="{s['symbol']}">
        <button class="sell">Toggle status</button></form></td></tr>"""
    body=f"""<h2>Admin dashboard</h2><section class="card"><h3>Add / update stock</h3>
    <form method="post" action="/admin/save"><label>Symbol</label><input name="symbol" required>
    <label>Company name</label><input name="name" required><label>Demo price (INR)</label>
    <input name="price" type="number" min="0.01" step="0.01" required><button>Save stock</button></form></section>
    <section class="card"><h3>Manage stocks</h3><table><tr><th>Symbol</th><th>Name</th><th>Price</th><th>Status</th><th>Action</th></tr>{rows}</table></section>"""
    return page(body,u)

@app.route("/admin/save",methods=["POST"])
def admin_save():
    if not auth(admin=True): return redirect("/dashboard")
    symbol=request.form.get("symbol","").strip().upper()
    name=request.form.get("name","").strip()
    try:
        price=dec(request.form.get("price","0"))
        if not symbol.isalnum() or not name or price<=0: raise ValueError
    except (ValueError,InvalidOperation):
        flash("Enter a valid symbol, company name and positive price.","error"); return redirect("/admin")
    old=get_stock(symbol)
    save_stock({"symbol":symbol,"name":name,"price":price,"active":old.get("active",True) if old else True})
    flash(f"{symbol} saved.","success"); return redirect("/admin")

@app.route("/admin/toggle",methods=["POST"])
def admin_toggle():
    if not auth(admin=True): return redirect("/dashboard")
    symbol=request.form.get("symbol","").upper(); st=get_stock(symbol)
    if st:
        st["active"]=not st.get("active",True); save_stock(st)
        flash(f"{symbol} status changed.","success")
    return redirect("/admin")

if __name__=="__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT","5000")),debug=False)
