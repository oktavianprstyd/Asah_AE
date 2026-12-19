"""Standalone dashboard tests; no DS checkout, cloud call or Telegram send."""
import io
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from streamlit.testing.v1 import AppTest
    from dashboard import demos
except ImportError:
    AppTest = None
    demos = None

from dashboard import data

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(AppTest is None, "Install dashboard/requirements.txt")
class DashboardTests(unittest.TestCase):
    def app(self):
        return AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=50).run()

    def test_snapshot_and_provenance(self):
        bundle = data.load_bundle()
        self.assertEqual(len(bundle["suppliers"]), 25)
        self.assertEqual(len(bundle["reviews"]), 59)
        self.assertEqual(len({(r["id_toko"],r["ref_ulasan"]) for r in bundle["reviews"]}),52)
        self.assertEqual(bundle["review_data_label"],"public_source_manual_paraphrases")
        self.assertEqual(bundle["forecast_evaluation"]["materials"],14)
        self.assertEqual(len(bundle["procurement_context"]["recipes"]),20)
        self.assertEqual(bundle["sentiment_model_sha256"],bundle["source_sha256"]["models/sentiment/sentiment.joblib"])

    def test_public_snapshot_no_cloud_actions(self):
        with patch.dict(os.environ,{"AE_DASHBOARD_MODE":"public"}):
            app=self.app()
            self.assertFalse(app.exception)
            self.assertEqual(next(m.value for m in app.metric if m.label=="Anotasi terpilih"),"59")
            self.assertFalse({b.label for b in app.button} & {"Jalankan classifier","Hitung prediksi stok 7 hari","Buat draft demo"})
            with self.assertRaisesRegex(ValueError,"Mode publik"):
                data.call_service("sentiment/analyze",{"message":"x"})

    def test_supplier_candidates_require_matching_product(self):
        from dashboard.suppliers import candidates_for

        shops = data.load_bundle()["suppliers"]
        matches = candidates_for("Daging Kambing", shops)
        self.assertEqual(matches[0]["nama_toko"], "Sayur Pawon Jogja")
        self.assertNotIn("Aqila Amanah Depot Daging Kambing", [shop["nama_toko"] for shop in matches])
        self.assertEqual(candidates_for("Beras C4 Premium", shops), [])

    def test_filters_and_missing_bundle(self):
        with patch.dict(os.environ,{"AE_DASHBOARD_MODE":"public"}):
            app=self.app()
            app.selectbox(key="ae_supplier").select("Daging Ayam Jogja").run()
            self.assertFalse(app.exception)
            self.assertEqual(next(m.value for m in app.metric if m.label=="Anotasi terpilih"),"6")
            app.multiselect(key="ae_sentiment").set_value([]).run()
            self.assertFalse(app.exception)
            self.assertEqual(next(m.value for m in app.metric if m.label=="Anotasi terpilih"),"0")
        with patch.object(data,"BUNDLE",ROOT/"absent-bundle.json"):
            app=self.app()
            self.assertFalse(app.exception)
            self.assertTrue(any("Paket hasil model AE" in w.value for w in app.warning))

    def test_failure_is_displayed(self):
        with patch.dict(os.environ,{"AE_DASHBOARD_MODE":"local"}), patch.object(demos,"call_service",side_effect=ValueError("Layanan uji tidak tersedia")):
            app=self.app()
            next(b for b in app.button if b.label=="Hitung prediksi stok 7 hari").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("Layanan uji tidak tersedia" in w.value for w in app.warning))

    def test_audit_page_renders(self):
        def render_page():
            from dashboard.audit import render_audit
            render_audit()

        app = AppTest.from_function(render_page).run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Checklist tech stack AE" in heading.value for heading in app.header))

    def test_server_token_not_in_page(self):
        secret="dashboard-test-secret-never-render"
        with patch.dict(os.environ,{"AE_DASHBOARD_MODE":"local","AE_DASHBOARD_SERVICE_TOKEN":secret}):
            app=self.app()
            self.assertNotIn(secret,repr(app))


class DashboardClientTests(unittest.TestCase):
    def test_auth_header_and_timeout_are_server_side(self):
        response=io.BytesIO(json.dumps({"label":"positive","confidence":0.8}).encode())
        with patch.dict(os.environ,{"AE_DASHBOARD_MODE":"local","AE_DASHBOARD_SERVICE_URL":"http://ae.test","AE_DASHBOARD_SERVICE_TOKEN":"test-token"}),patch("urllib.request.urlopen",return_value=response) as call:
            self.assertEqual(data.predict_review("Segar" )["label"],"positive")
            request=call.call_args.args[0]
            self.assertEqual(request.get_header("X-service-token"),"test-token")
            self.assertEqual(call.call_args.kwargs["timeout"],12)

    def test_bad_confidence_and_no_telegram_endpoint(self):
        with patch.object(data,"call_service",return_value={"label":"positive","confidence":float("nan")}):
            with self.assertRaises(ValueError):data.predict_review("x")
        with patch.dict(os.environ,{"AE_DASHBOARD_MODE":"local"}):
            with self.assertRaisesRegex(ValueError,"Endpoint"):
                data.call_service("actions/telegram/confirm",{})

    def test_live_profiles_use_separate_key(self):
        response=io.BytesIO(json.dumps({"items":[{"tokoId":1,"ratingPublik":None}]}).encode())
        with patch.dict(os.environ,{"AE_DASHBOARD_MODE":"local","AE_DASHBOARD_API_URL":"http://api.test","AE_DASHBOARD_AI_KEY":"ai-only"}),patch("urllib.request.urlopen",return_value=response) as call:
            self.assertIsNone(data.load_live_suppliers()[0]["ratingPublik"])
            request=call.call_args.args[0]
            self.assertEqual(request.get_header("X-api-key"),"ai-only")
            self.assertIn('/api/ai/toko?',request.full_url)


if __name__=="__main__":unittest.main()
