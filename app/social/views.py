from flask import abort, redirect, render_template, request, url_for, current_app, send_from_directory, flash, jsonify
from flask_login import current_user, login_required
from app import db
from app.users.models import User
from app.posts.models import Post, Comment
from app.posts.views import feed_query
from . import social_bp
from .models import Follow, Notification
from .forms import ProfileForm
from .services import save_image, notify

@social_bp.route("/media/<filename>")
def media(filename):
    import re
    if not re.fullmatch(r"[0-9a-f]{32}\.jpg", filename): abort(404)
    return send_from_directory(current_app.config["SOCIAL_UPLOADS"],filename, mimetype="image/jpeg")

@social_bp.route("/people/<int:id>")
def profile(id):
    user=db.get_or_404(User,id)
    following=current_user.is_authenticated and db.session.get(Follow,(current_user.id,id)) is not None
    followers=db.session.scalars(db.select(User).join(Follow,Follow.follower_id==User.id).where(Follow.followed_id==id, User.is_admin.is_(False)).order_by(User.username)).all()
    follows=db.session.scalars(db.select(User).join(Follow,Follow.followed_id==User.id).where(Follow.follower_id==id, User.is_admin.is_(False)).order_by(User.username)).all()
    if user.is_admin:
        followers, follows = [], []
    my_follows = set()
    if current_user.is_authenticated and not current_user.is_admin:
        my_follows = set(db.session.scalars(db.select(Follow.followed_id).where(Follow.follower_id==current_user.id)))
    pagination=db.paginate(feed_query().where(Post.user_id==id),per_page=5,error_out=False)
    return render_template("social/profile.html",user=user,following=following,followers=followers,follows=follows,pagination=pagination,my_follows=my_follows)

@social_bp.route("/settings",methods=["GET","POST"])
@login_required
def settings():
    form=ProfileForm(obj=current_user)
    if form.validate_on_submit():
        try: avatar=save_image(form.avatar.data)
        except ValueError as exc: form.avatar.errors.append(str(exc))
        else:
            for field in ("display_name","bio","location","email_notifications"):
                setattr(current_user,field,getattr(form,field).data)
            if avatar: current_user.avatar=avatar
            db.session.commit()
            return redirect(url_for("social.profile",id=current_user.id))
    return render_template("social/settings.html",form=form)

@social_bp.post("/people/<int:id>/follow")
@login_required
def follow(id):
    user=db.get_or_404(User,id)
    if id==current_user.id: abort(400)
    if user.is_admin or current_user.is_admin: abort(403)
    existing=db.session.get(Follow,(current_user.id,id))
    if existing: db.session.delete(existing)
    else: db.session.add(Follow(follower_id=current_user.id,followed_id=id))
    db.session.commit()
    if not existing: notify(user,current_user,f"{current_user.name} підписався(-лась) на вас.")
    if request.accept_mimetypes.best == "application/json":
        return jsonify(following=existing is None)
    return redirect(url_for("social.profile",id=id))

@social_bp.route("/search")
def search():
    q=request.args.get("q","").strip()[:150]
    kind=request.args.get("kind","posts")
    if kind=="users":
        stmt=db.select(User).where(User.is_admin.is_(False), User.username.contains(q,autoescape=True)|User.display_name.contains(q,autoescape=True)).order_by(User.username)
    else:
        stmt=feed_query().where(Post.title.contains(q,autoescape=True)|Post.content.contains(q,autoescape=True))
    pagination=db.paginate(stmt,per_page=5,error_out=False)
    return render_template("social/search.html",q=q,kind=kind,pagination=pagination)

@social_bp.route("/notifications")
@login_required
def notifications():
    pagination=db.paginate(db.select(Notification).where(Notification.user_id==current_user.id).order_by(Notification.created.desc()),per_page=15,error_out=False)
    return render_template("social/notifications.html",pagination=pagination)

@social_bp.post("/notifications/read")
@login_required
def read_notifications():
    db.session.execute(db.update(Notification).where(Notification.user_id==current_user.id).values(read=True))
    db.session.commit()
    return redirect(url_for("social.notifications"))

@social_bp.route("/admin")
@login_required
def admin():
    if not current_user.is_admin: abort(403)
    return render_template("social/admin.html",users=db.session.scalars(db.select(User).order_by(User.id)).all(),posts=db.session.scalars(db.select(Post)).all(),comments=db.session.scalars(db.select(Comment)).all())

@social_bp.post("/admin/users/<int:id>/delete")
@login_required
def delete_user(id):
    if not current_user.is_admin: abort(403)
    user=db.get_or_404(User,id)
    if user.is_admin: abort(400)
    # Explicit cleanup supports legacy SQLite databases too.
    from app.posts.models import Like, Bookmark
    for model in (Comment,Like,Bookmark,Notification):
        db.session.execute(db.delete(model).where(model.user_id==id))
    db.session.execute(db.delete(Follow).where((Follow.follower_id==id)|(Follow.followed_id==id)))
    db.session.delete(user)
    db.session.commit()
    return redirect(url_for("social.admin"))
