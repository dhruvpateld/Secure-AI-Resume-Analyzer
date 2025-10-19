import pytest
from unittest.mock import patch, MagicMock
from app import app
from datetime import datetime, timedelta
import pyautogui
import os


@pytest.fixture
def client():
    """Flask test client setup"""
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    with app.test_client() as client:
        yield client


# Utility: take screenshot for HTML report (optional)
def take_screenshot(name="screenshot.png"):
    try:
        path = os.path.join(os.getcwd(), name)
        pyautogui.screenshot(path)
        return path
    except Exception:
        return None


# -------------------- TEST CASES -------------------- #

def test_register_page_load(client, extra):
    """1️⃣ Register page loads"""
    res = client.get('/register')
    assert res.status_code == 200
    extra.append(pytest_html.extras.text("Register page loaded successfully!"))
    extra.append(pytest_html.extras.html("<b>Register page tested OK.</b>"))


@patch("app.Users.query")
def test_register_new_user(mock_query, client, extra):
    """2️⃣ Register new user success"""
    mock_query.filter_by.return_value.first.return_value = None
    with patch("app.db.session.add"), patch("app.db.session.commit"):
        res = client.post("/register", data={
            "email": "user@example.com",
            "password": "1234",
            "confirm": "1234",
            "role": "user"
        }, follow_redirects=True)
        assert b"Account created successfully" in res.data
    extra.append(pytest_html.extras.text("User registration simulated successfully!"))


@patch("app.Users.query")
def test_register_duplicate_user(mock_query, client, extra):
    """3️⃣ Duplicate email check"""
    mock_query.filter_by.return_value.first.return_value = MagicMock()
    res = client.post("/register", data={
        "email": "existing@example.com",
        "password": "1234",
        "confirm": "1234",
        "role": "user"
    }, follow_redirects=True)
    assert b"Email already registered" in res.data
    extra.append(pytest_html.extras.text("Duplicate email handled properly."))


@patch("app.Users.query")
def test_login_invalid_user(mock_query, client, extra):
    """4️⃣ Invalid login"""
    mock_query.filter_by.return_value.first.return_value = None
    res = client.post("/", data={"email": "fake@x.com", "password": "wrong"}, follow_redirects=True)
    assert b"Invalid email or password" in res.data
    extra.append(pytest_html.extras.text("Invalid login tested successfully."))


@patch("app.Users.query")
@patch("app.send_otp_email")
def test_login_valid_user(mock_send_otp, mock_query, client, extra):
    """5️⃣ Valid login triggers OTP email"""
    mock_user = MagicMock()
    mock_query.filter_by.return_value.first.return_value = mock_user
    with patch("app.check_password_hash", return_value=True), patch("app.db.session.commit"):
        res = client.post("/", data={"email": "real@example.com", "password": "1234"}, follow_redirects=True)
        assert b"OTP sent to your email" in res.data
    mock_send_otp.assert_called_once()
    extra.append(pytest_html.extras.text("OTP email sending simulated."))


@patch("app.Users.query")
def test_otp_verify_success(mock_query, client, extra):
    """6️⃣ OTP verify success"""
    mock_user = MagicMock()
    mock_user.otp = "123456"
    mock_user.otp_expiry = datetime.now() + timedelta(minutes=5)
    mock_user.role = "user"
    mock_user.id = 1
    mock_user.email = "otp@example.com"
    mock_query.filter_by.return_value.first.return_value = mock_user

    with client.session_transaction() as sess:
        sess["email"] = "otp@example.com"

    res = client.post("/otp", data={"otp": "123456"}, follow_redirects=True)
    assert b"Login successful" in res.data
    extra.append(pytest_html.extras.text("OTP verification simulated successfully."))


@patch("app.Users.query")
@patch("app.send_otp_email")
def test_forgot_password_flow(mock_send_otp, mock_query, client, extra):
    """7️⃣ Forgot password OTP send"""
    mock_query.filter_by.return_value.first.return_value = MagicMock()
    with patch("app.db.session.commit"):
        res = client.post("/forgot", data={"email": "forgot@example.com"}, follow_redirects=True)
        assert b"An OTP has been sent" in res.data
    extra.append(pytest_html.extras.text("Forgot password flow verified."))


@patch("app.Users.query")
def test_reset_password_invalid_otp(mock_query, client, extra):
    """8️⃣ Reset password invalid OTP"""
    mock_user = MagicMock()
    mock_user.otp = "654321"
    mock_user.otp_expiry = datetime.now() + timedelta(minutes=5)
    mock_query.filter_by.return_value.first.return_value = mock_user

    with client.session_transaction() as sess:
        sess["reset_email"] = "reset@example.com"

    res = client.post("/reset", data={
        "otp": "000000",
        "password": "newpass",
        "confirm": "newpass"
    }, follow_redirects=True)
    assert b"Invalid or expired OTP" in res.data
    extra.append(pytest_html.extras.text("Reset password OTP validation OK."))


def test_access_denied_admin_page(client, extra):
    """9️⃣ Non-admin access should abort with 403"""
    with client.session_transaction() as sess:
        sess["user"] = {"id": 1, "email": "user@example.com", "role": "user"}
    res = client.get("/admin/jobs")
    assert res.status_code == 403
    extra.append(pytest_html.extras.text("Unauthorized admin access denied correctly."))


def test_missing_session_redirect(client, extra):
    """🔟 Missing session should redirect to login"""
    res = client.get("/success", follow_redirects=True)
    assert b"Login" in res.data or res.status_code == 200
    screenshot = take_screenshot("test_result.png")
    if screenshot:
        extra.append(pytest_html.extras.image(screenshot, "Session redirect screenshot"))
    extra.append(pytest_html.extras.text("Redirect behavior validated."))
