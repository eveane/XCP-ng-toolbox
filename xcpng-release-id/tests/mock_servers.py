# mock_servers.py - mock Koji hub, xcp-ng.org blog and NodeBB forum used by the xcpng-release-id tests
# Author: eveane & Claude (Anthropic)
# Date: 2026-12-04
# Open source: GPL-2.0-only: free software under the GNU General Public License v2, as-is without warranty; see xcpng-release-id/LICENSE
"""Mock Koji hub (XML-RPC) and mock xcp-ng.org blog used by the e2e tests.

The data model reproduces a plausible XCP-ng 8.3 history:
  base (GA) -> R1 security -> unannounced xo-lite -> R2 maintenance (2 sub-batches)
  -> testing-only xen -> R3 security (date-only blog) -> pulled blktap (tag+untag)
  -> R4 security; plus incoming-only xapi and an unrelated blog post.
"""
import calendar
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn
from xmlrpc.server import SimpleXMLRPCServer, SimpleXMLRPCRequestHandler


def ts(s):
    return float(calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M")))


# package -> list of (binary name, arch); epoch per package
SUBPKGS = {
    "xen": [("xen-hypervisor", "x86_64"), ("xen-tools", "x86_64"), ("xen-libs", "x86_64"),
            ("xen-dom0-tools", "x86_64"), ("xen-dom0-libs", "x86_64")],
    "xapi": [("xapi-core", "x86_64"), ("xapi-xe", "x86_64"), ("xenopsd", "x86_64"),
             ("xenopsd-xc", "x86_64"), ("xcp-rrdd", "x86_64")],
    "kernel": [("kernel", "x86_64")],
    "sm": [("sm", "x86_64"), ("sm-fairlock", "x86_64")],
    "blktap": [("blktap", "x86_64")],
    "xcp-ng-release": [("xcp-ng-release", "x86_64"), ("xcp-ng-release-config", "x86_64"),
                       ("xcp-ng-release-presets", "noarch")],
    "qemu": [("qemu", "x86_64")],
    "intel-microcode": [("intel-microcode", "noarch")],
    "amd-microcode": [("amd-microcode", "noarch")],
    "xo-lite": [("xo-lite", "noarch")],
    "openssl": [("openssl", "x86_64"), ("openssl-libs", "x86_64")],
    "xsconsole": [("xsconsole", "x86_64")],
    "varstored": [("varstored", "x86_64")],
    "linux-firmware": [("linux-firmware", "noarch")],
    "xcp-ng-deps": [("xcp-ng-deps", "noarch")],
    "xcp-emu-manager": [("xcp-emu-manager", "x86_64")],
}
EPOCH = {"qemu": 2}

BUILDS = {}   # id -> dict
HISTORY = []  # dicts: tag, build_id, create_event, create_ts, revoke_event, revoke_ts
EVENTS = {}   # id -> ts
_ev = [1000]
_bid = [100]


def build(name, version, release):
    for b in BUILDS.values():
        if (b["name"], b["version"], b["release"]) == (name, version, release):
            return b["id"]
    _bid[0] += 1
    BUILDS[_bid[0]] = {"id": _bid[0], "name": name, "version": version, "release": release,
                       "epoch": EPOCH.get(name)}
    return _bid[0]


def tag(tagname, bid, when):
    _ev[0] += 1
    EVENTS[_ev[0]] = ts(when)
    HISTORY.append({"tag": tagname, "build_id": bid, "create_event": _ev[0],
                    "create_ts": ts(when), "revoke_event": None, "revoke_ts": None})
    return _ev[0]


def untag(tagname, bid, when):
    _ev[0] += 1
    EVENTS[_ev[0]] = ts(when)
    for h in HISTORY:
        if h["tag"] == tagname and h["build_id"] == bid and h["revoke_event"] is None:
            h["revoke_event"] = _ev[0]
            h["revoke_ts"] = ts(when)
    return _ev[0]


def move(src, dst, bid, when):
    untag(src, bid, when)
    tag(dst, bid, when)


# ---- history ---------------------------------------------------------------
BASE = {
    "xen": ("4.17.5", "3.xcpng8.3"), "xapi": ("24.19.2", "1.7.xcpng8.3"),
    "kernel": ("4.19.19", "8.0.36.1.xcpng8.3"), "sm": ("3.2.3", "1.12.xcpng8.3"),
    "blktap": ("3.54.9", "1.1.xcpng8.3"), "xcp-ng-release": ("8.3.0", "2"),
    "qemu": ("4.2.1", "5.2.10.xcpng8.3"), "intel-microcode": ("20240910", "1.xcpng8.3"),
    "amd-microcode": ("20240503", "1.xcpng8.3"), "xo-lite": ("0.4.0", "1.xcpng8.3"),
    "openssl": ("1.0.2k", "26.2.xcpng8.3"), "xsconsole": ("11.0.6", "1.xcpng8.3"),
    "varstored": ("1.2.0", "2.3.xcpng8.3"), "linux-firmware": ("20190314", "8.xcpng8.3"),
    "xcp-ng-deps": ("8.3", "12"),
}
# beta period: updates tag already in use while base was still churning
tag("v8.3-updates", build("xcp-emu-manager", "1.2.0", "1.xcpng8.3"), "2024-08-01 10:00")
# pre-GA churn in base: an older xen tagged first then the GA one
tag("v8.3-base", build("xen", "4.17.4", "9.xcpng8.3"), "2024-09-01 10:00")
for i, (n, (v, r)) in enumerate(sorted(BASE.items())):
    tag("v8.3-base", build(n, v, r), "2024-09-20 %02d:%02d" % (10 + i // 60, i % 60))

# R1: 2024-11-15 security (blog 14:00Z)
for n, v, r, t in [("xen", "4.17.5", "4.xcpng8.3", "2024-11-15 10:00"),
                   ("intel-microcode", "20241016", "1.xcpng8.3", "2024-11-15 10:01"),
                   ("xo-lite", "0.5.0", "1.xcpng8.3", "2024-11-15 10:02")]:
    b = build(n, v, r)
    tag("v8.3-testing", b, "2024-11-13 09:00")
    move("v8.3-testing", "v8.3-updates", b, t)

# unannounced xo-lite 2024-12-02
tag("v8.3-updates", build("xo-lite", "0.6.0", "1.xcpng8.3"), "2024-12-02 09:00")

# R2: 2025-01-20, two sub-batches one hour apart (blog 16:00Z)
for n, v, r, t in [("kernel", "4.19.19", "8.0.37.1.xcpng8.3", "2025-01-20 09:00"),
                   ("xapi", "24.19.2", "1.9.xcpng8.3", "2025-01-20 09:01"),
                   ("sm", "3.2.3", "1.13.xcpng8.3", "2025-01-20 10:05"),
                   ("amd-microcode", "20241121", "1.xcpng8.3", "2025-01-20 10:06")]:
    b = build(n, v, r)
    tag("v8.3-incoming", b, "2025-01-05 09:00")
    move("v8.3-incoming", "v8.3-testing", b, "2025-01-06 09:00")
    move("v8.3-testing", "v8.3-updates", b, t)

# unrelated xsconsole push 1h before the R2 blog post: timing alone would mis-name it
tag("v8.3-updates", build("xsconsole", "11.0.7", "1.xcpng8.3"), "2025-01-20 15:00")
# varstored announced for R2 in the forum but deferred: only released with R4
VARSTORED = build("varstored", "1.2.0", "2.4.xcpng8.3")
tag("v8.3-testing", VARSTORED, "2025-01-10 09:00")

# testing-only xen (never released)
b = build("xen", "4.17.5", "5.1.xcpng8.3")
tag("v8.3-testing", b, "2025-02-01 12:00")
move("v8.3-testing", "v8.3-candidates", b, "2025-02-10 12:00")

# R3: 2025-03-10 security (blog has no time metadata)
for n, v, r, t in [("xen", "4.17.5", "6.1.xcpng8.3", "2025-03-10 08:00"),
                   ("xcp-ng-release", "8.3.0", "3", "2025-03-10 08:01"),
                   ("qemu", "4.2.1", "5.2.11.xcpng8.3", "2025-03-10 08:02")]:
    tag("v8.3-updates", build(n, v, r), t)

# pulled blktap update
b = build("blktap", "3.54.9", "1.3.xcpng8.3")
tag("v8.3-updates", b, "2025-04-01 12:00")
untag("v8.3-updates", b, "2025-04-02 12:00")

# R4: 2025-05-14 security (tagged 08:00, blog 09:30)
for n, v, r, t in [("xen", "4.17.5", "7.1.xcpng8.3", "2025-05-14 08:00"),
                   ("intel-microcode", "20250512", "1.xcpng8.3", "2025-05-14 08:00"),
                   ("xapi", "24.19.2", "1.10.xcpng8.3", "2025-05-14 08:01")]:
    tag("v8.3-updates", build(n, v, r), t)
move("v8.3-testing", "v8.3-updates", VARSTORED, "2025-05-14 08:02")

# incoming-only xapi build
tag("v8.3-incoming", build("xapi", "25.0.0", "0.1.xcpng8.3"), "2025-05-20 10:00")

# June: maintenance U1 announced in a testing call but WITHOUT an 'updates are live'
# post; security U2 (embargo, no testing call) the day after, with a live post;
# U3 published later that day with nothing new tagged (same repo state as U2).
SM14 = build("sm", "3.2.3", "1.14.xcpng8.3")
tag("v8.3-testing", SM14, "2025-05-30 09:00")
move("v8.3-testing", "v8.3-updates", SM14, "2025-06-10 08:00")
tag("v8.3-updates", build("xen", "4.17.5", "8.1.xcpng8.3"), "2025-06-12 08:00")

TAGS = {name: {"id": i, "name": name, "arches": "x86_64"} for i, name in enumerate(
    ["v8.3-base", "v8.3-updates", "v8.3-candidates", "v8.3-testing", "v8.3-ci",
     "v8.3-incoming", "v8.3-lab"], start=63)}
PARENT = {"v8.3-updates": "v8.3-base"}


def rpms_of(bid):
    b = BUILDS[bid]
    out = [{"id": bid * 100, "name": b["name"], "version": b["version"], "release": b["release"],
            "epoch": b["epoch"], "arch": "src", "build_id": bid}]
    for i, (n, a) in enumerate(SUBPKGS[b["name"]], 1):
        out.append({"id": bid * 100 + i, "name": n, "version": b["version"], "release": b["release"],
                    "epoch": b["epoch"], "arch": a, "build_id": bid})
    return out


class KojiAPI(object):
    calls = []

    def _dispatch(self, method, params):
        params = list(params)
        kw = {}
        if params and isinstance(params[-1], dict) and params[-1].get("__starstar"):
            kw = dict(params.pop())
            del kw["__starstar"]
        KojiAPI.calls.append(method)
        if method == "multiCall":
            out = []
            for c in params[0]:
                try:
                    out.append([self._dispatch(c["methodName"], c["params"])])
                except Exception as e:  # noqa
                    out.append({"faultCode": 1000, "faultString": str(e)})
            return out
        fn = getattr(self, "api_" + method, None)
        if fn is None:
            raise Exception("method %s not supported" % method)
        return fn(*params, **kw)

    def api_getAPIVersion(self):
        return 1

    def api_getLoggedInUser(self):
        return None

    def api_getTag(self, name, **kw):
        return TAGS.get(name)

    def api_getEvent(self, ev):
        return {"id": ev, "ts": EVENTS[ev]}

    def api_queryHistory(self, tables=None, tag=None, **kw):
        out = []
        for h in HISTORY:
            if h["tag"] != tag:
                continue
            b = BUILDS[h["build_id"]]
            out.append({"tag_id": TAGS[tag]["id"], "tag.name": tag, "build_id": b["id"],
                        "name": b["name"], "version": b["version"], "release": b["release"],
                        "create_event": h["create_event"], "create_ts": h["create_ts"],
                        "revoke_event": h["revoke_event"],
                        # revoke_ts as a string, like some koji versions return it
                        "revoke_ts": (time.strftime("%Y-%m-%d %H:%M:%S+00:00",
                                                    time.gmtime(h["revoke_ts"]))
                                      if h["revoke_ts"] else None),
                        "active": h["revoke_event"] is None})
        return {"tag_listing": out}

    def api_listRPMs(self, buildID=None, **kw):
        return rpms_of(buildID)

    def api_listTaggedRPMS(self, tagname, event=None, inherit=False, latest=False, **kw):
        chain = [tagname]
        while inherit and chain[-1] in PARENT:
            chain.append(PARENT[chain[-1]])
        chosen = {}
        for t in chain:
            best = {}
            for h in HISTORY:
                if h["tag"] != t or h["create_event"] > event:
                    continue
                if h["revoke_event"] is not None and event >= h["revoke_event"]:
                    continue
                b = BUILDS[h["build_id"]]
                if b["name"] not in best or h["create_event"] > best[b["name"]][1]:
                    best[b["name"]] = (b["id"], h["create_event"])
            for n, (bid, _) in best.items():
                chosen.setdefault(n, bid)
        rpms, builds = [], []
        for bid in chosen.values():
            rpms.extend(rpms_of(bid))
            b = BUILDS[bid]
            builds.append({"build_id": bid, "nvr": "%s-%s-%s" % (b["name"], b["version"], b["release"])})
        return [rpms, builds]


class _QuietXMLRPCHandler(SimpleXMLRPCRequestHandler):
    rpc_paths = ("/",)          # like https://kojihub.xcp-ng.org/ (no /kojihub path)

    def log_message(self, *a):
        pass


class ThreadedXMLRPC(ThreadingMixIn, SimpleXMLRPCServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass                     # clients that only read the TLS chain hang up early


# ---- blog ------------------------------------------------------------------
POSTS = [
    # (path, title, published or None)
    ("/blog/2025/06/12/june-2025-updates-3-for-xcp-ng-8-3-lts/",
     "June 2025 Updates #3 for XCP-ng 8.3 LTS", "2025-06-12T15:00:00.000Z"),
    ("/blog/2025/06/12/june-2025-security-updates-2-for-xcp-ng-8-3-lts/",
     "June 2025 Security Updates #2 for XCP-ng 8.3 LTS", "2025-06-12T09:00:00.000Z"),
    ("/blog/2025/06/10/june-2025-maintenance-updates-1-for-xcp-ng-8-3-lts/",
     "June 2025 Maintenance Updates #1 for XCP-ng 8.3 LTS", "2025-06-10T10:00:00.000Z"),
    ("/blog/2025/06/20/xcp-ng-8-3-varstored-update-unbootable-vm-risk/",
     "XCP-ng 8.3 Varstored Update: Unbootable VM Risk", "2025-06-20T10:00:00.000Z"),
    ("/blog/2025/05/14/may-2025-security-updates-2-for-xcp-ng-8-3-lts/",
     "May 2025 Security Updates #2 for XCP-ng 8.3 LTS", "2025-05-14T09:30:00.000Z"),
    ("/blog/2025/05/14/may-2025-security-update-for-xcp-ng-8-2-lts/",
     "May 2025 Security Update for XCP-ng 8.2 LTS", "2025-05-14T09:35:00.000Z"),
    ("/blog/2025/04/20/xen-on-risc-v/", "Xen on RISC-V", "2025-04-20T10:00:00.000Z"),
    ("/blog/2025/03/10/march-2025-security-update-for-xcp-ng-8-2-8-3/",
     "March 2025 Security Update for XCP-ng 8.2 & 8.3", None),
    ("/blog/2025/01/20/january-2025-maintenance-updates-1-for-xcp-ng-8-3-lts/",
     "January 2025 Maintenance Updates #1 for XCP-ng 8.3 LTS", "2025-01-20T16:00:00.000Z"),
    ("/blog/2024/11/15/november-2024-security-update-for-xcp-ng-8-3/",
     "November 2024 security update for XCP-ng 8.3", "2024-11-15T14:00:00.000Z"),
    ("/blog/2024/10/07/xcp-ng-8-3-lts-is-available/", "XCP-ng 8.3 LTS is available",
     "2024-10-07T08:00:00.000Z"),
]
PER_PAGE = 3


def listing(page):
    chunk = POSTS[(page - 1) * PER_PAGE: page * PER_PAGE]
    if not chunk:
        return None
    cards = []
    for path, title, _ in chunk:
        cards.append('<article><a href="%s"><img src="x.png"></a><h2><a href="%s">%s</a></h2>'
                     '<p>excerpt</p><a href="%s">Read more</a></article>'
                     % (path, path, title.replace("&", "&amp;"), path))
    # sidebar: featured old posts repeated on every page (as on the real site)
    side = '<aside><a href="/blog/2022/04/13/how-bedrock-streaming-migrated/">Bedrock</a></aside>'
    return "<html><body>%s%s</body></html>" % ("".join(cards), side)


def post_page(path):
    for p, title, pub in POSTS:
        if p == path:
            meta = '<meta property="og:title" content="%s | XCP-ng blog">' % title.replace("&", "&amp;")
            if pub:
                meta += '<meta property="article:published_time" content="%s">' % pub
            return "<html><head>%s</head><body><h1>%s</h1></body></html>" % (meta, title)
    return None



# ---- forum (NodeBB) ----------------------------------------------------------
def _testing_call(title, lines):
    lis = "".join("<li><code>%s</code>: %s -&gt; %s</li>" % l for l in lines)
    return ("<h3>%s</h3><p>What changed</p><h4>Versions</h4><ul>%s</ul>"
            "<pre><code>yum update --enablerepo=xcp-ng-testing,xcp-ng-candidates\nreboot</code></pre>"
            % (title, lis))


def _live(path):
    return ('<p>Thank you everyone for your tests and your feedback!</p><p>The updates are live now: '
            '<a href="{HOST}%s">{HOST}%s</a></p>' % (path, path))


FORUM = [  # pid, time, user, html
    (1001, "2024-11-12 10:00", "gduperrey", _testing_call("Security update candidates", [
        ("xen", "4.17.5-3.xcpng8.3", "4.17.5-4.xcpng8.3"),
        ("intel-microcode", "20240910-1.xcpng8.3", "20241016-1.xcpng8.3"),
        ("xo-lite", "0.4.0-1.xcpng8.3", "0.5.0-1.xcpng8.3")])),
    (1002, "2024-11-13 10:00", "tester", "<p>Installed on 3 hosts, all good. xen 4.17.5-4 works.</p>"),
    (1003, "2024-11-15 14:05", "gduperrey", _live("/blog/2024/11/15/november-2024-security-update-for-xcp-ng-8-3/")),
    (1010, "2025-01-08 10:00", "stormi", _testing_call("Maintenance update candidates", [
        ("kernel", "4.19.19-8.0.36.1.xcpng8.3", "4.19.19-8.0.37.1.xcpng8.3"),
        ("xapi", "24.19.2-1.7.xcpng8.3", "24.19.2-1.9.xcpng8.3"),
        ("sm", "3.2.3-1.12.xcpng8.3", "3.2.3-1.13.xcpng8.3")])),
    (1012, "2025-01-15 10:00", "vxgmichel", _testing_call("New packages for the next maintenance update", [
        ("amd-microcode", "20240503-1.xcpng8.3", "20241121-1.xcpng8.3"),
        ("varstored", "1.2.0-2.3.xcpng8.3", "1.2.0-2.4.xcpng8.3")])),
    (1015, "2025-01-20 16:05", "gduperrey",
     _live("/blog/2025/01/20/january-2025-maintenance-updates-1-for-xcp-ng-8-3-lts/")),
    (1020, "2025-02-01 12:00", "stormi", _testing_call("Xen candidate", [
        ("xen", "4.17.5-4.xcpng8.3", "4.17.5-5.1.xcpng8.3")])),
    (1025, "2025-03-01 12:00", "stormi", _testing_call("Security update candidates", [
        ("xen", "4.17.5-4.xcpng8.3", "4.17.5-6.1.xcpng8.3"),
        ("xcp-ng-release", "8.3.0-2", "8.3.0-3"),
        ("qemu", "2:4.2.1-5.2.10.xcpng8.3", "2:4.2.1-5.2.11.xcpng8.3")])),
    (1030, "2025-03-10 12:00", "gduperrey",
     _live("/blog/2025/03/10/march-2025-security-update-for-xcp-ng-8-2-8-3/")),
    (1040, "2025-05-14 09:35", "lmolina",
     '<h3>May 2025 Security Updates #2 for XCP-ng 8.3 LTS</h3><p>A critical Xen security update.</p>'
     '<p><a href="{HOST}/blog/2025/05/14/may-2025-security-updates-2-for-xcp-ng-8-3-lts/">'
     '{HOST}/blog/2025/05/14/may-2025-security-updates-2-for-xcp-ng-8-3-lts/</a></p>'),
    (1041, "2025-05-14 11:00", "user2", "<p>Is it safe to mix xen-hypervisor-4.17.5-7.1 and 6.1 in a pool?</p>"),
    (1050, "2025-06-01 10:00", "stormi", _testing_call("Maintenance update candidates", [
        ("sm", "3.2.3-1.13.xcpng8.3", "3.2.3-1.14.xcpng8.3")])),
    # no 'updates are live' post for June U1
    (1060, "2025-06-12 09:05", "lmolina",
     '<h3>June 2025 Security Updates #2 for XCP-ng 8.3 LTS</h3><p>Xen security fix.</p>'
     '<p><a href="{HOST}/blog/2025/06/12/june-2025-security-updates-2-for-xcp-ng-8-3-lts/">'
     '{HOST}/blog/2025/06/12/june-2025-security-updates-2-for-xcp-ng-8-3-lts/</a></p>'),
    (1070, "2025-06-15 10:00", "stormi", _testing_call("Next candidates", [
        ("xapi", "24.19.2-1.10.xcpng8.3", "25.0.0-0.1.xcpng8.3"),
        ("libreswam", "4.12-2.3.1.xcpng8.3", "4.12-2.3.2.xcpng8.3")])),
]
FORUM_PER_PAGE = 4
FORUM_SLUG = "xcp-ng-8-3-updates-announcements-and-testing"


def forum_api(tid, page, host):
    if tid != "9964":
        return None
    chunk = FORUM[(page - 1) * FORUM_PER_PAGE: page * FORUM_PER_PAGE]
    pc = (len(FORUM) + FORUM_PER_PAGE - 1) // FORUM_PER_PAGE
    import json
    return json.dumps({"tid": 9964, "pagination": {"currentPage": page, "pageCount": pc},
                       "posts": [{"pid": pid, "timestamp": int(ts(t) * 1000),
                                  "timestampISO": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(ts(t))),
                                  "user": {"username": u}, "content": c.replace("{HOST}", host),
                                  "deleted": False} for pid, t, u, c in chunk]})


def forum_html(tid, page, host):
    if tid not in ("9964", "9999"):
        return None
    chunk = FORUM[(page - 1) * FORUM_PER_PAGE: page * FORUM_PER_PAGE]
    if not chunk:
        return None
    lis = "".join('<li component="post" class="post" data-index="%d" data-pid="%d" data-username="%s">'
                  '<div class="post-header"><span class="timeago" title="%s"></span></div>'
                  '<div component="post/content">%s</div></li>'
                  % (i, pid, u, time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(ts(t))),
                     c.replace("{HOST}", host))
                  for i, (pid, t, u, c) in enumerate(chunk))
    return "<html><body><ul component='topic'>%s</ul></body></html>" % lis


class BlogHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        # a web UI answering an XML-RPC POST with an HTML page (status 200)
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        data = b"<!DOCTYPE html><html><head><title>Error | koji</title></head><body>Not found</body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path, _, query = self.path.partition("?")
        page = int(dict(kv.split("=", 1) for kv in query.split("&") if "=" in kv).get("page", "1"))
        host = "http://%s" % self.headers.get("Host")
        body = None
        ctype = "text/html"
        m = re.match(r"^/forum/(api/)?topic/(\d+)(?:/[^/]*)?/?$", path)
        if m:
            if m.group(1):
                body, ctype = forum_api(m.group(2), page, host), "application/json"
            else:
                body = forum_html(m.group(2), page, host)
        elif path == "/blog/":
            body = listing(1)
        elif path.startswith("/blog/page/"):
            try:
                body = listing(int(path.strip("/").split("/")[-1]))
            except ValueError:
                body = None
        else:
            body = post_page(path)
        if body is None:
            self.send_response(404)
            self.end_headers()
            return
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class ThreadedHTTP(ThreadingMixIn, HTTPServer):
    daemon_threads = True


def start():
    koji = ThreadedXMLRPC(("127.0.0.1", 0), requestHandler=_QuietXMLRPCHandler,
                          allow_none=True, logRequests=False)
    koji.register_instance(KojiAPI())
    blog = ThreadedHTTP(("127.0.0.1", 0), BlogHandler)
    for s in (koji, blog):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    return ("http://127.0.0.1:%d" % koji.server_address[1],
            "http://127.0.0.1:%d/blog/" % blog.server_address[1], koji, blog)


if __name__ == "__main__":
    k, b, _, _ = start()
    print("koji:", k)
    print("blog:", b)
    while True:
        time.sleep(3600)


def make_pki(d):
    """Private CA + server cert for 127.0.0.1 + client cert (like XCP-ng's Koji)."""
    import subprocess
    os.makedirs(d, exist_ok=True)

    def run(*a):
        subprocess.run(["openssl"] + list(a), cwd=d, check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    run("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "ca.key", "-out", "serverca.crt",
        "-days", "2", "-subj", "/CN=Test Koji CA")
    open(os.path.join(d, "san.cnf"), "w").write("subjectAltName=IP:127.0.0.1,DNS:localhost\n")
    run("req", "-newkey", "rsa:2048", "-nodes", "-keyout", "server.key", "-out", "server.csr",
        "-subj", "/CN=127.0.0.1")
    run("x509", "-req", "-in", "server.csr", "-CA", "serverca.crt", "-CAkey", "ca.key",
        "-CAcreateserial", "-out", "server.crt", "-days", "2", "-extfile", "san.cnf")
    run("req", "-newkey", "rsa:2048", "-nodes", "-keyout", "client.key", "-out", "client.csr",
        "-subj", "/CN=tester")
    run("x509", "-req", "-in", "client.csr", "-CA", "serverca.crt", "-CAkey", "ca.key",
        "-CAcreateserial", "-out", "client.pem", "-days", "2")
    with open(os.path.join(d, "fullchain.crt"), "w") as f:   # server sends leaf + self-signed root
        f.write(open(os.path.join(d, "server.crt")).read() + open(os.path.join(d, "serverca.crt")).read())
    with open(os.path.join(d, "client.crt"), "w") as f:      # koji style: cert + key in one PEM
        f.write(open(os.path.join(d, "client.pem")).read() + open(os.path.join(d, "client.key")).read())
    return d


def start_tls(pki, require_client_cert=False):
    import ssl
    srv = ThreadedXMLRPC(("127.0.0.1", 0), requestHandler=_QuietXMLRPCHandler,
                         allow_none=True, logRequests=False)
    srv.register_instance(KojiAPI())
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(os.path.join(pki, "fullchain.crt"), os.path.join(pki, "server.key"))
    if require_client_cert:
        ctx.verify_mode = ssl.CERT_REQUIRED
        ctx.load_verify_locations(os.path.join(pki, "serverca.crt"))
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return "https://127.0.0.1:%d/" % srv.server_address[1]
