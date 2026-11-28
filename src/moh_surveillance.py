"""Read published malaria notification windows from Malaysia's MOH bulletin index."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
import json
import re
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

import pdfplumber
from pdfminer.pdfexceptions import PDFException
from pdfminer.psparser import PSException

from src.locations import ADM1

INDEX_URL = ("https://www.moh.gov.my/penerbitan-dan-laporan/buletin-rujukan/buletin/"
             "senarai-buletin/buletin-epidemiologi-bahagian-kawalan-penyakit-4")
BUNDLE_PATH = Path(__file__).resolve().parents[1] / "data/processed/moh_notifications.json"
MYT = timezone(timedelta(hours=8))
PDF_DIR = "/images/04-penerbitan/buletin/epidemiologi/"
ISSUE_PATTERN = re.compile(r"BIL[._\s-]*(\d{1,2})[._\s-]*(20\d{2})(?:[._-][^/]*)?\.pdf$", re.I)
BOUNDS = r"ME\s*(\d{1,2})\s*[-–]\s*(?:ME\s*)?(\d{1,2})"
MALAY_MONTHS = ("Januari", "Februari", "Mac", "April", "Mei", "Jun", "Julai",
                "Ogos", "September", "Oktober", "November", "Disember")
STATE_NAMES = {**{state.upper(): state for state in ADM1},
               "WPKL": "Kuala Lumpur", "WP LABUAN": "Labuan", "WP PUTRAJAYA": "Putrajaya"}


@dataclass(frozen=True)
class Issue:
    year: int
    number: int
    url: str


class BulletinError(ValueError):
    """A source could not be read or verified."""


def official_url(url):
    parsed = urlsplit(url)
    return parsed.scheme == "https" and parsed.netloc in {"www.moh.gov.my", "moh.gov.my"}


class OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not official_url(newurl):
            raise BulletinError("MOH redirected the request outside its official website.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url, byte_limit):
    if not official_url(url):
        raise BulletinError("The download is outside the official MOH website.")
    request = Request(url, headers={"User-Agent": "MalariaGuard-MY surveillance dashboard"})
    with build_opener(OfficialRedirect).open(request, timeout=7) as response:
        body = response.read(byte_limit + 1)
    if len(body) > byte_limit:
        raise BulletinError("The MOH download exceeded the size limit.")
    return body


class IssueLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.issues = {}

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href")
        if not href:
            return
        url = urljoin(INDEX_URL, href)
        path = urlsplit(url).path
        match = ISSUE_PATTERN.search(path) if official_url(url) and path.startswith(PDF_DIR) else None
        if match:
            number, year = map(int, match.groups())
            if 2026 <= year <= datetime.now(MYT).year:
                self.issues[year, number] = Issue(year, number, url)


def issue_links(html):
    parser = IssueLinks()
    parser.feed(html)
    return [parser.issues[key] for key in sorted(parser.issues)]


def valid_partition(windows, start, end):
    return (bool(windows) and windows[0][0] == start and windows[-1][1] == end
            and all(1 <= a <= b <= 53 for a, b in windows)
            and all(prev[1] + 1 == nxt[0] for prev, nxt in zip(windows, windows[1:])))


def confirmed_date(text):
    match = re.search(r"DATA YANG DISAHKAN PADA\s+(\d{1,2})\s+([A-Z]+)\s+(20\d{2})", text)
    if not match:
        return None
    day, month_name, year = match.groups()
    try:
        month = [name.upper() for name in MALAY_MONTHS].index(month_name) + 1
        return date(int(year), month, int(day)).isoformat()
    except ValueError:
        return None


def parse_notification_page(text, issue, page):
    upper = text.upper()
    title = re.search(r"NOTIFIKASI PENYAKIT BERJANGKIT YANG DILAPORKAN DARI\s*" + BOUNDS,
                      " ".join(upper.split()))
    if not title:
        return []
    if not re.search(r"DAFTAR\s+KES", upper):
        raise BulletinError("The notification table does not identify the case register.")
    start, end = map(int, title.groups())
    years = re.search(r"^\s*(20\d{2})[ \t]{4,}(20\d{2})[ \t]*$", upper, re.M)
    week_line = next((line for line in upper.splitlines()
                      if len(re.findall(BOUNDS, line)) >= 2), "")
    labels = [tuple(map(int, match)) for match in re.findall(BOUNDS, week_line)]
    if not years or set(map(int, years.groups())) != {issue.year, issue.year - 1}:
        raise BulletinError("The notification table has unrecognised year columns.")
    if len(labels) % 2 or not valid_partition(labels[:len(labels)//2], start, end):
        raise BulletinError("The notification table has unrecognised week columns.")
    n = len(labels) // 2
    if labels[:n] != labels[n:]:
        raise BulletinError("The comparison years use different week ranges.")
    malaria = re.findall(r"^\s*MALARIA[ \t]+([\d, \t]+)$", upper, re.M)
    if len(malaria) != 1:
        raise BulletinError("The notification table does not contain one readable malaria row.")
    counts = [int(value.replace(",", "")) for value in malaria[0].split()]
    if len(counts) != 2 * (n + 1) or sum(counts[:n]) != counts[n] or sum(counts[n+1:-1]) != counts[-1]:
        raise BulletinError("The published malaria subtotals could not be reconciled.")
    stamp = confirmed_date(upper)
    return [
        dict(year=year, start=a, end=b, cases=counts[offset + index], issue=issue.number, issue_year=issue.year,
             source=issue.url, page=page, confirmed=stamp)
        for year, offset in zip(map(int, years.groups()), (0, n + 1))
        for index, (a, b) in enumerate(labels[:n])
    ]


def parse_state_page(text, issue, page):
    upper = text.upper()
    heading = re.search(r"KES MALARIA MENGIKUT JENIS DARI TAHUN ME\s*0?1\s+SEHINGGA\s+ME\s*(\d{1,2})\s*/\s*(20\d{2})",
                        " ".join(upper.split()))
    if not heading:
        return None
    end, year = map(int, heading.groups())
    if year != issue.year or not 1 <= end <= 53:
        return None
    rows, national = {}, None
    for line in upper.splitlines():
        match = re.fullmatch(r"\s*([A-Z ]+?)\s+(\d+(?:[ \t]+\d+){6})\s*", line)
        if not match:
            continue
        name, values = match.groups()
        cell = list(map(int, values.split()))
        if name.strip() == "JUMLAH":
            national = cell
            break
        state = STATE_NAMES.get(" ".join(name.split()))
        if state and state not in rows and sum(cell[:4]) == cell[4] and sum(cell[4:6]) == cell[6]:
            rows[state] = cell
    if set(ADM1) - {"Putrajaya"} <= rows.keys() and national:
        if [sum(row[i] for row in rows.values()) for i in range(7)] == national:
            return dict(year=year, start=1, end=end, regions=[
                dict(region=state, human=cell[4], zoonotic=cell[5], cases=cell[6]) for state, cell in rows.items()
            ], source=issue.url, page=page, issue=issue.number, issue_year=issue.year)
    return None


def parse_bulletin(pdf_bytes, issue):
    periods, regions = [], []
    with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
        if not 1 <= len(pdf.pages) <= 45:
            raise BulletinError("The PDF has an unexpected number of pages.")
        for index, page in enumerate(pdf.pages, 1):
            plain = " ".join((page.extract_text() or "").upper().split())
            if "NOTIFIKASI PENYAKIT BERJANGKIT YANG DILAPORKAN DARI" in plain:
                periods.extend(parse_notification_page(page.extract_text(layout=True), issue, index))
            if "KES MALARIA MENGIKUT JENIS DARI TAHUN" in plain:
                parsed = parse_state_page(page.extract_text(layout=True), issue, index)
                if parsed:
                    regions.append(parsed)
    if not periods:
        raise BulletinError("No supported national malaria notification table was found.")
    return {"periods": periods, "regions": regions, "checksums": {issue.url: sha256(pdf_bytes).hexdigest()}}


def read_bundle():
    return json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))


def merge_snapshot(base, incoming):
    windows = {(row["year"], row["start"], row["end"]): row for row in base["periods"]}
    for row in incoming["periods"]:
        key = (row["year"], row["start"], row["end"])
        if any(year == key[0] and start <= key[2] and end >= key[1] and (year, start, end) != key
               for year, start, end in windows):
            raise BulletinError("A new reporting window overlaps the verified data.")
        if key not in windows or (row["issue_year"], row["issue"]) >= (windows[key]["issue_year"], windows[key]["issue"]):
            windows[key] = row
    snapshots = {(row["year"], row["end"]): row for row in base["regions"]}
    for row in incoming["regions"]:
        key = (row["year"], row["end"])
        if key not in snapshots or (row["issue_year"], row["issue"]) >= (snapshots[key]["issue_year"], snapshots[key]["issue"]):
            snapshots[key] = row
    return {"periods": [windows[key] for key in sorted(windows)],
            "regions": [snapshots[key] for key in sorted(snapshots)],
            "checksums": {**base.get("checksums", {}), **incoming.get("checksums", {})}}


def refresh_snapshot():
    """Check recent official issues, returning only reconciled tables and a status."""
    checked = datetime.now(MYT)
    data = read_bundle()
    verified = []
    messages = []
    try:
        issues = issue_links(download(INDEX_URL, 2_000_000).decode("utf-8"))
        if not issues:
            raise BulletinError("No supported MOH issue links were found.")
    except (OSError, UnicodeError, BulletinError):
        return data, checked, verified, ["The official bulletin index could not be checked."]
    issues = issues[-4:]
    with ThreadPoolExecutor(max_workers=2) as workers:
        jobs = [(issue, workers.submit(download, issue.url, 12_000_000)) for issue in issues]
        for issue, job in jobs:
            try:
                body = job.result()
                if data.get("checksums", {}).get(issue.url) != sha256(body).hexdigest():
                    data = merge_snapshot(data, parse_bulletin(body, issue))
            except (OSError, ValueError, KeyError, TypeError, PDFException, PSException):
                messages.append(f"Issue {issue.number}/{issue.year} could not be automatically verified.")
            else:
                verified.append(f"{issue.number}/{issue.year}")
    return data, checked, verified, messages
