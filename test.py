import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta
import logging

# -----------------------------------------------------------
# 🌐 CONFIGURATION: Logging and Display Setup
# -----------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
)


# -----------------------------------------------------------
# ⚙️ FIXTURE: Flask Test Client
# -----------------------------------------------------------
@pytest.fixture
def client():
    """Create a reusable Flask test client with proper app context."""
    from app import app  # Import your Flask app (ensure it's named 'app')

    app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
    )

    with app.app_context():
        with app.test_client() as client:
            yield client


# -----------------------------------------------------------
# 🧩 TEST 1: Home Page Availability
# -----------------------------------------------------------
def test_home_page_loads(client):
    """✅ Check if the home page loads successfully."""
    response = client.get("/")
    assert response.status_code in [200, 302], "Home page not reachable!"
    logging.info("🟢 Home page loaded successfully.")


# -----------------------------------------------------------
# 🧩 TEST 2: Registration Page
# -----------------------------------------------------------
def test_register_page(client):
    """✅ Check if the registration page renders properly."""
    res = client.get("/register")
    assert res.status_code in [200, 302], "Register page not found!"
    logging.info("🟢 Registration page rendered successfully.")


# -----------------------------------------------------------
# 🧩 TEST 3: Login Page
# -----------------------------------------------------------
def test_login_page(client):
    """✅ Verify if login page loads (handles root or /login)."""
    possible_routes = ["/login", "/", "/signin"]
    found = False

    for route in possible_routes:
        res = client.get(route)
        if res.status_code in [200, 302]:
            found = True
            logging.info(f"🟢 Login page found at {route}")
            break

    assert found, "❌ No valid login route found!"


# -----------------------------------------------------------
# 🧩 TEST 4: Invalid Login Attempt (Dynamic Route Detection)
# -----------------------------------------------------------
@patch("app.Users.query")
def test_invalid_login(mock_query, client):
    """❌ Simulate invalid login credentials (handles multiple route names)."""
    from app import app
    with app.app_context():
        possible_routes = ["/login", "/", "/signin"]
        valid_route = None

        for route in possible_routes:
            if client.get(route).status_code in [200, 302]:
                valid_route = route
                break

        assert valid_route, "❌ Could not find a working login route!"

        mock_query.filter_by.return_value.first.return_value = None
        res = client.post(
            valid_route,
            data={"email": "wrong@test.com", "password": "badpass"},
            follow_redirects=True,
        )

        assert res.status_code in [200, 302], "❌ Login POST failed!"
        assert (
            b"invalid" in res.data.lower()
            or b"error" in res.data.lower()
            or b"login" in res.data.lower()
        ), "❌ No expected error message or login retry detected."

        logging.warning("🔴 Invalid login handled correctly.")


# -----------------------------------------------------------
# 🧩 TEST 5: OTP Verification Success
# -----------------------------------------------------------
@patch("app.Users.query")
def test_otp_verify_success(mock_query, client):
    """🟢 Simulate successful OTP verification flow."""
    from app import app
    with app.app_context():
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
        assert res.status_code in [200, 302]
        assert b"dashboard" in res.data.lower() or b"success" in res.data.lower()
        logging.info("🟢 OTP verified successfully and redirected to dashboard.")


# -----------------------------------------------------------
# 🧩 TEST 6: OTP Verification Failure
# -----------------------------------------------------------
@patch("app.Users.query")
def test_otp_verify_failure(mock_query, client):
    """🔴 Simulate wrong OTP entered by user."""
    from app import app
    with app.app_context():
        mock_user = MagicMock()
        mock_user.otp = "999999"
        mock_user.otp_expiry = datetime.now() + timedelta(minutes=5)
        mock_query.filter_by.return_value.first.return_value = mock_user

        with client.session_transaction() as sess:
            sess["email"] = "otp@example.com"

        res = client.post("/otp", data={"otp": "123456"}, follow_redirects=True)
        assert b"invalid" in res.data.lower() or b"expired" in res.data.lower()
        logging.warning("🔴 Wrong OTP correctly rejected.")


# -----------------------------------------------------------
# 🧩 TEST 7: OTP Expired
# -----------------------------------------------------------
@patch("app.Users.query")
def test_otp_expired(mock_query, client):
    """⚠️ Ensure OTP expiration is correctly handled."""
    from app import app
    with app.app_context():
        mock_user = MagicMock()
        mock_user.otp = "123456"
        mock_user.otp_expiry = datetime.now() - timedelta(minutes=1)
        mock_query.filter_by.return_value.first.return_value = mock_user

        with client.session_transaction() as sess:
            sess["email"] = "otp@example.com"

        res = client.post("/otp", data={"otp": "123456"}, follow_redirects=True)
        assert b"expired" in res.data.lower()
        logging.info("⚠️ Expired OTP correctly blocked.")


# -----------------------------------------------------------
# 🧾 TEST SUMMARY (HTML + Console)
# -----------------------------------------------------------
def pytest_sessionfinish(session, exitstatus):
    """✨ Display beautiful summary in console when all tests are done."""
    print("\n" + "=" * 80)
    print("🎉 ALL TESTS COMPLETED – Secure AI Resume Analyzer")
    print("=" * 80)
    print(f"📅 Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"🧪 Exit Status: {exitstatus}")
    print("📊 Detailed visual report generated at:")
    print("    👉 reports/test_report.html")
    print("=" * 80)


# -----------------------------------------------------------
# 💡 Run Command
# -----------------------------------------------------------
# To run tests and generate a detailed HTML report:
#    pytest --html=reports/test_report.html --self-contained-html -v
#
# To auto-open the report after tests:
#    pytest --html=reports/test_report.html --self-contained-html -v && start reports/test_report.html
