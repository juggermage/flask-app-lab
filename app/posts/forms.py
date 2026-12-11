from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, TextAreaField, SelectField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Length, Optional
CATEGORIES = [("news","Новини"),("publication","Публікації"),("tech","Технології"),("other","Інше")]
CATEGORY_LABELS = dict(CATEGORIES)
class PostForm(FlaskForm):
    title = StringField("Заголовок", validators=[DataRequired(), Length(min=2,max=150)])
    content = TextAreaField("Текст", validators=[DataRequired(), Length(max=20000)])
    category = SelectField("Категорія", choices=CATEGORIES)
    hashtags = StringField("Хештеги через кому", validators=[Optional(), Length(max=250)])
    image = FileField("Зображення", validators=[FileAllowed(["jpg","jpeg","png","webp"])])
    remove_image = BooleanField("Видалити зображення")
    submit = SubmitField("Зберегти")
class CommentForm(FlaskForm):
    body = TextAreaField("Коментар", validators=[DataRequired(), Length(max=2000)])
    submit = SubmitField("Опублікувати")
class DeleteForm(FlaskForm):
    pass
