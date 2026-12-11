from flask import abort, flash, redirect, render_template, request, url_for, jsonify
from flask_login import current_user, login_required
from sqlalchemy.orm import joinedload, selectinload
from app import db
from app.social.models import Follow
from app.social.services import clean_html, save_image, notify
from . import post_bp
from .forms import CATEGORY_LABELS, PostForm, CommentForm
from .models import Post, Tag, Comment, Like, Bookmark

@post_bp.app_template_filter("post_category")
def post_category(key):
    return CATEGORY_LABELS.get(key,key)

def can_manage(user_id):
    return current_user.is_authenticated and (current_user.is_admin or current_user.id == user_id)

@post_bp.app_template_global()
def can_edit(user_id):
    return can_manage(user_id)

@post_bp.app_template_filter("safe_content")
def safe_content(value):
    from markupsafe import Markup
    return Markup(clean_html(value or ""))

def get_post(id):
    post = db.get_or_404(Post,id)
    if not post.is_active and not can_manage(post.user_id):
        abort(404)
    return post

def feed_query():
    return db.select(Post).where(Post.is_active.is_(True)).options(joinedload(Post.user),selectinload(Post.likes),selectinload(Post.comments),selectinload(Post.tags),selectinload(Post.bookmarks)).order_by(Post.posted.desc(),Post.id.desc())

@post_bp.route("")
def all_posts():
    mode = request.args.get("mode", "following" if current_user.is_authenticated else "all")
    stmt = feed_query()
    if mode == "following" and current_user.is_authenticated:
        stmt = stmt.where((Post.user_id == current_user.id) | Post.user_id.in_(db.select(Follow.followed_id).where(Follow.follower_id==current_user.id)))
    elif mode == "saved" and current_user.is_authenticated:
        stmt = stmt.where(Post.id.in_(db.select(Bookmark.post_id).where(Bookmark.user_id==current_user.id)))
    tag = request.args.get("tag","")
    if tag:
        stmt = stmt.where(Post.tags.any(Tag.name==tag))
    pagination = db.paginate(stmt, page=request.args.get("page",1,type=int),per_page=5,error_out=False)
    return render_template("posts.html", pagination=pagination, mode=mode, tag=tag)

@post_bp.route("/<int:id>")
def detail_post(id):
    return render_template("detail_post.html",post=get_post(id),form=CommentForm())

def save_post(form, post):
    post.title = form.title.data.strip()
    post.content = clean_html(form.content.data)
    if not bleach_text(post.content).strip():
        form.content.errors.append("Введіть текст публікації.")
        return False
    try:
        image = save_image(form.image.data)
    except ValueError as exc:
        form.image.errors.append(str(exc))
        return False
    if image or form.remove_image.data:
        post.image = image
    post.category = form.category.data
    names = list(dict.fromkeys(t.strip().lstrip("#").lower()[:50] for t in (form.hashtags.data or "").split(",") if t.strip().lstrip("#")))[:10]
    tags = []
    for name in names:
        tag = db.session.scalar(db.select(Tag).where(Tag.name==name))
        tags.append(tag or Tag(name=name))
    post.tags = tags
    db.session.add(post)
    db.session.commit()
    return True

def bleach_text(value):
    import bleach
    return bleach.clean(value,tags=[],strip=True).replace("&nbsp;"," ")

@post_bp.route("/create",methods=["GET","POST"])
@login_required
def add_post():
    form=PostForm()
    if form.validate_on_submit() and save_post(form,Post(user_id=current_user.id)):
        flash("Публікацію створено.","success")
        return redirect(url_for("posts.all_posts"))
    return render_template("add_post.html",form=form,post=None)

@post_bp.route("/<int:id>/update",methods=["GET","POST"])
@login_required
def update_post(id):
    post=get_post(id)
    if not can_manage(post.user_id): abort(403)
    form=PostForm(obj=post)
    if request.method=="GET": form.image.data=None; form.hashtags.data=", ".join(t.name for t in post.tags)
    if form.validate_on_submit():
        if save_post(form,post):
            return redirect(url_for("posts.detail_post",id=id))
        db.session.rollback()
    return render_template("add_post.html",form=form,post=post)

@post_bp.post("/<int:id>/delete")
@login_required
def delete_post(id):
    post=get_post(id)
    if not can_manage(post.user_id): abort(403)
    db.session.delete(post)
    db.session.commit()
    return redirect(url_for("posts.all_posts"))

@post_bp.post("/<int:id>/comments")
@login_required
def add_comment(id):
    post=get_post(id)
    form=CommentForm()
    if not form.validate_on_submit():
        return render_template("detail_post.html",post=post,form=form),400
    db.session.add(Comment(post_id=id,user_id=current_user.id,body=form.body.data.strip()))
    db.session.commit()
    notify(post.user,current_user,f"{current_user.name} прокоментував(ла) «{post.title}».")
    return redirect(url_for("posts.detail_post",id=id))

@post_bp.route("/comments/<int:id>/edit",methods=["GET","POST"])
@login_required
def edit_comment(id):
    comment=db.get_or_404(Comment,id)
    get_post(comment.post_id)
    if not can_manage(comment.user_id): abort(403)
    form=CommentForm(obj=comment)
    if form.validate_on_submit():
        comment.body=form.body.data.strip()
        db.session.commit()
        return redirect(url_for("posts.detail_post",id=comment.post_id))
    return render_template("edit_comment.html",form=form,comment=comment)

@post_bp.post("/comments/<int:id>/delete")
@login_required
def delete_comment(id):
    comment=db.get_or_404(Comment,id)
    if not can_manage(comment.user_id): abort(403)
    post_id=comment.post_id
    db.session.delete(comment)
    db.session.commit()
    return redirect(url_for("posts.detail_post",id=post_id))

@post_bp.route("/<int:id>/like",methods=["POST","DELETE"])
@login_required
def like(id):
    post=get_post(id)
    existing=db.session.get(Like,(id,current_user.id))
    desired=request.method=="POST"
    if existing and not desired: db.session.delete(existing)
    elif not existing and desired: db.session.add(Like(post_id=id,user_id=current_user.id))
    db.session.commit()
    if desired and not existing: notify(post.user,current_user,f"{current_user.name} вподобав(ла) «{post.title}».")
    return jsonify(liked=desired,count=db.session.scalar(db.select(db.func.count()).select_from(Like).where(Like.post_id==id)))

@post_bp.post("/<int:id>/bookmark")
@login_required
def bookmark(id):
    get_post(id)
    existing=db.session.get(Bookmark,(id,current_user.id))
    if existing: db.session.delete(existing)
    else: db.session.add(Bookmark(post_id=id,user_id=current_user.id))
    db.session.commit()
    if request.accept_mimetypes.best == "application/json":
        return jsonify(saved=existing is None)
    # Без JavaScript повертаємося на ту саму локальну сторінку.
    from urllib.parse import urlsplit
    target = request.form.get("return_to", "")
    try:
        parts = urlsplit(target)
    except ValueError:
        parts = None
    if parts and target.startswith("/") and not target.startswith("//") and not parts.netloc and not parts.scheme and "\\" not in target and not any(ord(c) < 32 for c in target):
        return redirect(target)
    return redirect(url_for("posts.all_posts"))
