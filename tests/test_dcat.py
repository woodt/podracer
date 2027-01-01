from podracer.dcat import as_list
from podracer.dcat import detect_schema
from podracer.dcat import extract_concept_label
from podracer.dcat import extract_contacts
from podracer.dcat import extract_cui_restriction
from podracer.dcat import extract_described_by_urls
from podracer.dcat import extract_identifier
from podracer.dcat import extract_landing_page_url
from podracer.dcat import extract_restrictions
from podracer.dcat import SCHEMA_V1_1
from podracer.dcat import SCHEMA_V3_0


def test_detect_schema_v1_1():
    catalog = {
        "conformsTo": "https://project-open-data.cio.gov/v1.1/schema",
        "dataset": [{"title": "Example", "identifier": "123"}],
    }
    assert detect_schema(catalog) == SCHEMA_V1_1


def test_detect_schema_v3_by_conforms_to_object():
    catalog = {
        "conformsTo": {
            "@id": "https://resources.data.gov/dcat-us/3.0.0",
            "title": "DCAT-US 3.0",
        },
        "dataset": [],
    }
    assert detect_schema(catalog) == SCHEMA_V3_0


def test_detect_schema_v3_by_structure():
    assert detect_schema({"dataset": [], "datasetSeries": []}) == SCHEMA_V3_0
    assert detect_schema({"dataset": [], "service": []}) == SCHEMA_V3_0
    assert (
        detect_schema({"dataset": [{"landingPage": {"accessURL": "https://x"}}]})
        == SCHEMA_V3_0
    )
    assert (
        detect_schema({"dataset": [{"identifier": {"notation": "A1"}}]}) == SCHEMA_V3_0
    )
    assert (
        detect_schema({"dataset": [{"contactPoint": [{"fn": "A", "hasEmail": "b"}]}]})
        == SCHEMA_V3_0
    )
    assert detect_schema({"dataset": [{"accessRestriction": []}]}) == SCHEMA_V3_0
    assert (
        detect_schema(
            {"dataset": [{"describedBy": {"downloadURL": "https://x/dict.json"}}]}
        )
        == SCHEMA_V3_0
    )


def test_extract_identifier():
    assert extract_identifier(None) == "NONE"
    assert extract_identifier("") == "NONE"
    assert extract_identifier("abc-123") == "abc-123"
    assert extract_identifier({}) == "NONE"
    assert extract_identifier({"@id": "https://example.gov/id/1"}) == (
        "https://example.gov/id/1"
    )
    assert extract_identifier({"schemaAgency": "EPA", "notation": "AQ-1"}) == (
        "EPA:AQ-1"
    )
    assert extract_identifier({"notation": "AQ-1"}) == "AQ-1"
    assert extract_identifier({"version": "2"}) == '{"version": "2"}'


def test_extract_contacts():
    assert extract_contacts({"fn": "Alice", "hasEmail": "mailto:a@example.gov"}) == [
        ["Alice", "mailto:a@example.gov"]
    ]
    assert extract_contacts(
        [
            {"fn": "Alice", "hasEmail": "mailto:a@example.gov"},
            {"fn": "Bob", "hasEmail": "mailto:b@example.gov"},
        ]
    ) == [["Alice", "mailto:a@example.gov"], ["Bob", "mailto:b@example.gov"]]
    assert extract_contacts(None) == [["", ""]]
    assert extract_contacts("NONE") == [["", ""]]
    assert extract_contacts([]) == [["", ""]]


def test_extract_landing_page_url():
    assert extract_landing_page_url("https://example.gov") == "https://example.gov"
    assert (
        extract_landing_page_url(
            {"title": "Page", "accessURL": "https://example.gov/a"}
        )
        == "https://example.gov/a"
    )
    assert (
        extract_landing_page_url(
            {"title": "Page", "downloadURL": "https://example.gov/d"}
        )
        == "https://example.gov/d"
    )
    assert (
        extract_landing_page_url({"@id": "https://example.gov/id", "title": "Page"})
        == "https://example.gov/id"
    )
    assert extract_landing_page_url(None) is None


def test_extract_concept_and_restrictions():
    assert extract_concept_label("Unrestricted") == "Unrestricted"
    assert extract_concept_label({"prefLabel": "Restricted"}) == "Restricted"
    assert extract_concept_label({"@id": "https://example.gov/c/1"}) == (
        "https://example.gov/c/1"
    )
    assert extract_concept_label(None) == "NONE"

    assert extract_restrictions(None) == []
    assert extract_restrictions(
        [
            {"restrictionStatus": "Unrestricted"},
            {"restrictionStatus": {"prefLabel": "Restricted - Fully"}},
        ]
    ) == ["Unrestricted", "Restricted - Fully"]


def test_extract_cui_restriction():
    assert extract_cui_restriction(None) is None
    assert (
        extract_cui_restriction(
            {"cuiBannerMarking": "CUI//SP-PRVCY", "designationIndicator": "OMB"}
        )
        == "CUI//SP-PRVCY (OMB)"
    )
    assert extract_cui_restriction({"cuiBannerMarking": "CUI"}) == "CUI"
    assert extract_cui_restriction({}) == "NONE"


def test_extract_described_by_urls_and_as_list():
    assert extract_described_by_urls(None) == []
    assert extract_described_by_urls(
        {"downloadURL": "https://x/d.json", "accessURL": "https://x/a"}
    ) == [("downloadURL", "https://x/d.json"), ("accessURL", "https://x/a")]
    assert as_list(None) == []
    assert as_list("nope") == []
    assert as_list(["a", "b"]) == ["a", "b"]
