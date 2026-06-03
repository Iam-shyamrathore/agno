import json
from os import getenv
from typing import Any, List, Optional

from agno.tools import Toolkit

try:
    from straleio import Strale, DoRequest
except ImportError:
    raise ImportError("`straleio` not installed. Please install using `pip install straleio`")


class StraleTools(Toolkit):
    def __init__(
        self,
        api_key: Optional[str] = None,
        enable_validate_iban: bool = True,
        enable_validate_email: bool = True,
        enable_lookup_company: bool = True,
        enable_check_sanctions: bool = True,
        all: bool = False,
        **kwargs,
    ):
        self.api_key = api_key or getenv("STRALE_API_KEY")

        # Check if paid capabilities are requested but API key is missing
        paid_enabled = all or enable_lookup_company or enable_check_sanctions
        if paid_enabled and not self.api_key:
            raise ValueError(
                "STRALE_API_KEY not set. Please set the STRALE_API_KEY environment variable or pass api_key to StraleTools "
                "to use paid capabilities (company lookup and sanctions screening)."
            )

        if self.api_key:
            self.client = Strale(api_key=self.api_key)
        else:
            self.client = None

        tools: List[Any] = []
        if all or enable_validate_iban:
            tools.append(self.validate_iban)
        if all or enable_validate_email:
            tools.append(self.validate_email)
        if all or enable_lookup_company:
            tools.append(self.lookup_company)
        if all or enable_check_sanctions:
            tools.append(self.check_sanctions)

        super().__init__(name="strale_tools", tools=tools, **kwargs)

    def _do_request(self, capability_slug: str, inputs: dict, max_price_cents: int) -> str:
        if self.client:
            try:
                req = DoRequest(
                    capability_slug=capability_slug,
                    inputs=inputs,
                    max_price_cents=max_price_cents,
                )
                result = self.client.do(req)
                return json.dumps(result.output, indent=2)
            except Exception as e:
                return f"Error executing capability {capability_slug} via SDK: {e}"
        else:
            # Keyless fallback via direct HTTP API for free capabilities
            try:
                import httpx
                response = httpx.post(
                    "https://api.strale.io/v1/do",
                    json={
                        "capability_slug": capability_slug,
                        "inputs": inputs,
                        "max_price_cents": max_price_cents,
                    }
                )
                if response.status_code == 200:
                    data = response.json()
                    return json.dumps(data.get("result", {}).get("output", {}), indent=2)
                else:
                    return f"Error executing capability {capability_slug}: HTTP {response.status_code} - {response.text}"
            except Exception as e:
                return f"Error executing capability {capability_slug} via HTTP fallback: {e}"

    def validate_iban(self, iban: str) -> str:
        """Validate an International Bank Account Number (IBAN) using Strale.
        This is a free tier capability.

        Args:
            iban (str): The IBAN string to validate.

        Returns:
            str: JSON response containing validation results, quality score, and audit details.
        """
        return self._do_request("iban-validate", {"iban": iban}, 10)

    def validate_email(self, email: str) -> str:
        """Validate an email address structure and deliverability using Strale.
        This is a free tier capability.

        Args:
            email (str): The email address to validate.

        Returns:
            str: JSON response containing validation results, quality score, and audit details.
        """
        return self._do_request("email-validate", {"email": email}, 10)

    def lookup_company(self, company_name: str, country: Optional[str] = None) -> str:
        """Look up company registry details using Strale.
        This is a paid capability.

        Args:
            company_name (str): The name of the company to look up.
            country (str, optional): The 2-letter country code (ISO 3166-1 alpha-2, e.g., 'US', 'GB') to filter by.

        Returns:
            str: JSON response containing company information and registry status.
        """
        inputs = {"company_name": company_name}
        if country:
            inputs["country"] = country
        return self._do_request("company-search", inputs, 100)

    def check_sanctions(self, name: str, country: Optional[str] = None) -> str:
        """Perform sanctions screening for a person or organization using Strale.
        This is a paid capability.

        Args:
            name (str): The name of the person or entity to screen.
            country (str, optional): 2-letter country code of the entity.

        Returns:
            str: JSON response containing sanctions screening match results and risk indicators.
        """
        inputs = {"name": name}
        if country:
            inputs["country"] = country
        return self._do_request("sanctions-screening", inputs, 100)
