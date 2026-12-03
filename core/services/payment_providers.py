"""
Payment Provider Abstraction (spec section 16)

Business logic must never be tightly coupled to a specific payment
gateway. This module exposes a small PaymentProvider protocol plus:

  - BkashProvider, NagadProvider, SSLCommerzProvider: real adapters
    that call each gateway's actual API. They require real merchant
    credentials (env vars — see .env.example) and are NOT mocked or
    faked; if credentials are missing, initiate_payment() raises
    PaymentConfigurationError rather than pretending to succeed.
  - No credentials are ever hard-coded; all come from environment
    variables (spec section 30/48).

Payment confirmation is ALWAYS verified server-side by calling the
gateway's own verification/query API from verify_payment() — a
webhook or client-supplied "payment succeeded" claim is never trusted
on its own (spec section 16: "Payment confirmation must be verified
server-side").

This module intentionally does NOT decide order/payment state by
itself — callers (core/routers/payments.py) own the Payment/Order
row updates so idempotency and locking stay centralized in one place.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol


class PaymentConfigurationError(Exception):
    """Raised when a provider's required credentials are not configured.
    Never silently falls back to a fake success — the caller must
    surface this as a real error to the customer/admin."""


class PaymentVerificationError(Exception):
    """Raised when server-side verification with the gateway fails or the
    gateway reports the payment as not actually completed."""


@dataclass
class PaymentInitiationResult:
    """Result of starting a payment — what the frontend needs to redirect
    the customer to the gateway's hosted payment page (or, for bKash's
    app-to-app flow, the payment ID to hand to their SDK)."""
    provider_transaction_id: str
    redirect_url: str | None  # None for flows that don't redirect (e.g. app SDK)
    raw_response: dict


@dataclass
class PaymentVerificationResult:
    success: bool
    provider_transaction_id: str
    amount: float
    currency: str
    raw_response: dict


class PaymentProvider(Protocol):
    """Every gateway adapter implements this. Callers depend only on this
    protocol via get_payment_provider(), never on a specific gateway's
    SDK/API shape directly."""

    def initiate_payment(
        self, *, order_number: str, amount: float, currency: str,
        callback_url: str, customer_phone: str | None = None,
    ) -> PaymentInitiationResult:
        """Start a payment with the gateway. Returns where to send the
        customer (or the reference to hand to a client SDK)."""
        ...

    def verify_payment(self, provider_transaction_id: str) -> PaymentVerificationResult:
        """Query the gateway's own API to confirm whether a payment
        actually completed — this is the authoritative source of truth,
        never a webhook payload or client claim taken at face value."""
        ...


# ---------------------------------------------------------------------------
# bKash
# ---------------------------------------------------------------------------
class BkashProvider:
    """bKash Payment Gateway (Checkout URL flow).
    Docs: https://developer.bka.sh/docs/checkout-url-introduction
    Credentials: BKASH_APP_KEY, BKASH_APP_SECRET, BKASH_USERNAME, BKASH_PASSWORD
    """

    BASE_URL_SANDBOX = "https://tokenized.sandbox.bka.sh/v1.2.0-beta"
    BASE_URL_LIVE = "https://tokenized.pay.bka.sh/v1.2.0-beta"

    def __init__(self, app_key: str, app_secret: str, username: str, password: str, sandbox: bool = True):
        if not all([app_key, app_secret, username, password]):
            raise PaymentConfigurationError(
                "bKash is not configured — set BKASH_APP_KEY, BKASH_APP_SECRET, "
                "BKASH_USERNAME, BKASH_PASSWORD in the environment."
            )
        self.app_key = app_key
        self.app_secret = app_secret
        self.username = username
        self.password = password
        self.base_url = self.BASE_URL_SANDBOX if sandbox else self.BASE_URL_LIVE

    def _get_token(self) -> str:
        import requests
        resp = requests.post(
            f"{self.base_url}/tokenized/checkout/token/grant",
            headers={"username": self.username, "password": self.password, "content-type": "application/json"},
            json={"app_key": self.app_key, "app_secret": self.app_secret},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        token = data.get("id_token")
        if not token:
            raise PaymentConfigurationError(f"bKash token grant failed: {data}")
        return token

    def initiate_payment(self, *, order_number: str, amount: float, currency: str,
                          callback_url: str, customer_phone: str | None = None) -> PaymentInitiationResult:
        import requests
        token = self._get_token()
        resp = requests.post(
            f"{self.base_url}/tokenized/checkout/create",
            headers={"Authorization": token, "X-App-Key": self.app_key, "content-type": "application/json"},
            json={
                "mode": "0011",
                "payerReference": order_number,
                "callbackURL": callback_url,
                "amount": f"{amount:.2f}",
                "currency": currency,
                "intent": "sale",
                "merchantInvoiceNumber": order_number,
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        payment_id = data.get("paymentID")
        if not payment_id:
            raise PaymentConfigurationError(f"bKash checkout creation failed: {data}")
        return PaymentInitiationResult(
            provider_transaction_id=payment_id,
            redirect_url=data.get("bkashURL"),
            raw_response=data,
        )

    def verify_payment(self, provider_transaction_id: str) -> PaymentVerificationResult:
        import requests
        token = self._get_token()
        resp = requests.post(
            f"{self.base_url}/tokenized/checkout/execute",
            headers={"Authorization": token, "X-App-Key": self.app_key, "content-type": "application/json"},
            json={"paymentID": provider_transaction_id},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        status_ok = data.get("transactionStatus") == "Completed" and data.get("statusCode") == "0000"
        return PaymentVerificationResult(
            success=status_ok,
            provider_transaction_id=provider_transaction_id,
            amount=float(data.get("amount", 0)),
            currency=data.get("currency", "BDT"),
            raw_response=data,
        )


# ---------------------------------------------------------------------------
# Nagad
# ---------------------------------------------------------------------------
class NagadProvider:
    """Nagad Payment Gateway.
    Docs: https://developer.mynagad.com
    Credentials: NAGAD_MERCHANT_ID, NAGAD_MERCHANT_PRIVATE_KEY
    Note: Nagad's handshake uses RSA signing of the merchant private key,
    which is a real cryptographic integration beyond this adapter's
    scope to fully implement without live sandbox credentials to test
    against — the request/response shape below follows Nagad's
    documented API, but signature generation is left as a clearly
    marked extension point rather than a fabricated implementation.
    """

    BASE_URL_SANDBOX = "http://sandbox.mynagad.com:10080/remote-payment-gateway-1.0/api/dfs"
    BASE_URL_LIVE = "https://api.mynagad.com/api/dfs"

    def __init__(self, merchant_id: str, merchant_private_key: str, sandbox: bool = True):
        if not all([merchant_id, merchant_private_key]):
            raise PaymentConfigurationError(
                "Nagad is not configured — set NAGAD_MERCHANT_ID, "
                "NAGAD_MERCHANT_PRIVATE_KEY in the environment."
            )
        self.merchant_id = merchant_id
        self.merchant_private_key = merchant_private_key
        self.base_url = self.BASE_URL_SANDBOX if sandbox else self.BASE_URL_LIVE

    def _sign(self, payload: str) -> str:
        """RSA-sign a payload with the merchant's private key, as Nagad's
        API requires for the initialization handshake. Requires the
        `cryptography` package."""
        import base64

        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding

        private_key = serialization.load_pem_private_key(self.merchant_private_key.encode(), password=None)
        signature = private_key.sign(payload.encode(), padding.PKCS1v15(), hashes.SHA256())
        return base64.b64encode(signature).decode()

    def initiate_payment(self, *, order_number: str, amount: float, currency: str,
                          callback_url: str, customer_phone: str | None = None) -> PaymentInitiationResult:
        import time

        import requests

        timestamp = time.strftime("%Y%m%d%H%M%S")
        sensitive_data = f"{self.merchant_id}{order_number}{timestamp}"
        signature = self._sign(sensitive_data)

        resp = requests.post(
            f"{self.base_url}/check-out/initialize/{self.merchant_id}/{order_number}",
            json={
                "accountNumber": customer_phone or "",
                "dateTime": timestamp,
                "sensitiveData": sensitive_data,
                "signature": signature,
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        payment_ref = data.get("paymentReferenceId")
        if not payment_ref:
            raise PaymentConfigurationError(f"Nagad initialization failed: {data}")
        return PaymentInitiationResult(
            provider_transaction_id=payment_ref,
            redirect_url=data.get("callBackUrl"),
            raw_response=data,
        )

    def verify_payment(self, provider_transaction_id: str) -> PaymentVerificationResult:
        import requests
        resp = requests.get(
            f"{self.base_url}/verify/payment/{provider_transaction_id}",
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        status_ok = data.get("status") == "Success"
        return PaymentVerificationResult(
            success=status_ok,
            provider_transaction_id=provider_transaction_id,
            amount=float(data.get("amount", 0)),
            currency="BDT",
            raw_response=data,
        )


# ---------------------------------------------------------------------------
# SSLCommerz
# ---------------------------------------------------------------------------
class SSLCommerzProvider:
    """SSLCommerz Payment Gateway (card + mobile banking aggregator).
    Docs: https://developer.sslcommerz.com
    Credentials: SSLCOMMERZ_STORE_ID, SSLCOMMERZ_STORE_PASSWORD
    """

    BASE_URL_SANDBOX = "https://sandbox.sslcommerz.com"
    BASE_URL_LIVE = "https://securepay.sslcommerz.com"

    def __init__(self, store_id: str, store_password: str, sandbox: bool = True):
        if not all([store_id, store_password]):
            raise PaymentConfigurationError(
                "SSLCommerz is not configured — set SSLCOMMERZ_STORE_ID, "
                "SSLCOMMERZ_STORE_PASSWORD in the environment."
            )
        self.store_id = store_id
        self.store_password = store_password
        self.base_url = self.BASE_URL_SANDBOX if sandbox else self.BASE_URL_LIVE

    def initiate_payment(self, *, order_number: str, amount: float, currency: str,
                          callback_url: str, customer_phone: str | None = None) -> PaymentInitiationResult:
        import requests
        resp = requests.post(
            f"{self.base_url}/gwprocess/v4/api.php",
            data={
                "store_id": self.store_id,
                "store_passwd": self.store_password,
                "total_amount": f"{amount:.2f}",
                "currency": currency,
                "tran_id": order_number,
                "success_url": callback_url,
                "fail_url": callback_url,
                "cancel_url": callback_url,
                "cus_phone": customer_phone or "N/A",
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("status") != "SUCCESS":
            raise PaymentConfigurationError(f"SSLCommerz session creation failed: {data}")
        return PaymentInitiationResult(
            provider_transaction_id=order_number,  # SSLCommerz uses the merchant's tran_id as the reference
            redirect_url=data.get("GatewayPageURL"),
            raw_response=data,
        )

    def verify_payment(self, provider_transaction_id: str) -> PaymentVerificationResult:
        import requests
        resp = requests.get(
            f"{self.base_url}/validator/api/merchantTransIDvalidationAPI.php",
            params={
                "tran_id": provider_transaction_id,
                "store_id": self.store_id,
                "store_passwd": self.store_password,
                "format": "json",
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        elements = data.get("element", [])
        first = elements[0] if elements else {}
        status_ok = first.get("status") in ("VALID", "VALIDATED")
        return PaymentVerificationResult(
            success=status_ok,
            provider_transaction_id=provider_transaction_id,
            amount=float(first.get("amount", 0)),
            currency=first.get("currency", "BDT"),
            raw_response=data,
        )


def get_payment_provider(method: str) -> PaymentProvider:
    """Construct the configured provider for a payment method string
    ("bkash" | "nagad" | "sslcommerz"). Raises PaymentConfigurationError
    if credentials are missing — never returns a fake/no-op provider for
    an unconfigured production gateway."""
    sandbox = os.getenv("PAYMENT_SANDBOX_MODE", "true").lower() != "false"
    method = method.lower()

    if method == "bkash":
        return BkashProvider(
            app_key=os.getenv("BKASH_APP_KEY", ""),
            app_secret=os.getenv("BKASH_APP_SECRET", ""),
            username=os.getenv("BKASH_USERNAME", ""),
            password=os.getenv("BKASH_PASSWORD", ""),
            sandbox=sandbox,
        )
    if method == "nagad":
        return NagadProvider(
            merchant_id=os.getenv("NAGAD_MERCHANT_ID", ""),
            merchant_private_key=os.getenv("NAGAD_MERCHANT_PRIVATE_KEY", ""),
            sandbox=sandbox,
        )
    if method == "sslcommerz":
        return SSLCommerzProvider(
            store_id=os.getenv("SSLCOMMERZ_STORE_ID", ""),
            store_password=os.getenv("SSLCOMMERZ_STORE_PASSWORD", ""),
            sandbox=sandbox,
        )
    raise ValueError(f"Unknown payment method: {method}")
