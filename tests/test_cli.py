import json
from pathlib import Path
from unittest.mock import patch

from click.testing import CliRunner

from podracer.cli import Analyzer
from podracer.cli import main

FIXTURES = Path(__file__).parent / "fixtures"


def test_cli_v1_1_keeps_existing_output():
    runner = CliRunner()
    result = runner.invoke(main, ["--file", str(FIXTURES / "v1_1_sample.json")])
    assert result.exit_code == 0, result.output
    out = result.output

    assert "Analysis of https://example.gov/data.json" in out
    assert "  2 datasets" in out
    assert "  1 distributions" in out
    assert "Program counts" in out
    assert "Bureau counts" in out
    assert "Access Level counts" in out
    # v3.0-specific sections should not appear for v1.1 catalogs
    assert "Schema: DCAT-US 3.0" not in out
    assert "dataset series" not in out
    assert "data services" not in out
    assert "Access Restriction counts" not in out
    assert "Use Restriction counts" not in out
    assert "CUI Restriction counts" not in out


def test_cli_v3_0_auto_detect_and_report():
    runner = CliRunner()
    result = runner.invoke(main, ["--file", str(FIXTURES / "v3_0_sample.json")])
    assert result.exit_code == 0, result.output
    out = result.output

    assert "Analysis of https://example.gov/v3/data.json" in out
    assert "Schema: DCAT-US 3.0" in out
    assert "  3 datasets" in out  # 2 top-level + 1 seriesMember
    assert "  1 distributions" in out
    assert "  1 dataset series" in out
    assert "  1 data services" in out

    # Duplicate identifier caught across dataset and datasetSeries.seriesMember
    assert "Identifer: shared-id-1" in out
    assert "(conflict: present in both dataset and datasetSeries)" in out
    assert "Dataset [dataset]: Restricted Census Sample" in out
    assert "Dataset [seriesMember]: Census 2025" in out

    # Restrictions reported
    assert "Access Restriction counts" in out
    assert "  Restricted - Fully 1" in out
    assert "  Unrestricted 1" in out
    assert "Use Restriction counts" in out
    assert "  No Restrictions 1" in out
    assert "CUI Restriction counts" in out
    assert "  CUI//SP-PRVCY (OMB) 1" in out

    # Multiple contact points normalized cleanly
    assert "  Air Team mailto:air@example.gov 1" in out
    assert "  Open Data Team mailto:data@example.gov 1" in out

    # Deprecated v1.1 sections omitted when not present in v3.0
    assert "Program counts" not in out
    assert "Bureau counts" not in out
    assert "Access Level counts" not in out


def test_cli_explicit_schema_flag():
    runner = CliRunner()
    result = runner.invoke(
        main,
        ["--schema", "v3.0", "--file", str(FIXTURES / "v1_1_sample.json")],
    )
    assert result.exit_code == 0, result.output
    assert "Schema: DCAT-US 3.0" in result.output
    # v1.1 fields still reported when present in a catalog analyzed as v3.0
    assert "Program counts" in result.output
    assert "Bureau counts" in result.output
    assert "Access Level counts" in result.output


def test_cli_v3_0_link_check_covers_document_described_by_and_services():
    sample = json.loads((FIXTURES / "v3_0_sample.json").read_text())
    checked_urls = []

    def fake_check(self, url):
        checked_urls.append(url)
        return None

    with patch.object(Analyzer, "check", fake_check):
        analyzer = Analyzer(link_check=True, schema="auto")
        analyzer.analyze(sample)

    assert "https://example.gov/datasets/aq-2026" in checked_urls
    assert "https://example.gov/schemas/aq-2026.json" in checked_urls
    assert "https://example.gov/downloads/aq-2026.csv" in checked_urls
    assert "https://example.gov/schemas/aq-csv.json" in checked_urls
    assert "https://api.example.gov/air/v1" in checked_urls
    assert "https://api.example.gov/air/v2" in checked_urls
    assert "https://api.example.gov/air/openapi.json" in checked_urls
