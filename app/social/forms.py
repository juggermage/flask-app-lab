from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, TextAreaField, BooleanField, SubmitField
from wtforms.validators import Optional, Length
class ProfileForm(FlaskForm):
    display_name=StringField("Ім’я",validators=[Optional(),Length(max=80)])
    bio=TextAreaField("Про себе",validators=[Optional(),Length(max=500)])
    location=StringField("Місто",validators=[Optional(),Length(max=100)])
    avatar=FileField("Аватар",validators=[FileAllowed(["jpg","jpeg","png","webp"])])
    email_notifications=BooleanField("Email-сповіщення")
    submit=SubmitField("Зберегти")
