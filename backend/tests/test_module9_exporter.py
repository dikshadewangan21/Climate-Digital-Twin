"""
Module 9 Automated Tests: Publication-Ready Research Evidence Exporter.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from main import app


def test_research_export_bundle_json_csv_markdown():
    with TestClient(app) as client:
        res_json = client.get("/api/research/export-bundle", params={"format": "json"})
        assert res_json.status_code == 200
        j = res_json.json()
        assert len(j["model_benchmarks_exp1"]) >= 5
        assert len(j["climate_trends_summary"]["districts"]) == 33
        assert len(j["dynamic_vulnerability_rankings"]["districts"]) == 33
        assert "not a 30-year WMO climate normal" in j["provenance_and_limitations"]["wmo_climate_normal_disclosure"]

        res_csv = client.get("/api/research/export-bundle", params={"format": "csv"})
        assert res_csv.status_code == 200
        assert "Exp1_Model_Benchmark" in res_csv.text
        assert "District_Climate_Trends" in res_csv.text
        assert "Dynamic_Vulnerability" in res_csv.text

        res_md = client.get("/api/research/export-bundle", params={"format": "markdown"})
        assert res_md.status_code == 200
        assert "# ClimateTwin AI — Research Evidence Bundle" in res_md.text
        assert "| Model |" in res_md.text
        assert "Mann-Kendall" in res_md.text

        res_bad = client.get("/api/research/export-bundle", params={"format": "xml"})
        assert res_bad.status_code == 422
