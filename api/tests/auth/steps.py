class RegisterRequestBuilder:
    def __init__(self):
        self._company_name = "Test Company"
        self._admin_email = "admin@test.com"
        self._admin_password = "SecurePassword123!"
        self._privacy_accepted = True
        # The SignupCodeService dependency is overridden in the test_client
        # fixture (see tests/conftest.py) so any non-empty string passes.
        self._signup_code = "test-signup-code"

    def with_company_name(self, company_name: str) -> "RegisterRequestBuilder":
        self._company_name = company_name
        return self

    def with_admin_email(self, admin_email: str) -> "RegisterRequestBuilder":
        self._admin_email = admin_email
        return self

    def with_admin_password(self, admin_password: str) -> "RegisterRequestBuilder":
        self._admin_password = admin_password
        return self

    def with_privacy_accepted(self, privacy_accepted: bool) -> "RegisterRequestBuilder":
        self._privacy_accepted = privacy_accepted
        return self

    def with_signup_code(self, signup_code: str) -> "RegisterRequestBuilder":
        self._signup_code = signup_code
        return self

    def build(self) -> dict:
        return {
            "company_name": self._company_name,
            "admin_email": self._admin_email,
            "admin_password": self._admin_password,
            "privacy_accepted": self._privacy_accepted,
            "signup_code": self._signup_code,
        }


class CustomerRegisterRequestBuilder:
    def __init__(self):
        self._email = "customer@test.com"
        self._password = "SecurePassword123!"
        self._privacy_accepted = True

    def with_email(self, email: str) -> "CustomerRegisterRequestBuilder":
        self._email = email
        return self

    def with_password(self, password: str) -> "CustomerRegisterRequestBuilder":
        self._password = password
        return self

    def with_privacy_accepted(
        self, privacy_accepted: bool
    ) -> "CustomerRegisterRequestBuilder":
        self._privacy_accepted = privacy_accepted
        return self

    def build(self) -> dict:
        return {
            "email": self._email,
            "password": self._password,
            "privacy_accepted": self._privacy_accepted,
        }


class AnonymousAuthRequestBuilder:
    def __init__(self):
        self._enterprise_id = "test_enterprise_id"

    def with_enterprise_id(self, enterprise_id: str) -> "AnonymousAuthRequestBuilder":
        self._enterprise_id = enterprise_id
        return self

    def build(self) -> dict:
        return {"enterprise_id": self._enterprise_id}


class LoginRequestBuilder:
    def __init__(self):
        self._email = "user@test.com"
        self._password = "SecurePassword123!"

    def with_email(self, email: str) -> "LoginRequestBuilder":
        self._email = email
        return self

    def with_password(self, password: str) -> "LoginRequestBuilder":
        self._password = password
        return self

    def build(self) -> dict:
        return {
            "email": self._email,
            "password": self._password,
        }
