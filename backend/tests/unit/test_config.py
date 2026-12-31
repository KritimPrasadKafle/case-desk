"""Settings checks that stop an unsafe start."""

import pytest

from app.core.config import DEFAULT_JWT_SECRET, Settings


def test_production_refuses_the_default_token_key():
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        Settings(env="production", jwt_secret=DEFAULT_JWT_SECRET).validate_for_runtime()


def test_production_accepts_a_real_token_key():
    Settings(env="production", jwt_secret="a-real-key-" + "x" * 32).validate_for_runtime()


def test_development_may_use_the_default_token_key():
    Settings(env="development", jwt_secret=DEFAULT_JWT_SECRET).validate_for_runtime()
