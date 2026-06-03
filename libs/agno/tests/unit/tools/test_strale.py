"""Unit tests for StraleTools class."""

from unittest.mock import Mock, patch

import pytest

try:
    import straleio  # noqa: F401
    STRALE_AVAILABLE = True
except (ImportError, ModuleNotFoundError):
    STRALE_AVAILABLE = False

if not STRALE_AVAILABLE:
    pytest.skip("straleio not available", allow_module_level=True)

from agno.tools.strale import StraleTools
from straleio import DoRequest


@pytest.fixture
def strale_tools():
    """Create StraleTools instance with test API key."""
    with patch.dict("os.environ", {"STRALE_API_KEY": "sk_test_key"}):
        return StraleTools()


def test_init_with_api_key():
    """Test initialization with API key."""
    with patch("agno.tools.strale.Strale") as mock_strale:
        tools = StraleTools(api_key="sk_test_key")
        assert tools.api_key == "sk_test_key"
        mock_strale.assert_called_once_with(api_key="sk_test_key")


def test_init_without_api_key_paid():
    """Test initialization without API key when paid capabilities are enabled."""
    with patch.dict("os.environ", clear=True):
        with pytest.raises(ValueError, match="STRALE_API_KEY not set"):
            StraleTools()


def test_init_without_api_key_free_only():
    """Test initialization without API key when only free capabilities are enabled."""
    with patch.dict("os.environ", clear=True):
        tools = StraleTools(
            enable_lookup_company=False,
            enable_check_sanctions=False,
            all=False,
        )
        assert tools.api_key is None
        assert tools.client is None


def test_validate_iban_with_key(strale_tools):
    """Test validate_iban tool when API key is present (uses SDK client)."""
    mock_response = Mock()
    mock_response.output = {"valid": True, "bank": "TestBank"}
    strale_tools.client.do = Mock(return_value=mock_response)

    result = strale_tools.validate_iban("DE123456")

    # Assert client.do was called with DoRequest
    strale_tools.client.do.assert_called_once()
    args, kwargs = strale_tools.client.do.call_args
    req = args[0]
    assert isinstance(req, DoRequest)
    assert req.capability_slug == "iban-validate"
    assert req.inputs == {"iban": "DE123456"}
    assert req.max_price_cents == 10

    assert "TestBank" in result


def test_validate_iban_keyless():
    """Test validate_iban tool when API key is missing (uses keyless HTTP fallback)."""
    tools = StraleTools(
        enable_lookup_company=False,
        enable_check_sanctions=False,
        api_key=None,
    )
    assert tools.client is None

    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "result": {
            "output": {"valid": True, "bank": "TestBankKeyless"}
        }
    }

    with patch("httpx.post", return_value=mock_response) as mock_post:
        result = tools.validate_iban("DE123456")

        mock_post.assert_called_once_with(
            "https://api.strale.io/v1/do",
            json={
                "capability_slug": "iban-validate",
                "inputs": {"iban": "DE123456"},
                "max_price_cents": 10,
            }
        )
        assert "TestBankKeyless" in result


def test_validate_email_with_key(strale_tools):
    """Test validate_email tool when API key is present."""
    mock_response = Mock()
    mock_response.output = {"valid": True, "deliverable": True}
    strale_tools.client.do = Mock(return_value=mock_response)

    result = strale_tools.validate_email("test@example.com")

    strale_tools.client.do.assert_called_once()
    args, kwargs = strale_tools.client.do.call_args
    req = args[0]
    assert isinstance(req, DoRequest)
    assert req.capability_slug == "email-validate"
    assert req.inputs == {"email": "test@example.com"}
    assert req.max_price_cents == 10

    assert "deliverable" in result


def test_validate_email_keyless():
    """Test validate_email tool when API key is missing."""
    tools = StraleTools(
        enable_lookup_company=False,
        enable_check_sanctions=False,
        api_key=None,
    )
    assert tools.client is None

    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "result": {
            "output": {"valid": True, "deliverable": False}
        }
    }

    with patch("httpx.post", return_value=mock_response) as mock_post:
        result = tools.validate_email("test@example.com")

        mock_post.assert_called_once_with(
            "https://api.strale.io/v1/do",
            json={
                "capability_slug": "email-validate",
                "inputs": {"email": "test@example.com"},
                "max_price_cents": 10,
            }
        )
        assert "deliverable" in result


def test_lookup_company(strale_tools):
    """Test lookup_company tool."""
    mock_response = Mock()
    mock_response.output = {"company_number": "123456", "name": "Stripe"}
    strale_tools.client.do = Mock(return_value=mock_response)

    result = strale_tools.lookup_company("Stripe", "GB")

    strale_tools.client.do.assert_called_once()
    args, kwargs = strale_tools.client.do.call_args
    req = args[0]
    assert isinstance(req, DoRequest)
    assert req.capability_slug == "company-search"
    assert req.inputs == {"company_name": "Stripe", "country": "GB"}
    assert req.max_price_cents == 100

    assert "Stripe" in result


def test_check_sanctions(strale_tools):
    """Test check_sanctions tool."""
    mock_response = Mock()
    mock_response.output = {"listed": False, "clean": True}
    strale_tools.client.do = Mock(return_value=mock_response)

    result = strale_tools.check_sanctions("John Doe", "US")

    strale_tools.client.do.assert_called_once()
    args, kwargs = strale_tools.client.do.call_args
    req = args[0]
    assert isinstance(req, DoRequest)
    assert req.capability_slug == "sanctions-screening"
    assert req.inputs == {"name": "John Doe", "country": "US"}
    assert req.max_price_cents == 100

    assert "clean" in result
