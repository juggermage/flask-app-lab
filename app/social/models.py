from app import db
from app.posts.models import utcnow
class Follow(db.Model):
    follower_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    followed_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    __table_args__ = (db.CheckConstraint("follower_id != followed_id", name="no_self_follow"),)

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    text = db.Column(db.String(300), nullable=False)
    created = db.Column(db.DateTime, default=utcnow, nullable=False)
    read = db.Column(db.Boolean, default=False, nullable=False)
