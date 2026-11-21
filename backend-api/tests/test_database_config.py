import pytest
from app.config import normalize_database_url


@pytest.mark.parametrize('provider_url,driver_url', [
    ('postgres://localhost/retaincart', 'postgresql+psycopg://localhost/retaincart'),
    ('postgresql://localhost/retaincart?sslmode=require', 'postgresql+psycopg://localhost/retaincart?sslmode=require'),
    ('postgresql+psycopg://localhost/retaincart', 'postgresql+psycopg://localhost/retaincart'),
    ('sqlite:///./retaincart-demo.db', 'sqlite:///./retaincart-demo.db'),
])
def test_provider_database_url_uses_installed_driver(provider_url, driver_url):
    assert normalize_database_url(provider_url) == driver_url
