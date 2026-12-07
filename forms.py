"""
Validated forms (continued from Laboratory Activity 10).

Kept from Activity 10: RegisterForm and LoginForm with InputRequired, Email
and Length validators. New: password confirmation, an email length limit,
and two small forms (Sign Out, Run Analysis) that exist only to carry the
CSRF token for POST actions.
"""
from flask_wtf import FlaskForm
from wtforms import PasswordField, SubmitField, StringField
from wtforms.validators import Email, EqualTo, InputRequired, Length


class RegisterForm(FlaskForm):
    email = StringField("Email", validators=[
        InputRequired(message="Please enter your email."),
        Email(message="Please enter a valid email address."),
        Length(max=150)])
    password = PasswordField("Password", validators=[
        InputRequired(message="Please enter a password."),
        Length(min=8, message="Password must be at least 8 characters.")])
    confirm_password = PasswordField("Confirm Password", validators=[
        InputRequired(message="Please confirm your password."),
        EqualTo("password", message="Passwords do not match.")])
    submit = SubmitField("Create Account")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[
        InputRequired(message="Please enter your email."),
        Email(message="Please enter a valid email address.")])
    password = PasswordField("Password", validators=[
        InputRequired(message="Please enter your password.")])
    submit = SubmitField("Sign In")


class LogoutForm(FlaskForm):
    """Logout changes state, so it is a POST with a CSRF token (not a GET link)."""
    submit = SubmitField("Sign Out")


class RunAnalysisForm(FlaskForm):
    submit = SubmitField("Run Analysis")
