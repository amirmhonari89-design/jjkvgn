import hashlib
import tempfile
import unittest
from pathlib import Path

from fahmyar_core.atomic_state import SQLiteAtomicStateStore
from fahmyar_core.provider_gateway import (
    ProviderConsent, authorize_provider_call_with_receipt, provider_status,
)
from fahmyar_core.security_receipts import ConsentContext, issue_consent_receipt


class ProviderReceiptIntegrationTests(unittest.TestCase):
    def setUp(self):
        import fahmyar_core.provider_gateway as gateway
        self.gateway = gateway
        self.original = dict(gateway._REGISTERED_PROVIDERS)
        gateway._REGISTERED_PROVIDERS.clear()
        gateway._REGISTERED_PROVIDERS["provider-test"] = object()

    def tearDown(self):
        self.gateway._REGISTERED_PROVIDERS.clear()
        self.gateway._REGISTERED_PROVIDERS.update(self.original)

    def test_receipt_and_policy_are_both_required_and_one_use(self):
        with tempfile.TemporaryDirectory() as directory:
            store=SQLiteAtomicStateStore(Path(directory)/"state.db")
            secret=b"k"*32
            context=ConsentContext(
                "authenticated-principal","active-session",hashlib.sha256(b"IR payload").hexdigest(),
                "https://provider.example/v1","provider-test","model-test","math-request",
                ("typed_math_ir","operation_id"),
            )
            consent=ProviderConsent(
                "provider-test",context.destination,context.purpose,context.data_fields,
                True,True,True,True,True,
            )
            token=issue_consent_receipt(context,secret,now=100,ttl_seconds=60)
            allowed=authorize_provider_call_with_receipt(consent,token,context,secret,store,now=110)
            self.assertEqual(allowed.status,"AUTHORIZED")
            replay=authorize_provider_call_with_receipt(consent,token,context,secret,store,now=111)
            self.assertEqual(replay.status,"BLOCKED")
            self.assertTrue(any("replayed" in reason for reason in replay.reasons))

    def test_provider_request_mismatch_blocks_before_consumption(self):
        with tempfile.TemporaryDirectory() as directory:
            store=SQLiteAtomicStateStore(Path(directory)/"state.db")
            secret=b"k"*32
            context=ConsentContext(
                "p","s",hashlib.sha256(b"payload").hexdigest(),
                "https://provider.example","provider-test","model-test","purpose",
                ("operation_id",),
            )
            token=issue_consent_receipt(context,secret,now=10)
            consent=ProviderConsent(
                "provider-test","https://other.example","purpose",("operation_id",),
                True,True,True,True,True,
            )
            result=authorize_provider_call_with_receipt(consent,token,context,secret,store,now=11)
            self.assertEqual(result.status,"BLOCKED")
            self.assertIn("consent_context_does_not_match_provider_request",result.reasons)

    def test_external_provider_remains_disabled_in_default_runtime(self):
        self.gateway._REGISTERED_PROVIDERS.clear()
        status=provider_status()
        self.assertEqual(status["status"],"disabled")
        self.assertFalse(status["network_calls_enabled"])


if __name__=="__main__": unittest.main()
