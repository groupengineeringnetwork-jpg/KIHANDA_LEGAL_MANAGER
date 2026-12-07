import os
from datetime import datetime, date
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort, send_from_directory
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "CHANGE-ME-IN-PRODUCTION")
db_url = os.getenv("DATABASE_URL", "sqlite:///kihanda.db")
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
app.config["UPLOAD_FOLDER"] = os.getenv("UPLOAD_FOLDER", os.path.join(app.root_path, "uploads"))
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
db = SQLAlchemy(app)

ROLES = ["Administrateur", "Avocat", "Secrétariat", "Comptabilité", "Client"]
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "doc", "docx", "xls", "xlsx", "txt"}

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(40), nullable=False, default="Avocat")
    active = db.Column(db.Boolean, default=True)
    client_id = db.Column(db.Integer, db.ForeignKey("client.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Client(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_type = db.Column(db.String(30), default="Personne physique")
    name = db.Column(db.String(160), nullable=False)
    phone = db.Column(db.String(60))
    email = db.Column(db.String(160))
    address = db.Column(db.String(255))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Case(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(60), unique=True, nullable=False)
    title = db.Column(db.String(180), nullable=False)
    client_id = db.Column(db.Integer, db.ForeignKey("client.id"), nullable=False)
    opposing_party = db.Column(db.String(180))
    court = db.Column(db.String(180))
    case_type = db.Column(db.String(100))
    status = db.Column(db.String(50), default="En cours")
    lawyer = db.Column(db.String(120))
    opening_date = db.Column(db.Date)
    summary = db.Column(db.Text)
    client = db.relationship("Client", backref="cases")

class Hearing(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    case_id = db.Column(db.Integer, db.ForeignKey("case.id"), nullable=True)
    title = db.Column(db.String(180), nullable=False)
    court = db.Column(db.String(180))
    hearing_date = db.Column(db.DateTime, nullable=False)
    notes = db.Column(db.Text)
    case = db.relationship("Case", backref="hearings")

class Document(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    case_id = db.Column(db.Integer, db.ForeignKey("case.id"), nullable=True)
    client_id = db.Column(db.Integer, db.ForeignKey("client.id"), nullable=True)
    filename = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    case = db.relationship("Case", backref="documents")
    client = db.relationship("Client", backref="documents")

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(20), nullable=False)  # Recette / Dépense
    label = db.Column(db.String(180), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(5), default="CDF")
    client_id = db.Column(db.Integer, db.ForeignKey("client.id"), nullable=True)
    case_id = db.Column(db.Integer, db.ForeignKey("case.id"), nullable=True)
    paid_at = db.Column(db.Date, default=date.today)
    notes = db.Column(db.Text)
    client = db.relationship("Client", backref="transactions")
    case = db.relationship("Case", backref="transactions")

def current_user():
    uid = session.get("user_id")
    return db.session.get(User, uid) if uid else None

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def roles_required(*roles):
    def deco(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user or user.role not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return deco

@app.context_processor
def inject_globals():
    return {"current_user": current_user(), "today": date.today()}

@app.route("/health")
def health():
    return {"status": "ok", "application": "KIHANDA & ASSOCIES LEGAL MANAGER"}

@app.route("/")
def index():
    if not current_user():
        return redirect(url_for("login"))
    return redirect(url_for("dashboard"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email, active=True).first()
        if user and user.check_password(password):
            session.clear()
            session["user_id"] = user.id
            flash("Connexion réussie.", "success")
            return redirect(url_for("dashboard"))
        flash("Adresse e-mail ou mot de passe incorrect.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Vous êtes déconnecté.", "success")
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    if user.role == "Client":
        return redirect(url_for("client_portal"))
    return render_template("dashboard.html",
        clients=Client.query.count(), cases=Case.query.filter_by(status="En cours").count(),
        closed=Case.query.filter_by(status="Clôturé").count(),
        hearings=Hearing.query.filter(Hearing.hearing_date >= datetime.now()).order_by(Hearing.hearing_date).limit(6).all(),
        recent_cases=Case.query.order_by(Case.id.desc()).limit(6).all())

@app.route("/clients", methods=["GET", "POST"])
@roles_required("Administrateur", "Avocat", "Secrétariat")
def clients():
    if request.method == "POST":
        c = Client(client_type=request.form.get("client_type"), name=request.form.get("name","").strip(),
                   phone=request.form.get("phone"), email=request.form.get("email"), address=request.form.get("address"),
                   notes=request.form.get("notes"))
        if not c.name:
            flash("Le nom du client est obligatoire.", "danger")
        else:
            db.session.add(c); db.session.commit()
            flash("Client enregistré.", "success")
            return redirect(url_for("clients"))
    items = Client.query.order_by(Client.id.desc()).all()
    return render_template("clients.html", items=items)

@app.route("/cases", methods=["GET", "POST"])
@roles_required("Administrateur", "Avocat", "Secrétariat")
def cases():
    if request.method == "POST":
        try:
            c = Case(reference=request.form.get("reference","").strip(), title=request.form.get("title","").strip(),
                client_id=int(request.form.get("client_id")), opposing_party=request.form.get("opposing_party"),
                court=request.form.get("court"), case_type=request.form.get("case_type"),
                status=request.form.get("status","En cours"), lawyer=request.form.get("lawyer"),
                opening_date=date.fromisoformat(request.form["opening_date"]) if request.form.get("opening_date") else None,
                summary=request.form.get("summary"))
            db.session.add(c); db.session.commit()
            flash("Dossier créé.", "success"); return redirect(url_for("cases"))
        except Exception:
            db.session.rollback(); flash("Vérifiez les champs et l'unicité de la référence.", "danger")
    return render_template("cases.html", items=Case.query.order_by(Case.id.desc()).all(), clients=Client.query.order_by(Client.name).all())

@app.route("/hearings", methods=["GET", "POST"])
@roles_required("Administrateur", "Avocat", "Secrétariat")
def hearings():
    if request.method == "POST":
        try:
            h = Hearing(title=request.form.get("title","").strip(), court=request.form.get("court"),
                case_id=int(request.form["case_id"]) if request.form.get("case_id") else None,
                hearing_date=datetime.fromisoformat(request.form.get("hearing_date")), notes=request.form.get("notes"))
            db.session.add(h); db.session.commit(); flash("Audience enregistrée.", "success")
            return redirect(url_for("hearings"))
        except Exception:
            db.session.rollback(); flash("Veuillez vérifier les informations de l'audience.", "danger")
    return render_template("hearings.html", items=Hearing.query.order_by(Hearing.hearing_date.desc()).all(), cases=Case.query.all())

@app.route("/documents", methods=["GET", "POST"])
@roles_required("Administrateur", "Avocat", "Secrétariat")
def documents():
    if request.method == "POST":
        f = request.files.get("file")
        if not f or not f.filename:
            flash("Sélectionnez un document.", "danger")
        elif "." not in f.filename or f.filename.rsplit(".",1)[1].lower() not in ALLOWED_EXTENSIONS:
            flash("Format non autorisé.", "danger")
        else:
            safe = secure_filename(f.filename)
            stored = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}_{safe}"
            f.save(os.path.join(app.config["UPLOAD_FOLDER"], stored))
            doc = Document(filename=safe, stored_name=stored,
                case_id=int(request.form["case_id"]) if request.form.get("case_id") else None,
                client_id=int(request.form["client_id"]) if request.form.get("client_id") else None)
            db.session.add(doc); db.session.commit(); flash("Document archivé.", "success")
            return redirect(url_for("documents"))
    return render_template("documents.html", items=Document.query.order_by(Document.id.desc()).all(),
                           cases=Case.query.all(), clients=Client.query.all())

@app.route("/documents/<int:doc_id>/download")
@login_required
def download_document(doc_id):
    doc = db.get_or_404(Document, doc_id)
    if current_user().role == "Client":
        u = current_user()
        if not u.client_id or doc.client_id != u.client_id:
            abort(403)
    return send_from_directory(app.config["UPLOAD_FOLDER"], doc.stored_name, as_attachment=True, download_name=doc.filename)

@app.route("/finance", methods=["GET", "POST"])
@roles_required("Administrateur", "Comptabilité")
def finance():
    if request.method == "POST":
        try:
            t = Transaction(kind=request.form.get("kind"), label=request.form.get("label","").strip(),
                amount=float(request.form.get("amount")), currency=request.form.get("currency","CDF"),
                client_id=int(request.form["client_id"]) if request.form.get("client_id") else None,
                case_id=int(request.form["case_id"]) if request.form.get("case_id") else None,
                paid_at=date.fromisoformat(request.form["paid_at"]) if request.form.get("paid_at") else date.today(),
                notes=request.form.get("notes"))
            if t.amount <= 0: raise ValueError()
            db.session.add(t); db.session.commit(); flash("Opération comptable enregistrée.", "success")
            return redirect(url_for("finance"))
        except Exception:
            db.session.rollback(); flash("Montant ou informations invalides.", "danger")
    items = Transaction.query.order_by(Transaction.paid_at.desc()).all()
    return render_template("finance.html", items=items, clients=Client.query.all(), cases=Case.query.all())

@app.route("/staff", methods=["GET", "POST"])
@roles_required("Administrateur")
def staff():
    if request.method == "POST":
        action = request.form.get("action", "create")
        if action == "toggle":
            u = db.get_or_404(User, int(request.form.get("user_id")))
            if u.id != current_user().id:
                u.active = not u.active; db.session.commit()
            return redirect(url_for("staff"))
        try:
            if User.query.filter_by(email=request.form.get("email","").lower()).first():
                raise ValueError()
            selected_role = request.form.get("role")
            selected_client = request.form.get("client_id")
            if selected_role == "Client" and not selected_client:
                raise ValueError()
            u = User(name=request.form.get("name","").strip(), email=request.form.get("email","").strip().lower(),
                     role=selected_role, client_id=int(selected_client) if selected_client else None)
            u.set_password(request.form.get("password",""))
            if len(request.form.get("password","")) < 10: raise ValueError()
            db.session.add(u); db.session.commit(); flash("Compte utilisateur créé.", "success")
            return redirect(url_for("staff"))
        except Exception:
            db.session.rollback(); flash("Création impossible : e-mail déjà utilisé ou mot de passe trop court (10 caractères minimum).", "danger")
    return render_template("staff.html", items=User.query.order_by(User.id).all(), roles=ROLES, clients=Client.query.order_by(Client.name).all())

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    u = current_user()
    if request.method == "POST":
        pw = request.form.get("password","")
        if len(pw) >= 10:
            u.set_password(pw); db.session.commit(); flash("Mot de passe modifié.", "success")
        else: flash("Le nouveau mot de passe doit contenir au moins 10 caractères.", "danger")
        return redirect(url_for("profile"))
    return render_template("profile.html")

@app.route("/portal")
@roles_required("Client")
def client_portal():
    u = current_user()
    client = db.session.get(Client, u.client_id) if u.client_id else None
    if not client: abort(403)
    client_cases = Case.query.filter_by(client_id=client.id).all()
    case_ids = [c.id for c in client_cases]
    hearings = Hearing.query.filter(Hearing.case_id.in_(case_ids)).order_by(Hearing.hearing_date).all() if case_ids else []
    docs = Document.query.filter((Document.client_id == client.id) | (Document.case_id.in_(case_ids))).all() if case_ids else Document.query.filter_by(client_id=client.id).all()
    return render_template("portal.html", client=client, cases=client_cases, hearings=hearings, documents=docs)

@app.errorhandler(403)
def forbidden(e):
    return render_template("error.html", code=403, message="Vous n'avez pas l'autorisation d'accéder à cette page."), 403

@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, message="La page demandée est introuvable."), 404

def initialize():
    with app.app_context():
        db.create_all()
        admin_email = os.getenv("ADMIN_EMAIL", "admin@kihanda.local").lower()
        admin_password = os.getenv("ADMIN_PASSWORD")
        if not User.query.filter_by(email=admin_email).first():
            admin = User(name="Administrateur principal", email=admin_email, role="Administrateur")
            admin.set_password(admin_password or "ChangeMe-2026!")
            db.session.add(admin); db.session.commit()

initialize()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=False)
