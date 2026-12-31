"""The model provider interface, through the fake used in tests."""

import pytest
from pydantic import BaseModel

from app.ai.providers.fake import FakeProvider


class Fields(BaseModel):
    account_holder: str


class Other(BaseModel):
    x: int


async def test_fake_provider_returns_registered_output_and_records_the_call():
    provider = FakeProvider(outputs={Fields: Fields(account_holder="Asha Gurung")})
    result = await provider.extract(instructions="Read the statement", schema=Fields, text="...")
    assert result.output.account_holder == "Asha Gurung"
    assert result.model == "fake"
    assert provider.calls[0]["schema"] is Fields


async def test_fake_provider_fails_loudly_for_a_schema_it_was_not_given():
    provider = FakeProvider(outputs={})
    with pytest.raises(LookupError):
        await provider.extract(instructions="", schema=Other)
