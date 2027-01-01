import json
import time
from collections import defaultdict

import click
import requests

from .affinity import affinity
from .dcat import as_list
from .dcat import detect_schema
from .dcat import extract_contacts
from .dcat import extract_cui_restriction
from .dcat import extract_described_by_urls
from .dcat import extract_identifier
from .dcat import extract_landing_page_url
from .dcat import extract_restrictions
from .dcat import SCHEMA_V1_1
from .dcat import SCHEMA_V3_0


def make_contact(contact):
    return extract_contacts(contact)[0]


class Analyzer(object):
    """Analyze data.json objects for quality."""

    def __init__(self, verbose=False, link_check=False, schema="auto"):
        self.by_identifier = defaultdict(list)
        self.by_title = defaultdict(list)
        self.keyword_counts = defaultdict(int)
        self.by_publisher = defaultdict(list)
        self.license_counts = defaultdict(int)
        self.program_counts = defaultdict(int)
        self.bureau_counts = defaultdict(int)
        self.contact_counts = defaultdict(int)
        self.access_level_counts = defaultdict(int)
        self.access_restriction_counts = defaultdict(int)
        self.use_restriction_counts = defaultdict(int)
        self.cui_restriction_counts = defaultdict(int)
        self.dataset_locations = {}
        self.n_dataset_series = 0
        self.n_services = 0
        self.messages = []
        self.link_check = link_check
        self.verbose = verbose
        self.schema_option = schema
        self.schema = None

    def analyze(self, dj):
        """Analyze a data.json object"""
        self.schema = (
            detect_schema(dj) if self.schema_option == "auto" else self.schema_option
        )
        datasets = as_list(dj.get("dataset"))
        series_list = (
            as_list(dj.get("datasetSeries")) if self.schema == SCHEMA_V3_0 else []
        )
        services = as_list(dj.get("service")) if self.schema == SCHEMA_V3_0 else []

        series_members = []
        for s_idx, series in enumerate(series_list):
            if not isinstance(series, dict):
                continue
            members = as_list(series.get("seriesMember"))
            for m_idx, member in enumerate(members):
                if isinstance(member, dict):
                    series_members.append(
                        (member, "series {0} member {1}".format(s_idx, m_idx))
                    )

        self.n_dataset_series = len(series_list)
        self.n_services = len(services)

        all_datasets = [(ds, str(idx), "dataset") for idx, ds in enumerate(datasets)]
        all_datasets.extend(
            (member, label, "seriesMember") for member, label in series_members
        )
        n_datasets = len(all_datasets)
        n_distributions = sum(
            len(as_list(ds.get("distribution"))) for ds, _, _ in all_datasets
        )

        # check for "ED CKAN" scraped metadata additions

        self.msg("Analysis of", dj.get("@id", "<missing @id>"))
        if self.schema == SCHEMA_V3_0:
            self.msg("Schema: DCAT-US 3.0")
        self.msg(n_datasets, "datasets", indent=1)
        self.msg(n_distributions, "distributions", indent=1)
        if self.schema == SCHEMA_V3_0:
            self.msg(self.n_dataset_series, "dataset series", indent=1)
            self.msg(self.n_services, "data services", indent=1)
        self.nl()

        if "source" in dj or "collection" in dj:
            n_sources = len(dj.get("source", []))
            n_collections = len(dj.get("collection", []))

            self.msg("Enhanced scraping metadata")
            self.msg(n_sources, "sources", indent=1)
            self.msg(n_collections, "collections", indent=1)
            self.nl()

        with click.progressbar(
            all_datasets, length=n_datasets, label="Analyzing datasets"
        ) as bar:
            for dataset, label, location in bar:
                self.analyze_dataset(dataset, label, location=location)

        if services:
            with click.progressbar(
                enumerate(services), length=len(services), label="Analyzing services"
            ) as bar:
                for index, service in bar:
                    self.analyze_service(service, str(index))

    def _record_restrictions(self, obj):
        for status in extract_restrictions(obj.get("accessRestriction")):
            self.access_restriction_counts[status] += 1
        for status in extract_restrictions(obj.get("useRestriction")):
            self.use_restriction_counts[status] += 1
        cui = extract_cui_restriction(obj.get("cuiRestriction"))
        if cui is not None:
            self.cui_restriction_counts[cui] += 1

    def analyze_dataset(self, ds, label, location="dataset"):
        title = ds["title"]
        identifier = extract_identifier(ds.get("identifier"))
        license = ds.get("license") or "NONE"
        self.license_counts[license] += 1
        program = as_list(ds.get("programCode")) or ["NONE"]
        self.program_counts[tuple(program)] += 1
        bureau = as_list(ds.get("bureauCode")) or ["NONE"]
        self.bureau_counts[tuple(bureau)] += 1
        access_level = ds.get("accessLevel") or "NONE"
        self.access_level_counts[access_level] += 1
        for contact in extract_contacts(ds.get("contactPoint")):
            self.contact_counts[tuple(contact)] += 1
        self._record_restrictions(ds)
        self.dataset_locations[id(ds)] = location
        self.by_identifier[identifier].append(ds)
        self.by_title[title].append(ds)
        publisher = ds.get("publisher")
        if publisher:
            self.publish(ds, publisher)

        if self.verbose:
            self.msg("Dataset", label, title)

        landing_page = extract_landing_page_url(ds.get("landingPage"))
        if landing_page and self.link_check:
            landing_page_check = self.check(landing_page)
            if landing_page_check:
                self.msg(
                    "Dataset", label, title, "- landingPage check", landing_page_check
                )

        if self.link_check and self.schema == SCHEMA_V3_0:
            for field, url in extract_described_by_urls(ds.get("describedBy")):
                url_check = self.check(url)
                if self.verbose:
                    self.msg(
                        "describedBy",
                        field,
                        url,
                        url_check if url_check else "OK",
                        indent=1,
                    )
                if url_check:
                    self.msg("Dataset", label, title, "- describedBy check", url_check)

        for keyword in as_list(ds.get("keyword")):
            self.keyword_counts[keyword] += 1
        self.analyze_distributions(ds, label)

    def analyze_service(self, svc, label):
        title = svc.get("title") or "<untitled service>"
        for contact in extract_contacts(svc.get("contactPoint")):
            self.contact_counts[tuple(contact)] += 1
        self._record_restrictions(svc)
        for keyword in as_list(svc.get("keyword")):
            self.keyword_counts[keyword] += 1
        publisher = svc.get("publisher")
        if publisher:
            self.publish(svc, publisher)
        license = svc.get("license")
        if license:
            self.license_counts[license] += 1

        if self.verbose:
            self.msg("DataService", label, title)

        if self.link_check:
            url_checks = []
            for url in as_list(svc.get("endpointURL")):
                if isinstance(url, str) and url:
                    url_check = self.check(url)
                    if self.verbose:
                        self.msg(
                            "endpointURL",
                            url,
                            url_check if url_check else "OK",
                            indent=1,
                        )
                    if url_check:
                        url_checks.append(url_check)
            desc_url = svc.get("endpointDescription")
            if isinstance(desc_url, str) and desc_url:
                url_check = self.check(desc_url)
                if self.verbose:
                    self.msg(
                        "endpointDescription",
                        desc_url,
                        url_check if url_check else "OK",
                        indent=1,
                    )
                if url_check:
                    url_checks.append(url_check)
            if not self.verbose and url_checks:
                self.msg("DataService", label, title, "has endpoint problems:")
                for url_check in url_checks:
                    self.msg(url_check, indent=1)

    def analyze_distributions(self, ds, label):
        url_checks = []
        for d in as_list(ds.get("distribution")):
            if self.verbose:
                # sigh
                title = d.get("title", d.get("Title", ""))
                self.msg("Distribution", title, indent=1)
            for k in ["downloadURL", "accessURL"]:
                if k in d and isinstance(d[k], str):
                    url = d[k]
                    if self.link_check:
                        url_check = self.check(url)
                        if self.verbose:
                            self.msg(k, url, url_check if url_check else "OK", indent=2)
                        if url_check:
                            url_checks.append(url_check)
                    elif self.verbose:
                        self.msg(k, url, indent=2)
            if self.link_check and self.schema == SCHEMA_V3_0:
                for field, url in extract_described_by_urls(d.get("describedBy")):
                    url_check = self.check(url)
                    if self.verbose:
                        self.msg(
                            "describedBy",
                            field,
                            url,
                            url_check if url_check else "OK",
                            indent=2,
                        )
                    if url_check:
                        url_checks.append(url_check)
        if not self.verbose and url_checks:
            self.msg("Dataset", label, ds["title"], "has distribution problems:")
            for url_check in url_checks:
                self.msg(url_check, indent=1)

    def print_messages(self):
        for m in self.messages:
            print(m)

    def print_report(self):
        """Write an analysis report to stdout."""

        self.print_messages()
        self.report_duplicate_ids()
        self.report_duplicate_titles()
        self.report_questionable_keywords()
        self.report_counts()

    def report_duplicate_ids(self):
        print("Duplicate Identifiers")
        for identifier, ds in sorted(
            self.by_identifier.items(), key=lambda item: item[0]
        ):
            if len(ds) > 1:
                print("  Identifer:", identifier)
                locations = {self.dataset_locations.get(id(d), "dataset") for d in ds}
                if self.schema == SCHEMA_V3_0 and len(locations) > 1:
                    print("    (conflict: present in both dataset and datasetSeries)")
                for d in ds:
                    if self.schema == SCHEMA_V3_0:
                        loc = self.dataset_locations.get(id(d), "dataset")
                        print("    Dataset [{0}]: {1}".format(loc, d["title"]))
                    else:
                        print("    Dataset:", d["title"])
        print("")

    def report_duplicate_titles(self):
        print("Duplicate Titles")
        for title, ds in sorted(self.by_title.items(), key=lambda item: item[0]):
            n_dups = len(ds)
            if n_dups > 1:
                print("  ", title, "[{} duplicates]".format(n_dups))
        print("")

    def report_questionable_keywords(self):
        def is_latin1(s):
            try:
                s.encode("latin-1")
                return True
            except Exception:
                return False

        print("Questionable Keywords")
        for keyword in sorted(self.keyword_counts.keys()):
            if len(keyword.split(" ")) > 6:
                print('  "{0}" - contains too many words?'.format(keyword))
            elif len(keyword) > 64:
                print('  "{0}" - too long?'.format(keyword))
            if '"' in keyword:
                print('  "{0}" - contains a double quote'.format(keyword))
            if not is_latin1(keyword):
                print('  "{0}" - contains non Latin-1 characters'.format(keyword))
        print("")

    def _has_non_default_values(self, counts, default):
        return any(key != default for key in counts)

    def report_counts(self):
        print("Keyword counts")
        for keyword in sorted(self.keyword_counts.keys(), key=lambda k: k.casefold()):
            print('  "{0}" {1}'.format(keyword, self.keyword_counts[keyword]))
        print("")

        print("License counts")
        for license in sorted(self.license_counts.keys()):
            print("  {0} {1}".format(license, self.license_counts[license]))
        print("")

        show_v1_fields = self.schema != SCHEMA_V3_0
        if show_v1_fields or self._has_non_default_values(
            self.program_counts, ("NONE",)
        ):
            print("Program counts")
            for program in sorted(self.program_counts.keys()):
                print(
                    "  {0} {1}".format(", ".join(program), self.program_counts[program])
                )
            print("")

        if show_v1_fields or self._has_non_default_values(
            self.bureau_counts, ("NONE",)
        ):
            print("Bureau counts")
            for bureau in sorted(self.bureau_counts.keys()):
                print("  {0} {1}".format(", ".join(bureau), self.bureau_counts[bureau]))
            print("")

        if show_v1_fields or self._has_non_default_values(
            self.access_level_counts, "NONE"
        ):
            print("Access Level counts")
            for access_level in sorted(self.access_level_counts.keys()):
                print(
                    "  {0} {1}".format(
                        access_level, self.access_level_counts[access_level]
                    )
                )
            print("")

        if self.schema == SCHEMA_V3_0:
            if self.access_restriction_counts:
                print("Access Restriction counts")
                for status in sorted(self.access_restriction_counts.keys()):
                    print(
                        "  {0} {1}".format(
                            status, self.access_restriction_counts[status]
                        )
                    )
                print("")

            if self.use_restriction_counts:
                print("Use Restriction counts")
                for status in sorted(self.use_restriction_counts.keys()):
                    print(
                        "  {0} {1}".format(status, self.use_restriction_counts[status])
                    )
                print("")

            if self.cui_restriction_counts:
                print("CUI Restriction counts")
                for cui in sorted(self.cui_restriction_counts.keys()):
                    print("  {0} {1}".format(cui, self.cui_restriction_counts[cui]))
                print("")

        print("Contact Point counts")
        for contact in sorted(self.contact_counts.keys()):
            print("  {0} {1}".format(" ".join(contact), self.contact_counts[contact]))
        print("")

        print("Publisher counts")
        for publisher, ds in sorted(
            self.by_publisher.items(), key=lambda item: item[0]
        ):
            print("  {0} {1}".format(" > ".join(publisher), len(ds)))
        print("")

    def msg(self, *s, **kwargs):
        indent = kwargs.get("indent", 0)
        self.messages.append(("  " * indent) + " ".join(str(s0) for s0 in s))

    def nl(self):
        self.messages.append("")

    def check(self, url):
        time.sleep(0.5)
        try:
            r = requests.head(url, timeout=15.0)
            if not r.ok:
                return "{0} - HTTP ERROR {1}".format(url, r.status_code)
            else:
                return None
        except requests.exceptions.SSLError:
            return None
        except requests.exceptions.Timeout:
            return "{0} - REQUEST TIMEOUT".format(url)
        except requests.exceptions.ConnectionError:
            return "{0} - CONNECTION TIMEOUT".format(url)

    def publisher_path(self, publisher):
        # this shouldn't happen, but I've found some data.json in the world
        # where publishers are strings :-(
        if isinstance(publisher, str):
            return [publisher]
        sub_organizations = publisher.get("subOrganizationOf", None)
        name = publisher["name"]
        if not sub_organizations:
            return [name]
        else:
            return [name] + self.publisher_path(sub_organizations)

    def publish(self, ds, publisher):
        path = tuple(reversed(self.publisher_path(publisher)))
        self.by_publisher[path].append(ds)


