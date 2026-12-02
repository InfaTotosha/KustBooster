"""Клиент входа: общается с сервером, токен хранится в хранилище паролей Windows."""
from urllib.parse import urlparse

try:
    import requests
except Exception:
    requests = None
try:
    import keyring
except Exception:
    keyring = None

REQUIRE_LOGIN = False  # False = просто exe без входа и аккаунтов (по умолчанию)
SERVICE = "KustBooster"


class AuthError(Exception):
    """Текст исключения = код ошибки сервера (например invalid_credentials)."""


class Auth:
    def __init__(self, url):
        self.url = url.rstrip("/")
        self.token = None
        self.user = None

    def _req(self, method, path, **body):
        if requests is None:
            raise AuthError("network")
        host = urlparse(self.url)
        if host.scheme != "https" and host.hostname not in ("127.0.0.1", "localhost"):
            raise AuthError("insecure_server")
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        try:
            r = requests.request(method, self.url + path, json=body or None, headers=headers, timeout=10)
        except requests.RequestException:
            raise AuthError("network")
        try:
            data = r.json()
        except ValueError:
            data = {}
        if r.status_code >= 400:
            code = data.get("detail") if isinstance(data, dict) else None
            raise AuthError(code if isinstance(code, str) else "unknown")
        return data

    def _store(self, token):
        self.token = token
        if keyring:
            try:
                if token:
                    keyring.set_password(SERVICE, "token", token)
                else:
                    keyring.delete_password(SERVICE, "token")
            except Exception:
                pass

    # --- сессия ---
    def restore(self):
        if keyring:
            try:
                self.token = keyring.get_password(SERVICE, "token")
            except Exception:
                self.token = None
        if not self.token:
            return None
        try:
            return self.me()
        except AuthError as e:
            if str(e) == "unauthorized":
                self._store(None)
            return None

    def me(self):
        self.user = self._req("GET", "/me")
        return self.user

    def login(self, email, password):
        r = self._req("POST", "/login", email=email, password=password)
        self._store(r["token"])
        self.user = r["user"]
        return self.user

    def logout(self):
        try:
            self._req("POST", "/logout")
        except AuthError:
            pass
        self._store(None)
        self.user = None

    # --- регистрация и коды ---
    def register(self, nick, email, password):
        return self._req("POST", "/register", nick=nick, email=email, password=password)

    def resend(self, email):
        return self._req("POST", "/resend", email=email)

    def verify(self, email, code):
        return self._req("POST", "/verify", email=email, code=code)

    def forgot(self, email):
        return self._req("POST", "/forgot", email=email)

    def reset(self, email, code, new_password):
        return self._req("POST", "/reset", email=email, code=code, new_password=new_password)

    # --- профиль ---
    def change_password(self, current, new):
        return self._req("POST", "/change-password", current_password=current, new_password=new)

    def change_email(self, password, new_email):
        return self._req("POST", "/change-email", password=password, new_email=new_email)

    def confirm_email(self, code):
        r = self._req("POST", "/confirm-email", code=code)
        return self.me() or r

    def delete(self, password):
        self._req("POST", "/delete-account", password=password)
        self._store(None)
        self.user = None
