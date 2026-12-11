from flask_login import login_user, logout_user, current_user, login_required
from sqlalchemy.exc import IntegrityError
from app import db
from .models import User
from .forms import RegistrationForm, LoginForm, LogoutForm

from flask import (
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from . import user_bp

@user_bp.app_context_processor
def logout_form_context():
    return {"logout_form": LogoutForm()}


# login / profile / logout
@user_bp.route("/hi/<string:name>")  # /users/hi/ivan?age=45
def greetings(name):
    name = name.upper()
    age = request.args.get("age", None, int)

    return render_template("hi.html", name=name, age=age)


@user_bp.route("/admin")
def admin():
    """Приклад редіректу: перенаправляє на greetings для administrator."""
    return redirect(url_for("social.admin"))


@user_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("users.account"))
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(username=form.username.data, email=form.email.data)
        user.set_password(form.password.data)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Користувач з таким іменем або email вже існує.", "danger")
        else:
            flash("Реєстрація успішна! Тепер увійдіть у систему.", "success")
            return redirect(url_for("users.login"))
    return render_template("register.html", form=form, title="Реєстрація")


@user_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("users.account"))
    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.scalar(db.select(User).where(User.username == form.username.data))
        if user and user.check_password(form.password.data):
            if not user.password.startswith(("$2a$", "$2b$", "$2y$")):
                user.set_password(form.password.data)
                db.session.commit()
            login_user(user, remember=form.remember.data)
            flash(f"Ви успішно увійшли як {user.username}!", "success")
            return redirect(url_for("posts.all_posts"))
        flash("Неправильне ім’я користувача або пароль.", "danger")
    return render_template("login.html", form=form, title="Вхід")


@user_bp.route("/account")
@login_required
def account():
    return redirect(url_for("social.profile", id=current_user.id))

@user_bp.route("/profile")
@login_required
def profile():
    return account()


@user_bp.route("/list")
@login_required
def users_list():
    return redirect(url_for("social.search", kind="users"))


@user_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    if not LogoutForm().validate_on_submit():
        from flask import abort
        abort(400)
    logout_user()
    session.pop("user", None)
    flash("Ви вийшли з системи.", "info")
    return redirect(url_for("users.login"))


