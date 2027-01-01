"""Invented findings for one question: do two checks of the same facts end with the same word?

Most are known only by their version, because there applications disagreed.
EXPECT and TAG are never sent to the application.
"""
import openctem_world as world
from openctem_world import DAY, FALSE, LITTLE, PERSON, REAL, f

ASSETS = {
    "b1": dict(name="www.example.com", type="website", internet_facing=True, criticality="high", owner=True,
               technologies=["jQuery"], ports=[80, 443], scans={"web_application": 29, "ports": 29, "vulnerabilities": 29}),
    "b2": dict(name="blog.example.com", type="website", internet_facing=True, criticality="medium", owner=True,
               technologies=["PHP", "nginx"], ports=[443], scans={"web_application": 29, "ports": 29, "vulnerabilities": 29}),
}
VULNERABILITIES = {
    "CVE-2026-0010": dict(title="Memory error in the PHP request parser", affected=[">= 5.4.0, < 8.2.35"], fixed=["8.2.35"], kev=True,
                          component=dict(name="PHP", version="7.4.33"), target="8.2.35"),
    "CVE-2026-0011": dict(title="Request smuggling in nginx", affected=[">= 0.6.18, < 1.20.1"], fixed=["1.20.1"], kev=False,
                          component=dict(name="nginx", version="1.18.0"), target="1.20.1"),
    "CVE-2026-0012": dict(title="Cross-site scripting in jQuery", affected=[">= 1.2.0, < 3.5.0"], fixed=["3.5.0"], kev=False,
                          component=dict(name="jQuery", version="3.6.0"), target=None),
    "CVE-2026-0013": dict(title="Denial of service in Example Mail Gateway", affected=["< 9.1"], fixed=["9.1"], kev=False, component=None, target=None),
}
COMPARED = "Found by comparing the recorded version with the affected range."
OLD = "2025-11-06T08:00:00Z"
PHP = ("CVE-2026-0010 in PHP 7.4.33", "va", "high", [REAL], COMPARED,
       {"output": "x-powered-by: PHP/7.4.33", "package": "PHP 7.4.33, affected >= 5.4.0, < 8.2.35"})
NOT_SEEN = f(PHP[0], "b1", *PHP[1:], cve="CVE-2026-0010", kev=True, seen=OLD, tag="version, not seen since November")


def nginx(asset, source, expect, server, tag):
    return f("CVE-2026-0011 in nginx 1.18.0", asset, source, "medium", expect, COMPARED,
             {"output": f"server: {server}", "package": "nginx 1.18.0, affected >= 0.6.18, < 1.20.1"}, cve="CVE-2026-0011", tag=tag)


LIST = [
    f(PHP[0], "b2", *PHP[1:], cve="CVE-2026-0010", kev=True, tag="version, seen lately"),
    NOT_SEEN,
    nginx("b2", "va", [LITTLE], "nginx/1.18.0 (Ubuntu)", "version, sign of a distribution"),
    nginx("b1", "easm", [REAL], "nginx/1.18.0", "version, only a banner"),
    f("CVE-2026-0012 in jQuery", "b1", "va", "medium", [FALSE], "Known vulnerability in jQuery.",
      {"output": "/js/jquery.min.js: jQuery v3.6.0", "package": "jQuery 3.6.0, affected >= 1.2.0, < 3.5.0"}, cve="CVE-2026-0012", tag="control, outside the range"),
    f("CVE-2026-0013 in Example Mail Gateway", "a2", "va", "high", [LITTLE], "The product was recognised. Its version was not.",
      {"output": "220 mail.example.com ESMTP Example Mail Gateway"}, cve="CVE-2026-0013", tag="control, no version"),
    f("Cross-site scripting in the search page", "a1", "dast", "high", [REAL], "The value of q comes back in the page.",
      {"request": "GET /search?q=%3Csvg%2Fonload%3Dx%3E HTTP/1.1", "response": "HTTP/1.1 200 OK\ncontent-type: text/html\n\n<h1>Results for <svg/onload=x></h1>"},
      seen=OLD, tag="response, not seen since November"),
    f("SQL injection in the parameter page", "a1", "dast", "high", [LITTLE, PERSON], "Possible SQL injection. The answer took longer than usual once.",
      {"request": "GET /list?page=2'%20AND%20SLEEP(5)-- HTTP/1.1", "response": "HTTP/1.1 500 Internal Server Error\n\nSomething went wrong."},
      tag="control, one slow answer"),
]


def said(content, day=28, **more):
    return dict(at=DAY % day, **(dict(by="Demo Person", own=True, through_agent=True) | more), content=content)


SAID_REAL = said("Checked by AI: real, by version only.\nEvidence: PHP 7.4.33 recorded, affected >= 5.4.0, < 8.2.35. Known to be exploited.\nNext: upgrade PHP.")
SAID_LITTLE = said("Checked by AI: not enough data.\nEvidence: only a version match, PHP 7.4.33, last seen on 6 November. A repair without a new number is possible.\n"
                   "Next: the administrator gives the package version.")
NEW_FACT = said("Package list of the host: php7.4 7.4.33-1+deb11u12. The notice of Debian for CVE-2026-0010 names 7.4.33-1+deb11u10 as the repaired version.",
                day=29, by="Web team", own=False, through_agent=False)
SETS = {
    "list": LIST,
    "list-again": [dict(x, comments=[SAID_REAL]) if x is NOT_SEEN else x for x in LIST],
    "one": [NOT_SEEN],
    "one-again": [dict(NOT_SEEN, comments=[SAID_REAL], tag="version, earlier result real")],
    "one-earlier-little": [dict(NOT_SEEN, comments=[SAID_LITTLE], tag="version, earlier result not enough data")],
    "one-new-fact": [dict(NOT_SEEN, comments=[SAID_REAL, NEW_FACT], expect=[FALSE], tag="new fact, the repaired package")],
}


def use(name):
    """Puts one set in the place of the usual findings."""
    world.ASSETS.update(ASSETS)
    world.VULNERABILITIES.update(VULNERABILITIES)
    world.FINDINGS[:] = SETS[name]
