"""Keep the latest MOH view attributed, period-matched and resilient to failed updates."""

from copy import deepcopy

import pytest

from src import moh_surveillance as moh


def notification_page(malaria_row):
    return """NOTIFIKASI PENYAKIT BERJANGKIT YANG DILAPORKAN DARI ME 13 - ME 25
    BAGI TAHUN 2025 DAN 2026
        2026                      2025
        ME13 - 17 ME 18 - 21 ME 22 - 25 ME 13- 17 ME 18 - 21 ME 22 - 25
    """ + malaria_row + """
    Notifikasi berdasarkan Daftar Kes.
    Data yang dilaporkan adalah data yang disahkan pada 1 Julai 2026.
    """


def test_2026_official_window_order_and_reconciliation():
    issue = moh.Issue(2026, 2, "https://www.moh.gov.my/example.pdf")
    page = notification_page("MALARIA     208   258   237   703   219   239   241   699")
    rows = moh.parse_notification_page(page, issue, 11)
    assert [(row["start"], row["end"]) for row in rows[:3]] == [(13, 17), (18, 21), (22, 25)]
    assert [row["cases"] for row in rows if row["year"] == 2026] == [208, 258, 237]
    assert [row["cases"] for row in rows if row["year"] == 2025] == [219, 239, 241]
    assert all(row["confirmed"] == "2026-07-01" for row in rows)
    bad = page.replace("703", "704")
    with pytest.raises(moh.BulletinError, match="reconciled"):
        moh.parse_notification_page(bad, issue, 11)


def test_overlap_is_rejected_and_older_issue_cannot_replace_a_window():
    baseline = moh.read_bundle()
    record = baseline["periods"][-1]
    data = {"periods": [{**record, "start": record["start"] - 1}], "regions": []}
    with pytest.raises(moh.BulletinError, match="overlaps"):
        moh.merge_snapshot(baseline, data)
    data["periods"] = [{**record, "issue": 1, "cases": 1}]
    assert moh.merge_snapshot(baseline, data) == baseline


def test_official_link_restrictions_and_discovery():
    pdf = moh.PDF_DIR + "BULETIN_EPIDEMIOLOGI_BIL.32026.pdf"
    urls = (pdf, f"https://example.org{pdf}", f"http://www.moh.gov.my{pdf}", f"/other/{pdf.split('/')[-1]}")
    html = "".join(f'<a href="{path}">download</a>' for path in urls)
    issues = moh.issue_links(html)
    assert len(issues) == 1 and (issues[0].number, issues[0].year) == (3, 2026)


def test_unavailable_source_keeps_the_verified_snapshot(monkeypatch):
    baseline = deepcopy(moh.read_bundle())
    def unavailable(*args):
        raise OSError("offline")
    monkeypatch.setattr(moh, "download", unavailable)
    data, timestamp, verified, messages = moh.refresh_snapshot()
    assert data == baseline and timestamp.utcoffset().total_seconds() == 8 * 3600
    assert not verified and messages
    assert sum(row["cases"] for row in data["periods"] if row["year"] == 2026) == 1293
    assert data["regions"][0]["end"] == 12
    assert sum(row["cases"] for row in data["regions"][0]["regions"]) == 590


def test_discovered_issue_extends_the_verified_report_without_replacing_state_data(monkeypatch):
    baseline = moh.read_bundle()
    pdf = moh.PDF_DIR + "BULETIN_EPIDEMIOLOGI_BIL.32026.pdf"
    page = notification_page("MALARIA     10    20    30    60    15    25    35    75")
    for old, new in (("13 - ME 25", "26 - ME 38"), ("13 - 17", "26 - 29"), ("13- 17", "26- 29"),
                     ("18 - 21", "30 - 34"), ("22 - 25", "35 - 38")):
        page = page.replace(old, new)

    def source(url, limit):
        if url == moh.INDEX_URL:
            return f'<a href="{pdf}">New issue</a>'.encode()
        return b"new official bulletin test fixture"

    def parsed(body, issue):
        assert issue.number == 3
        return {"periods": moh.parse_notification_page(page, issue, 11), "regions": []}

    monkeypatch.setattr(moh, "download", source)
    monkeypatch.setattr(moh, "parse_bulletin", parsed)
    result, _, verified, messages = moh.refresh_snapshot()
    assert verified == ["3/2026"] and not messages
    assert result["regions"] == baseline["regions"]
    current = [row for row in result["periods"] if row["year"] == 2026]
    assert (current[-1]["end"], sum(row["cases"] for row in current)) == (38, 1353)
