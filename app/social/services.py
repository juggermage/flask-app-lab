import os
import uuid
from flask import current_app
from flask_mail import Message
from PIL import Image, ImageOps
import bleach
from app import db, mail
from .models import Notification

def clean_html(value):
    return bleach.clean(value, tags=["p","br","b","strong","i","em","u","ul","ol","li","blockquote","h2","h3","a","div"], attributes={"a":["href","title"]}, protocols=["http","https","mailto"], strip=True)

def save_image(file):
    if not file or not file.filename:
        return None
    try:
        with Image.open(file.stream) as img:
            if img.format not in ("JPEG","PNG","WEBP") or img.width * img.height > 20_000_000:
                raise ValueError("Дозволено JPEG, PNG, WebP до 20 Мп.")
            img = ImageOps.exif_transpose(img)
            img.thumbnail((1600,1600))
            img = img.convert("RGB")
            name = uuid.uuid4().hex + ".jpg"
            folder = current_app.config["SOCIAL_UPLOADS"]
            os.makedirs(folder, exist_ok=True)
            img.save(os.path.join(folder,name), "JPEG", quality=85)
            return name
    except (OSError, Image.DecompressionBombError, ValueError) as exc:
        raise ValueError("Некоректне зображення (JPEG, PNG або WebP).") from exc

def notify(user, actor, text):
    if not user or user.id == actor.id:
        return
    db.session.add(Notification(user_id=user.id, text=text))
    db.session.commit()
    if user.email_notifications and current_app.config.get("MAIL_ENABLED"):
        try:
            mail.send(Message("Pulse — нова подія", recipients=[user.email], body=text))
        except Exception:
            current_app.logger.exception("Не вдалося надіслати email")
