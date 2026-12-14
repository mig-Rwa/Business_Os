import os
import subprocess
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class RuntimeEnvironmentTests(unittest.TestCase):
    def _import_settings(self, overrides=None):
        env = os.environ.copy()
        for key in (
            'APP_ENV',
            'DB_ENGINE',
            'DJANGO_ALLOWED_HOSTS',
            'DB_NAME',
            'DB_USER',
            'DB_PASSWORD',
            'DB_HOST',
            'DB_PORT',
        ):
            env.pop(key, None)
        env['DJANGO_SECRET_KEY'] = 'unit-test-only'
        if overrides:
            env.update(overrides)
        return subprocess.run(
            [sys.executable, '-c', 'import config.settings'],
            cwd=PROJECT_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_missing_app_environment_fails_closed(self):
        result = self._import_settings()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn('APP_ENV must be explicitly set', result.stderr)

    def test_unknown_app_environment_fails_closed(self):
        result = self._import_settings({'APP_ENV': 'prod'})

        self.assertNotEqual(result.returncode, 0)
        self.assertIn('APP_ENV must be local, test, or production', result.stderr)

    def test_production_refuses_sqlite(self):
        result = self._import_settings(
            {
                'APP_ENV': 'production',
                'DJANGO_ALLOWED_HOSTS': 'example.rw',
                'DB_ENGINE': 'sqlite',
            }
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Production requires PostgreSQL', result.stderr)


if __name__ == '__main__':
    unittest.main()
