import pytest


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "integration: requires a disposable PostgreSQL database and explicit test credentials",
    )
