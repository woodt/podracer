"""Helpers for detecting and normalizing DCAT-US v1.1 and v3.0 catalog fields."""

import json

SCHEMA_V1_1 = "v1.1"
SCHEMA_V3_0 = "v3.0"

_V3_CATALOG_KEYS = ("datasetSeries", "service")
_V3_DATASET_KEYS = ("accessRestriction", "useRestriction", "cuiRestriction")


def _looks_like_v3_conforms_to(value):
    if isinstance(value, str):
        lowered = value.casefold()
        return "dcat-us/3.0" in lowered or "dcat-us 3.0" in lowered
    if isinstance(value, dict):
        for field in ("@id", "title"):
            field_val = value.get(field)
            if isinstance(field_val, str) and _looks_like_v3_conforms_to(field_val):
                return True
        identifier = value.get("identifier")
        if identifier is not None:
            return _looks_like_v3_conforms_to(extract_identifier(identifier))
        return False
    if isinstance(value, list):
        return any(_looks_like_v3_conforms_to(item) for item in value)
    return False


def detect_schema(catalog):
    """Detect whether a parsed data.json catalog uses DCAT-US v3.0 or v1.1."""
    if not isinstance(catalog, dict):
        return SCHEMA_V1_1

    if _looks_like_v3_conforms_to(catalog.get("conformsTo")):
        return SCHEMA_V3_0

    if any(key in catalog for key in _V3_CATALOG_KEYS):
        return SCHEMA_V3_0

    datasets = catalog.get("dataset")
    if isinstance(datasets, list):
        for ds in datasets:
            if not isinstance(ds, dict):
                continue
            if any(key in ds for key in _V3_DATASET_KEYS):
                return SCHEMA_V3_0
            if isinstance(ds.get("landingPage"), dict):
                return SCHEMA_V3_0
            if isinstance(ds.get("identifier"), dict):
                return SCHEMA_V3_0
            if isinstance(ds.get("contactPoint"), list):
                return SCHEMA_V3_0
            if isinstance(ds.get("describedBy"), dict):
                return SCHEMA_V3_0

    return SCHEMA_V1_1


def as_list(value):
    """Return value if it is a list, otherwise an empty list."""
    if isinstance(value, list):
        return value
    return []


def extract_identifier(value):
    """Normalize a string or DCAT-US 3.0 Identifier object to a sortable string."""
    if value is None:
        return "NONE"
    if isinstance(value, str):
        return value if value else "NONE"
    if isinstance(value, dict):
        if not value:
            return "NONE"
        id_uri = value.get("@id")
        if isinstance(id_uri, str) and id_uri:
            return id_uri
        notation = value.get("notation")
        agency = value.get("schemaAgency")
        if isinstance(notation, str) and notation:
            if isinstance(agency, str) and agency:
                return "{0}:{1}".format(agency, notation)
            return notation
        if isinstance(agency, str) and agency:
            return agency
        return json.dumps(value, sort_keys=True)
    return str(value)


def extract_contacts(value):
    """Normalize a Kind object, list of Kind objects, or missing value."""
    if isinstance(value, dict):
        return [[value.get("fn") or "", value.get("hasEmail") or ""]]
    if isinstance(value, list):
        contacts = [
            [c.get("fn") or "", c.get("hasEmail") or ""]
            for c in value
            if isinstance(c, dict)
        ]
        return contacts if contacts else [["", ""]]
    return [["", ""]]


def extract_landing_page_url(value):
    """Extract a landing page URL from a v1.1 string or v3.0 Document object."""
    if isinstance(value, str):
        return value if value else None
    if isinstance(value, dict):
        for field in ("accessURL", "downloadURL", "@id"):
            candidate = value.get(field)
            if isinstance(candidate, str) and candidate:
                return candidate
    return None


def extract_concept_label(value):
    """Extract a display label from a DCAT-US 3.0 Concept string or object."""
    if isinstance(value, str):
        return value if value else "NONE"
    if isinstance(value, dict):
        for field in ("prefLabel", "@id", "altLabel"):
            candidate = value.get(field)
            if isinstance(candidate, str) and candidate:
                return candidate
    return "NONE"


def extract_restrictions(value):
    """Extract restrictionStatus labels from accessRestriction or useRestriction."""
    labels = []
    for item in as_list(value):
        if isinstance(item, dict):
            labels.append(extract_concept_label(item.get("restrictionStatus")))
    return labels


def extract_cui_restriction(value):
    """Format a DCAT-US 3.0 CUIRestriction object into a display string."""
    if not isinstance(value, dict):
        return None
    banner = value.get("cuiBannerMarking") or ""
    indicator = value.get("designationIndicator") or ""
    if banner and indicator:
        return "{0} ({1})".format(banner, indicator)
    if banner:
        return banner
    if indicator:
        return indicator
    return "NONE"


def extract_described_by_urls(value):
    """Return (field, url) pairs from a DCAT-US 3.0 describedBy Distribution."""
    if not isinstance(value, dict):
        return []
    urls = []
    for field in ("downloadURL", "accessURL"):
        candidate = value.get(field)
        if isinstance(candidate, str) and candidate:
            urls.append((field, candidate))
    return urls
