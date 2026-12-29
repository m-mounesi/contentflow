"""Database-free configuration checks using only synthetic environment values."""

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = ("config.settings.local", "config.settings.production")


class SettingsTests(unittest.TestCase):
    def probe(self, code, *, module=MODULES[0], values=None, dotenv_text=None):
        # Do not inherit credentials, Django selection, or dotenv configuration.
        environment = {
            "PATH": os.defpath,
            "PYTHONDONTWRITEBYTECODE": "1",
            "SECRET_KEY": "synthetic-test-secret-only-" * 4,
            "ALLOWED_HOSTS": "localhost, testserver",
        }
        if module is not None:
            environment["DJANGO_SETTINGS_MODULE"] = module
        for key, value in (values or {}).items():
            if value is None:
                environment.pop(key, None)
            else:
                environment[key] = value
        with tempfile.TemporaryDirectory(prefix="contentflow-settings-", dir="/tmp") as temp:
            fixture = Path(temp) / "synthetic.env"
            if dotenv_text is not None:
                fixture.write_text(dotenv_text)
            preamble = textwrap.dedent(f"""\
                import os
                import runpy
                from pathlib import Path
                from unittest.mock import patch
                import dotenv
                from django.db.backends.base.base import BaseDatabaseWrapper

                ROOT = Path({str(ROOT)!r})
                original_load_dotenv = dotenv.load_dotenv
                def isolated_load_dotenv(path):
                    assert path == ROOT / '.env'
                    if {dotenv_text is not None!r}:
                        return original_load_dotenv({str(fixture)!r})
                    return False

                patch('dotenv.load_dotenv', side_effect=isolated_load_dotenv).start()
                patch.object(BaseDatabaseWrapper, 'ensure_connection',
                             side_effect=AssertionError('Database access forbidden')).start()
                from django.conf import settings
            """)
            result = subprocess.run(
                [sys.executable, "-B", "-c", preamble + textwrap.dedent(code)],
                cwd=ROOT, env=environment, capture_output=True, text=True, timeout=30, check=False,
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_local_debug_parser_and_no_production_https(self):
        for value in (None, "true", "TRUE", "1", "Yes", "false", "0", "", " true ", "other"):
            expected = value is None or value.lower() in ("true", "1", "yes")
            with self.subTest(value=value):
                self.probe(f"""
                    assert settings.DEBUG is {expected!r}
                    assert settings.SECURE_SSL_REDIRECT is False
                    assert settings.SECURE_HSTS_SECONDS == 0
                    assert settings.SESSION_COOKIE_SECURE is False
                    assert settings.CSRF_COOKIE_SECURE is False
                """, values={"DEBUG": value})

    def test_production_ignores_debug_override(self):
        for value in (None, "True", "1", "yes", "False"):
            with self.subTest(value=value):
                self.probe("""
                    assert settings.DEBUG is False
                    assert settings.SECURE_SSL_REDIRECT is True
                    assert settings.SECURE_HSTS_SECONDS == 31536000
                    assert settings.SESSION_COOKIE_SECURE is True
                    assert settings.CSRF_COOKIE_SECURE is True
                """, module=MODULES[1], values={"DEBUG": value})

    def test_dotenv_fills_missing_values_but_process_values_win(self):
        for module in MODULES:
            with self.subTest(module=module):
                self.probe("""
                    assert settings.SECRET_KEY == 'synthetic-process-secret'
                    assert settings.ALLOWED_HOSTS == ['process.example']
                    assert settings.DATABASES['default']['NAME'] == 'fixture_database'
                    assert settings.DATABASES['default']['HOST'] == ''
                    assert settings.DEBUG is False
                """, module=module, values={
                    "SECRET_KEY": "synthetic-process-secret",
                    "ALLOWED_HOSTS": "process.example", "DB_HOST": "",
                }, dotenv_text=(
                    "SECRET_KEY=synthetic-fixture-secret\nALLOWED_HOSTS=fixture.example\n"
                    "DB_NAME=fixture_database\nDB_HOST=fixture-host\nDEBUG=False\n"
                ))

    def test_missing_and_empty_secret_fail(self):
        for module in MODULES:
            for value in (None, ""):
                with self.subTest(module=module, value=value):
                    self.probe("""
                        try:
                            settings.SECRET_KEY
                        except RuntimeError as error:
                            assert str(error) == 'SECRET_KEY must be set in the environment.'
                        else:
                            raise AssertionError('Missing secret accepted')
                    """, module=module, values={"SECRET_KEY": value})

    def test_allowed_hosts_parsing(self):
        for module in MODULES:
            self.probe("""
                assert settings.ALLOWED_HOSTS == ['one.example', 'two.example']
            """, module=module, values={"ALLOWED_HOSTS": " one.example, ,two.example,, "})
            self.probe("assert settings.ALLOWED_HOSTS == []", module=module,
                       values={"ALLOWED_HOSTS": None})

    def test_database_url_precedence_and_ssl_override(self):
        for module in MODULES:
            self.probe("""
                import dj_database_url
                expected = dj_database_url.parse(os.environ['DATABASE_URL'])
                expected.setdefault('OPTIONS', {})['sslmode'] = 'require'
                # Compare the declared settings, before Django adds connection defaults.
                import importlib
                configured = importlib.import_module(os.environ['DJANGO_SETTINGS_MODULE'])
                assert configured.DATABASES == {'default': expected}
                assert expected['NAME'] == 'url_database'
                assert expected['OPTIONS']['sslmode'] == 'require'
            """, module=module, values={
                "DATABASE_URL": "postgresql://fixture:synthetic@url-host:5544/url_database?sslmode=disable",
                "DB_NAME": "ignored", "DB_USER": "ignored", "DB_PASSWORD": "ignored",
                "DB_HOST": "ignored", "DB_PORT": "9999",
            })

    def test_database_fallback_defaults_empty_values_and_overrides(self):
        for module in MODULES:
            for url in (None, ""):
                for host, port in ((None, None), ("", ""), ("fixture-host", "5544")):
                    with self.subTest(module=module, url=url, host=host, port=port):
                        self.probe(f"""
                            import importlib
                            configured = importlib.import_module(os.environ['DJANGO_SETTINGS_MODULE'])
                            assert configured.DATABASES == {{'default': {{
                                'ENGINE': 'django.db.backends.postgresql',
                                'NAME': 'fixture_database', 'USER': 'fixture_user',
                                'PASSWORD': 'synthetic-password',
                                'HOST': {('127.0.0.1' if host is None else host)!r},
                                'PORT': {('5432' if port is None else port)!r},
                            }}}}
                        """, module=module, values={
                            "DATABASE_URL": url, "DB_NAME": "fixture_database",
                            "DB_USER": "fixture_user", "DB_PASSWORD": "synthetic-password",
                            "DB_HOST": host, "DB_PORT": port,
                        })
            self.probe("""
                assert settings.DATABASES['default']['NAME'] is None
                assert settings.DATABASES['default']['USER'] is None
                assert settings.DATABASES['default']['PASSWORD'] is None
            """, module=module)

    def test_non_postgresql_url_does_not_gain_ssl_options(self):
        for module in MODULES:
            self.probe("""
                assert settings.DATABASES['default']['ENGINE'] == 'django.db.backends.sqlite3'
                assert 'sslmode' not in settings.DATABASES['default'].get('OPTIONS', {})
            """, module=module, values={"DATABASE_URL": "sqlite:///:memory:"})

    def test_shared_settings_and_paths(self):
        for module in MODULES:
            self.probe("""
                assert settings.BASE_DIR == ROOT
                assert settings.ROOT_URLCONF == 'config.urls'
                assert settings.WSGI_APPLICATION == 'config.wsgi.application'
                assert settings.INSTALLED_APPS == [
                    'django.contrib.admin', 'django.contrib.auth',
                    'django.contrib.contenttypes', 'django.contrib.sessions',
                    'django.contrib.messages', 'django.contrib.staticfiles', 'content',
                ]
                assert settings.MIDDLEWARE == [
                    'django.middleware.security.SecurityMiddleware',
                    'django.contrib.sessions.middleware.SessionMiddleware',
                    'django.middleware.common.CommonMiddleware',
                    'django.middleware.csrf.CsrfViewMiddleware',
                    'django.contrib.auth.middleware.AuthenticationMiddleware',
                    'django.contrib.messages.middleware.MessageMiddleware',
                    'django.middleware.clickjacking.XFrameOptionsMiddleware',
                ]
                assert settings.TEMPLATES == [{
                    'BACKEND': 'django.template.backends.django.DjangoTemplates',
                    'DIRS': [ROOT / 'templates'], 'APP_DIRS': True,
                    'OPTIONS': {'context_processors': [
                        'django.template.context_processors.request',
                        'django.contrib.auth.context_processors.auth',
                        'django.contrib.messages.context_processors.messages',
                    ]},
                }]
                prefix = 'django.contrib.auth.password_validation.'
                assert settings.AUTH_PASSWORD_VALIDATORS == [
                    {'NAME': prefix + name} for name in (
                        'UserAttributeSimilarityValidator', 'MinimumLengthValidator',
                        'CommonPasswordValidator', 'NumericPasswordValidator',
                    )
                ]
                assert settings.LANGUAGE_CODE == 'en-us'
                assert settings.TIME_ZONE == 'UTC'
                assert settings.USE_I18N is True and settings.USE_TZ is True
                assert settings.STATIC_URL == '/static/'
                assert settings.MEDIA_URL == '/media/'
                assert settings.MEDIA_ROOT == ROOT / 'media'
                import importlib
                configured = importlib.import_module(os.environ['DJANGO_SETTINGS_MODULE'])
                assert configured.STATIC_URL == 'static/'
                for name in ('STATIC_ROOT', 'STATICFILES_DIRS', 'STORAGES'):
                    assert not hasattr(configured, name)
                dotenv.load_dotenv.assert_called_once_with(ROOT / '.env')
            """, module=module)

    def test_media_root_overrides(self):
        for module in MODULES:
            for value in (None, "", "relative-media", "/tmp/synthetic-media"):
                with self.subTest(module=module, value=value):
                    expected = f"Path({value!r})" if value else "ROOT / 'media'"
                    self.probe(f"assert settings.MEDIA_ROOT == {expected}",
                               module=module, values={"MEDIA_ROOT": value})

    def test_runtime_entry_points_default_and_explicit_selection(self):
        for entry in ("manage.py", "config/wsgi.py", "config/asgi.py"):
            for module in (None, *MODULES):
                with self.subTest(entry=entry, module=module):
                    self.probe(f"""
                        import sys
                        sys.argv = ['manage.py', 'check']
                        result = runpy.run_path(str(ROOT / {entry!r}), run_name='__main__')
                        assert settings.SETTINGS_MODULE == {(module or MODULES[0])!r}
                        if {entry != 'manage.py'!r}:
                            assert callable(result['application'])
                    """, module=module, dotenv_text="DJANGO_SETTINGS_MODULE=config.settings.production\n")

    def test_media_routes_follow_debug(self):
        for module, debug, serves_media in (
            (MODULES[0], "True", True), (MODULES[0], "False", False),
            (MODULES[1], "True", False),
        ):
            with self.subTest(module=module, debug=debug):
                self.probe(f"""
                    import django
                    django.setup()
                    from django.urls import Resolver404, resolve
                    from django.views.static import serve
                    try:
                        match = resolve('/media/synthetic.png')
                    except Resolver404:
                        assert {not serves_media!r}
                    else:
                        assert {serves_media!r}
                        assert match.func is serve
                """, module=module, values={"DEBUG": debug})


if __name__ == "__main__":
    unittest.main()