@click.command()
@click.option(
    "--verbose", is_flag=True, help="Show more details about datasets and distributions"
)
@click.option(
    "--link-check",
    is_flag=True,
    help="Check dataset landing page and distribution URLs",
)
@click.option(
    "--keyword-cluster",
    is_flag=True,
    help="Enable (VERY) experimental keyword clustering."
    "  Not great, and slow for large # of keywords.",
)
@click.option("--no-verify", is_flag=True, help="Disable SSL verification")
@click.option("--url", help="URL to data.json endpoint")
@click.option(
    "--schema",
    type=click.Choice(["auto", SCHEMA_V1_1, SCHEMA_V3_0]),
    default="auto",
    show_default=True,
    help="DCAT-US schema version to use when analyzing data.json",
)
@click.option(
    "-f",
    "--file",
    "file_",
    type=click.File("r"),
    help="Path to local data.json format file",
)
def main(url, file_, verbose, link_check, keyword_cluster, no_verify, schema):
    # must have URL or file, but not both
    if not (url or file_):
        raise click.ClickException("must specify either --url or --file")
    if url and file_:
        raise click.ClickException("can't specify both --url and --file")

    dj = {}

    if url:
        resp = requests.get(url, verify=not no_verify)
        resp.raise_for_status()
        dj = resp.json()
    if file_:
        dj = json.load(file_)

    analyzer = Analyzer(verbose=verbose, link_check=link_check, schema=schema)
    analyzer.analyze(dj)
    analyzer.print_report()

    if keyword_cluster:
        print("Keyword Clusters")
        clusters = affinity(analyzer.keyword_counts)
        for exemplar in sorted(clusters.keys()):
            print('  {0}: "{1}"'.format(exemplar, '", "'.join(clusters[exemplar])))
        print("")


if __name__ == "__main__":
    main()
