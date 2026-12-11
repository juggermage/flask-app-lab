"""CLI-команда `flask seed-lab8`: тестові дані для лабораторної 8 (п. 13)."""

import click

from app import db
from app.posts.models import Post, Tag
from app.users.models import User


def register_commands(app):
    @app.cli.command("seed-lab8")
    def seed_lab8():
        """Додає 2 авторів, 3 теги і 5 постів (ідемпотентно: якщо автори вже є — нічого не робить)."""
        if db.session.scalar(db.select(User).where(User.username == "user1")):
            click.echo("Тестові дані вже є — пропускаю.")
            return

        users = []
        for name in ("user1", "user2"):
            u = User(username=name, email=f"{name}@ex.com")
            u.set_password("12345")
            users.append(u)
        tech, art, science = (Tag(name=n) for n in ("Tech", "Art", "Science"))
        db.session.add_all([*users, tech, art, science])

        # (заголовок, автор, теги): один пост має кілька тегів, а тег Tech — у кількох постах
        rows = [
            ("Art of pop culture", users[0], [tech, art, science]),
            ("Python tips", users[0], [tech]),
            ("Museum notes", users[1], [art]),
            ("Space news", users[1], [science, tech]),
            ("Weekend reading", users[0], [art, science]),
        ]
        for title, author, tags in rows:
            db.session.add(Post(title=title, content=f"Content of {title}", category="tech",
                                user=author, tags=tags))
        db.session.commit()
        click.echo("Створено: 2 авторів, 3 теги, 5 постів.")

    @app.cli.command("create-admin")
    @click.option("--username", prompt=True)
    @click.option("--email", prompt=True)
    @click.password_option()
    def create_admin(username, email, password):
        """Створити адміністратора без пароля в коді."""
        if len(password) < 8 or len(password.encode()) > 72:
            raise click.ClickException("Пароль: від 8 символів до 72 байтів.")
        user = db.session.scalar(db.select(User).where(User.username==username))
        if user:
            raise click.ClickException("Користувач уже існує; оберіть інше ім’я.")
        if db.session.scalar(db.select(User).where(User.email==email)):
            raise click.ClickException("Email уже використовується.")
        user=User(username=username,email=email,is_admin=True)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo("Адміністратора створено.")

    @app.cli.command("seed-social")
    def seed_social():
        """Необов'язкові демонстраційні пости та користувачі."""
        if db.session.scalar(db.select(User).where(User.username=="demo_olena")):
            click.echo("Демонстраційні дані вже є.")
            return
        people=[]
        for name,display,bio in [("demo_olena","Олена","Вивчаю веброзробку та фотографую."),("demo_max","Максим","Python, Flask і подорожі."),("demo_ira","Ірина","Люблю книжки та дизайн.")]:
            u=User(username=name,email=name+"@example.com",display_name=display,bio=bio,email_notifications=False)
            u.set_password("DemoPass123!")
            people.append(u)
        db.session.add_all(people)
        for i,(title,body) in enumerate([
            ("Мій перший Flask-проєкт","<p>Сьогодні запустила свій <strong>перший вебзастосунок</strong>!</p>"),
            ("Що читаєте цього тижня?","<p>Шукаю цікаві рекомендації книжок.</p>"),
            ("Маленькі кроки — великі результати","<p>Навчаюся програмуванню щодня.</p>"),
            ("Поради для Python","<ul><li>Пишіть тести</li><li>Читайте документацію</li></ul>"),
            ("Прогулянка містом","<p>Чудовий день для нових фотографій.</p>"),
            ("Вітаю у Pulse!","<p>Діліться думками та знаходьте однодумців.</p>")
        ]):
            db.session.add(Post(title=title,content=body,category="tech" if i in (0,3) else "other",user=people[i%3]))
        db.session.commit()
        click.echo("Демо: demo_olena / demo_max / demo_ira; пароль DemoPass123!")
