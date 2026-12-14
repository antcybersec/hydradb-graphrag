"""Unit tests for the parts that run in code: date parsing, publisher matching, refusal detection, scoring."""
from datetime import date

from hp.agent import Agent, parse_dates
from hp.corpus import articles, chunk_text, make_samples, questions
from hp.graph import pub_id, publisher_aliases
from hp.score import has_intersection, official, strict


def _agent() -> Agent:
    a = Agent(None)
    for s in {x["source"] for x in articles()}:
        a.pub_name[pub_id(s)] = s
        for al in [s, *publisher_aliases(s)]:
            a.alias_to_pub.setdefault(al.lower(), pub_id(s))
    return a


def test_dates():
    assert parse_dates("the TechCrunch report on October 7, 2023 and the one on Oct. 30") == [
        date(2023, 10, 7), date(2023, 10, 30)]
    assert parse_dates("published on September 28th") == [date(2023, 9, 28)]
    assert parse_dates("no dates here") == []


def test_publisher_aliases():
    assert "Fox News" not in publisher_aliases("FOX News - Health")  # case kept from the feed title
    assert "FOX News" in publisher_aliases("FOX News - Health")
    assert "Cnbc" in publisher_aliases("Cnbc | World Business News Leader")
    assert "Guardian" in publisher_aliases("The Guardian")


def test_match_publishers_counts_mentions():
    a = _agent()
    got = dict(a.match_publishers("Did TechCrunch and The Verge agree, and did another TechCrunch article?"))
    assert got[pub_id("TechCrunch")] == 2 and got[pub_id("The Verge")] == 1


def test_longest_alias_wins():
    a = _agent()
    got = dict(a.match_publishers("a report from The Independent - Life and Style on December 6"))
    assert pub_id("The Independent - Life and Style") in got


def test_absent_outlets():
    a = _agent()
    assert a.absent_outlets("an article from The Wall Street Journal and a CNN report") == ["CNN", "The Wall Street Journal"]
    assert a.absent_outlets("the TechCrunch article and the November report") == []


def test_official_metric_is_verbatim_and_lenient():
    assert has_intersection("sam altman", "sam bankman-fried")  # shares "sam": counted correct officially
    assert official("Yes, and no", "no")


def test_strict_metric():
    assert strict("No", "no") and strict("Sam Bankman-Fried.", "Sam Bankman-Fried")
    assert strict("Insufficient information", "Insufficient information.")
    assert not strict("Sam Altman", "Sam Bankman-Fried")
    assert strict("The Guardian", "Guardian")


def test_chunking_overlap():
    words = " ".join(str(i) for i in range(450))
    cs = chunk_text(words, 200, 40)
    assert cs[0].split()[-40:] == cs[1].split()[:40] and len(cs) == 3


def test_samples_are_disjoint_and_stable():
    s1 = make_samples()
    s2 = make_samples()
    assert s1 == s2
    assert not set(s1["dev"]) & set(s1["eval"])
    assert len(s1["eval"]) == 300 and len(questions()) == 2556
