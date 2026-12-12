import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from ai_service.supplier_evidence import SupplierEvidenceRequest, select_evidence


class SupplierEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.request = SupplierEvidenceRequest(
            message="supplier daging kambing",
            candidates=[{"public_id": "JOG-01", "name": "Toko sumber",
                         "products": ["daging kambing"]}],
        )

    def result(self, value):
        with patch("ai_service.supplier_evidence.llm.generate_json",
                   new=AsyncMock(return_value=(value, "deepseek"))):
            return asyncio.run(select_evidence(self.request))

    def test_sourced_id_is_selected(self):
        self.assertEqual(self.result({"selected_ids": ["JOG-01"]})["generation_mode"], "deepseek")

    def test_unknown_id_falls_back_to_retrieved_evidence(self):
        result = self.result({"selected_ids": ["JOG-99"]})
        self.assertEqual(result["generation_mode"], "evidence_template")
        self.assertEqual(result["selected_ids"], ["JOG-01"])

    def test_nested_values_and_duplicates_are_rejected(self):
        for ids in [[{}], ["JOG-01", "JOG-01"]]:
            with self.subTest(ids=ids):
                self.assertEqual(self.result({"selected_ids": ids})["generation_mode"], "evidence_template")

    def test_unavailable_provider_preserves_candidates(self):
        self.assertEqual(self.result(None)["selected_ids"], ["JOG-01"])
