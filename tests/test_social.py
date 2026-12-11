import io
import pytest
from PIL import Image
from app import create_app, db
from app.users.models import User
from app.posts.models import Post, Comment, Like, Bookmark
from app.social.models import Follow, Notification

@pytest.fixture
def app(tmp_path):
    app=create_app("testing")
    app.config.update(SOCIAL_UPLOADS=str(tmp_path), MAIL_ENABLED=False)
    with app.app_context():
        db.create_all()
        for name in ("alice","bob","admin"):
            u=User(username=name,email=name+"@example.com",is_admin=name=="admin")
            u.set_password("password123")
            db.session.add(u)
        db.session.commit()
    yield app
    with app.app_context():
        db.drop_all()

def login(c,name):
    assert c.post("/users/login",data={"username":name,"password":"password123"}).status_code==302

def test_social_flow(app):
    a,b=app.test_client(),app.test_client()
    login(a,"alice")
    login(b,"bob")
    assert b.post("/people/1/follow").status_code==302
    assert a.post("/post/create",data={"title":"Hello world","content":"<b>Text</b><script>alert(1)</script>","category":"tech","hashtags":"python, flask"}).status_code==302
    assert b"Hello world" in b.get("/post").data
    assert b"<script>alert(1)</script>" not in b.get("/post/1").data
    assert b.post("/post/1/update",data={}).status_code==403
    assert b.post("/post/1/delete").status_code==403
    assert b.post("/post/1/comments",data={"body":"Fine!"}).status_code==302
    assert a.post("/post/comments/1/delete").status_code==403
    assert b.post("/post/comments/1/edit",data={"body":"Edited"}).status_code==302
    assert b.post("/post/1/like").json=={"liked":True,"count":1}
    assert b.post("/post/1/like").json["count"]==1
    assert b.delete("/post/1/like").json["count"]==0
    assert b.post("/post/1/bookmark").status_code==302
    assert b"Hello world" in b.get("/post?mode=saved").data
    assert b"Hello world" in b.get("/search?q=Hello").data
    assert b"alice" in b.get("/search?kind=users&q=alice").data
    assert a.get("/notifications").status_code==200
    assert a.post("/notifications/read").status_code==302
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Notification))==3
        assert not db.session.scalar(db.select(Notification).where(Notification.read==False))
    assert b.post("/post/comments/1/delete").status_code==302
    assert a.post("/post/1/update",data={"title":"Updated","content":"<i>new</i>","category":"other"}).status_code==302
    assert a.post("/post/1/delete").status_code==302

def test_profile_upload_admin(app):
    c=app.test_client()
    assert c.get("/post/create").status_code==302
    login(c,"alice")
    assert c.get("/admin").status_code==403
    im=io.BytesIO()
    Image.new("RGB",(50,50),"red").save(im,"PNG")
    im.seek(0)
    assert c.post("/settings",data={"display_name":"Alice Test","bio":"Bio","location":"Kyiv","avatar":(im,"avatar.png")}).status_code==302
    assert b"Alice Test" in c.get("/people/1").data
    assert c.post("/post/create",data={"title":"Bad image","content":"text","category":"tech","image":(io.BytesIO(b"not image"),"fake.png")}).status_code==200
    im=io.BytesIO()
    Image.new("RGB",(50,50)).save(im,"PNG")
    im.seek(0)
    assert c.post("/post/create",data={"title":"Photo","content":"text","category":"tech","image":(im,"photo.png")}).status_code==302
    with app.app_context():
        p=db.session.get(Post,1)
        filename=p.image
    assert c.get("/media/"+filename).status_code==200
    assert c.get("/post/1/update").status_code==200
    admin=app.test_client()
    login(admin,"admin")
    assert admin.get("/admin").status_code==200
    assert admin.post("/admin/users/1/delete").status_code==302
    assert admin.get("/people/1").status_code==404

def test_pagination(app):
    c=app.test_client()
    login(c,"alice")
    for n in range(7):
        assert c.post("/post/create",data={"title":f"Post {n}","content":"text","category":"tech"}).status_code==302
    assert b"Post 0" not in c.get("/post").data
    assert b"Post 0" in c.get("/post?page=2").data
    assert b"Post 0" in c.get("/search?q=Post&page=2").data

def test_email_notification(app,monkeypatch):
    from app.social import services
    messages=[]
    monkeypatch.setattr(services.mail,"send",lambda message: messages.append(message))
    app.config["MAIL_ENABLED"]=True
    c=app.test_client()
    login(c,"bob")
    assert c.post("/people/1/follow").status_code==302
    assert len(messages)==1 and messages[0].recipients==["alice@example.com"]
    assert c.post("/people/1/follow").status_code==302
    assert len(messages)==1

def test_csrf(app):
    c=app.test_client()
    login(c,"alice")
    app.config["WTF_CSRF_ENABLED"]=True
    assert c.post("/post/create",data={"title":"No","content":"text","category":"tech"}).status_code==400

def test_admin_hidden_and_not_followable(app):
    alice=app.test_client()
    login(alice,"alice")
    assert b'href="/people/3"' not in alice.get("/search?kind=users").data
    assert b'href="/people/3"' not in alice.get("/search?kind=users&q=admin").data
    assert b'action="/people/3/follow"' not in alice.get("/people/3").data
    assert alice.post("/people/3/follow").status_code==403
    admin=app.test_client()
    login(admin,"admin")
    assert admin.post("/people/1/follow").status_code==403
    assert admin.get("/admin").status_code==200
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Follow))==0

def test_bookmark_ajax_and_safe_return(app):
    c=app.test_client()
    login(c,"alice")
    c.post("/post/create",data={"title":"Bookmark test","content":"text","category":"tech"})
    headers={"Accept":"application/json"}
    assert c.post("/post/1/bookmark",headers=headers).json=={"saved":True}
    assert b"Bookmark test" in c.get("/post?mode=saved").data
    assert c.post("/post/1/bookmark",headers=headers).json=={"saved":False}
    assert b"Bookmark test" not in c.get("/post?mode=saved").data
    response=c.post("/post/1/bookmark",data={"return_to":"/search?q=Bookmark"})
    assert response.location=="/search?q=Bookmark"
    assert c.post("/post/1/bookmark",data={"return_to":"//example.com"}).location=="/post"

def test_connection_dialog_and_follow_controls(app):
    a,b=app.test_client(),app.test_client()
    login(a,"alice")
    login(b,"bob")
    assert b.post("/people/1/follow",headers={"Accept":"application/json"}).json=={"following":True}
    html=a.get("/people/1").data
    assert b'id="connections-dialog"' in html
    assert b'data-open-connections="followers"' in html
    assert b'data-open-connections="following"' in html
    assert b'@bob' in html
    assert b'action="/people/2/follow"' in html
    assert a.post("/people/2/follow").status_code==302
    assert a.post("/people/2/follow",headers={"Accept":"application/json"}).json=={"following":False}
