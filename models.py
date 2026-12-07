"""
Database models (continued from Laboratory Activity 10).

Kept from Activity 10: the SQLAlchemy `db` object and the `User` account model
with a unique email and a hashed password. The Activity 10 `Student` model is
no longer needed: research data stays in CSV/JSON files, while user accounts
persist in the SQLite database (instance/app.db).
"""
from datetime import datetime, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(256), nullable=False)  # stores the HASH, never the plain password
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return f"<User {self.email}>"
