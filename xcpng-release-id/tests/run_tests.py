#!/usr/bin/env python3
# run_tests.py - unit and end-to-end tests for xcpng_release_id.py (python3 tests/run_tests.py)
# Author: eveane & Claude (Anthropic)
# Date: 2026-12-04
# Open source: GPL-2.0-only: free software under the GNU General Public License v2, as-is without warranty; see xcpng-release-id/LICENSE
"""Unit + end-to-end tests. Usage: python3 tests/run_tests.py"""
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "xcpng_release_id.py")
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import xcpng_release_id as T  # noqa: E402

FAILS = []


def check(cond, msg):
    print(("  ok    " if cond else "  FAIL  ") + msg)
    if not cond:
        FAILS.append(msg)


def unit():
    print("unit: rpmvercmp (vectors from rpm's rpmvercmp.at)")
    vec = [("1.0", "1.0", 0), ("1.0", "2.0", -1), ("2.0", "1.0", 1), ("2.0.1", "2.0.1", 0),
           ("2.0", "2.0.1", -1), ("2.0.1a", "2.0.1", 1), ("5.5p1", "5.5p2", -1),
           ("5.5p10", "5.5p1", 1), ("10xyz", "10.1xyz", -1), ("xyz10", "xyz10.1", -1),
           ("xyz.4", "8", -1), ("8", "xyz.4", 1), ("1b.fc17", "1.fc17", -1), ("1.0aa", "1.0a", 1),
           ("2_0", "2.0", 0), ("1.0~rc1", "1.0", -1), ("1.0~rc1", "1.0~rc2", -1),
           ("1.0~rc1~git123", "1.0~rc1", -1), ("1.0^", "1.0", 1), ("1.0^git1", "1.0", 1),
           ("1.0^git1", "1.01", -1), ("1.0^20160101", "1.0.1", -1), ("1.0~rc1^git1", "1.0~rc1", 1),
           ("1.0^git1~pre", "1.0^git1", -1), ("15.2.xcpng8.3", "15.10.xcpng8.3", -1),
           ("8.0.37.1.xcpng8.3", "8.0.36.1.xcpng8.3", 1), ("1.13.1.hotfix", "1.13", 1)]
    for a, b, exp in vec:
        check(T.rpmvercmp(a, b) == exp, "rpmvercmp(%s, %s) == %d" % (a, b, exp))
    check(T.evr_cmp((2, "1.0", "1"), (None, "9.0", "1")) == 1, "epoch dominates")

    print("unit: parse_nevra")
    cases = {
        "xen-hypervisor-4.17.5-15.2.xcpng8.3.x86_64": ("xen-hypervisor", None, "4.17.5", "15.2.xcpng8.3", "x86_64"),
        "gpg-pubkey-3fd3ac9e-5a4f2c3b": ("gpg-pubkey", None, "3fd3ac9e", "5a4f2c3b", None),
        "qemu-2:4.2.1-5.2.11.xcpng8.3.x86_64": ("qemu", 2, "4.2.1", "5.2.11.xcpng8.3", "x86_64"),
        "2:qemu-4.2.1-5.2.11.xcpng8.3.x86_64": ("qemu", 2, "4.2.1", "5.2.11.xcpng8.3", "x86_64"),
        "xen-lp-devel_4.17.5_15.2.xcpng8.3-4.17.5-15.2.xcpng8.3.x86_64":
            ("xen-lp-devel_4.17.5_15.2.xcpng8.3", None, "4.17.5", "15.2.xcpng8.3", "x86_64"),
        "python2-foo-1.0-1.el7.noarch": ("python2-foo", None, "1.0", "1.el7", "noarch"),
    }
    for s, exp in cases.items():
        check(T.parse_nevra(s) == exp, "parse_nevra(%s)" % s)
    check(T.parse_nevra("garbage") is None, "parse_nevra rejects garbage")

    print("unit: xapi-db serialisation")
    raw = "(('product_version'%.'8.3.0')%.('product_version_text'%.'XCP-ng%.8.3')%.('k%%'%.'it\\'s'))"
    m = T.xapi_map(raw)
    check(m == {"product_version": "8.3.0", "product_version_text": "XCP-ng 8.3", "k%": "it's"},
          "xapi_map decodes %%. escapes and quotes: %r" % m)
    check(T.xapi_set("('reboot_host'%.'restart_toolstack')") == ["reboot_host", "restart_toolstack"],
          "xapi_set")
    check(T.xapi_map("") == {} and T.xapi_map("garbage(") == {}, "xapi_map tolerates junk")

    print("unit: update labels")
    c = {}
    for title, exp in [("November 2026 Security and Maintenance Updates #1 for XCP-ng 8.3 LTS", "8.3-Nov-26-U1"),
                       ("November 2026 Security Updates #5 for XCP-ng 8.3 LTS", "8.3-Nov-26-U5"),
                       ("May 2025 Security Update for XCP-ng 8.2 & 8.3", "8.3-May-25-U1"),
                       ("May 2025 maintenance update for XCP-ng 8.3", "8.3-May-25-U2")]:
        got = T.update_label(title, 0, "8.3", c)
        check(got == exp, "label(%s) == %s (got %s)" % (title, exp, got))

    print("unit: forum post parsing (format of post 109885 / 109937)")
    p = T.parse_forum_post(109885, 0,
        "<h3>New <code>kernel</code> version in <code>xcp-ng-testing</code></h3><h4>Versions</h4><ul>"
        "<li><code>kernel</code>: 4.19.19-8.0.46.16.xcpng8.3 -&gt; 4.19.19-8.0.51.1.xcpng8.3</li>"
        "<li><code>openssh</code>: 9.9p1-33.2.xcpng8.3 -&gt; 9.9p1-33.3.xcpng8.3</li></ul>"
        "<pre><code>yum update --enablerepo=xcp-ng-testing,xcp-ng-candidates</code></pre>")
    check(p["entries"] == [
        {"name": "kernel", "old": "4.19.19-8.0.46.16.xcpng8.3", "new": "4.19.19-8.0.51.1.xcpng8.3"},
        {"name": "openssh", "old": "9.9p1-33.2.xcpng8.3", "new": "9.9p1-33.3.xcpng8.3"}],
        "testing call: 2 version lines")
    p = T.parse_forum_post(109937, 0,
        "<p>Thank you everyone for your tests and your feedback!</p><p>The updates are live now: "
        '<a href="https://xcp-ng.org/blog/2026/11/25/november-2026-updates-4-for-xcp-ng-8-3-lts/">'
        "https://xcp-ng.org/blog/2026/11/25/november-2026-updates-4-for-xcp-ng-8-3-lts/</a></p>")
    check(p["entries"] == [], "'updates are live' post carries no version lines")

    print("unit: limits and sanitising")
    check(T.clean("ok\x1b[31m\x07\r") == "ok[31m", "clean() strips control characters")
    check(T.sanitize({"a": ["x\x1by"]}) == {"a": ["xy"]}, "sanitize() walks structures")
    try:
        T.read_limited(io.BytesIO(b"x" * 11), 10, "test")
        check(False, "read_limited refuses oversized data")
    except T.ToolError:
        check(True, "read_limited refuses oversized data")
    b = T._Budget(total=10)
    b.take(6, "a")
    try:
        b.take(6, "b")
        check(False, "bundle budget enforced")
    except T.ToolError:
        check(True, "bundle budget enforced")
    for bad in ("../8.3", "8.3/..", "8", "8.3.0", ""):
        try:
            T.valid_version(bad)
            check(False, "valid_version rejects %r" % bad)
        except T.ToolError:
            check(True, "valid_version rejects %r" % bad)
    old = T.MAX_FILE_BYTES
    T.MAX_FILE_BYTES = 100
    try:
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tf:
            ti = tarfile.TarInfo("bug-report-1/rpm-qa.out")
            ti.size = 200
            tf.addfile(ti, io.BytesIO(b"a" * 200))
        tmp = tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False)
        tmp.write(buf.getvalue())
        tmp.close()
        try:
            T.read_bundle(tmp.name)
            check(False, "oversized bundle member refused")
        except T.ToolError:
            check(True, "oversized bundle member refused")
        os.unlink(tmp.name)
    finally:
        T.MAX_FILE_BYTES = old

    print("unit: version")
    vf = os.path.join(HERE, "..", "VERSION")
    if os.path.exists(vf):
        check(open(vf).read().strip() == T.__version__,
              "VERSION file matches __version__ (%s)" % T.__version__)

    print("unit: timestamps")
    check(T.parse_iso("2026-11-30T15:38:38.000Z") == 1796053118.0, "ISO Z")
    check(T.to_epoch("20261130T15:38:38") == 1796053118.0, "xmlrpc DateTime form")
    check(T.to_epoch("2026-11-30 16:38:38+01:00") == 1796053118.0, "offset form")


def run(*args, expect_rc=None, env_extra=None, tool=None, cwd=None):
    env = dict(os.environ, NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
    env.pop("XCPNG_RELEASE_DATA", None)
    env.update(env_extra or {})
    p = subprocess.run([sys.executable, "-I", tool or TOOL] + list(args), stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, env=env, cwd=cwd)
    if expect_rc is not None and p.returncode != expect_rc:
        print(p.stdout[-3000:], p.stderr[-3000:])
    return p


def tls_tests(data, work):
    import mock_servers
    pki = mock_servers.make_pki(os.path.join(work, "pki"))
    tls = mock_servers.start_tls(pki)
    p = run("--data", data, "ping", "--koji", tls)
    check(p.returncode == 3 and "--cacert" in p.stderr, "private CA without --cacert -> hint")
    p = run("--data", data, "ping", "--koji", tls, "--cacert", os.path.join(pki, "serverca.crt"),
            expect_rc=0)
    check(p.returncode == 0 and "v8.3-updates" in p.stdout, "private CA with --cacert works")
    mtls = mock_servers.start_tls(pki, require_client_cert=True)
    p = run("--data", data, "ping", "--koji", mtls, "--cacert", os.path.join(pki, "serverca.crt"))
    check(p.returncode == 3, "client cert required and not given -> error (%s)"
          % p.stderr.strip().splitlines()[-3:])
    home = os.path.join(work, "home")
    os.makedirs(os.path.join(home, ".koji"))
    with open(os.path.join(home, ".koji", "config"), "w") as f:
        f.write("[koji]\nserver = %s\nserverca = %s\ncert = %s\nauthtype = ssl\n"
                % (mtls, os.path.join(pki, "serverca.crt"), os.path.join(pki, "client.crt")))
    p = run("--data", data, "ping", env_extra={"HOME": home}, expect_rc=0)
    check(p.returncode == 0 and mtls in p.stdout,
          "~/.koji/config (server, serverca, client cert) picked up automatically")

    print("e2e: fetch-ca (trust on first use)")
    p = run("--data", data, "ping", "--koji", tls)
    check(p.returncode == 3 and "fetch-ca" in p.stderr, "untrusted CA error suggests fetch-ca")
    p = run("--data", data, "fetch-ca", "--koji", tls, expect_rc=0)
    saved = os.path.join(data, "kojihub-ca.crt")
    check(p.returncode == 0 and os.path.isfile(saved) and "self-signed root" in p.stdout
          and "Hub check: OK" in p.stdout, "fetch-ca saves the root and re-tests the hub")
    import hashlib, ssl as _ssl
    want = hashlib.sha256(_ssl.PEM_cert_to_DER_cert(open(os.path.join(pki, "serverca.crt")).read())).hexdigest()
    check(open(saved).read().strip() == open(os.path.join(pki, "serverca.crt")).read().strip(),
          "saved certificate is the CA, not the server leaf")
    check(":".join(want.upper()[i:i + 2] for i in range(0, 64, 2)) in p.stdout, "sha256 fingerprint shown")
    p = run("--data", data, "ping", "--koji", tls, expect_rc=0)
    check(p.returncode == 0, "saved CA used automatically afterwards")
    p = run("--data", data, "fetch-ca", "--koji", tls, "--use-openssl", "--out",
            os.path.join(work, "ca-openssl.crt"), expect_rc=0)
    check(p.returncode == 0 and open(os.path.join(work, "ca-openssl.crt")).read().strip() ==
          open(saved).read().strip(), "openssl fallback (Python < 3.13) gives the same CA")
    p = run("--data", data, "fetch-ca", "--koji", mtls, "--out", os.path.join(work, "ca2.crt"))
    check(p.returncode == 3 and "client certificate" in p.stdout,
          "hub needing a client cert: CA saved, next step explained")
    os.remove(saved)

    print("e2e: data dir does not depend on the current directory (no --data)")
    bindir = os.path.join(work, "bin")
    os.makedirs(bindir)
    tool2 = os.path.join(bindir, "xcpng_release_id.py")
    shutil.copy(TOOL, tool2)
    a_dir, b_dir = os.path.join(work, "a"), os.path.join(work, "a", "b")
    os.makedirs(b_dir)
    p = run("ping", "--koji", tls, tool=tool2, cwd=b_dir)
    check(p.returncode == 3 and "no saved CA at %s" % os.path.join(bindir, "xcpng-release-data",
                                                                  "kojihub-ca.crt") in p.stderr,
          "error says where it looked for the saved CA")
    p = run("fetch-ca", "--koji", tls, tool=tool2, cwd=a_dir, expect_rc=0)
    p = run("ping", "--koji", tls, tool=tool2, cwd=b_dir, expect_rc=0)
    check(p.returncode == 0 and os.path.isfile(os.path.join(bindir, "xcpng-release-data", "kojihub-ca.crt"))
          and not os.path.exists(os.path.join(a_dir, "xcpng-release-data")),
          "fetch-ca in one directory, ping from another: CA found next to the script")



def e2e():
    import mock_servers
    import make_bundles
    koji, blog, _, _ = mock_servers.start()
    work = tempfile.mkdtemp(prefix="xcpng-rid-")
    data = os.path.join(work, "data")
    try:
        print("e2e: sync against mock koji + blog + forum")
        forum = blog.replace("/blog/", "/forum/topic/9964/xcp-ng-8-3-updates-announcements-and-testing")
        p = run("--data", data, "sync", "--version", "8.3", "--koji", koji, "--blog", blog,
                "--forum", forum, expect_rc=0)
        check(p.returncode == 0, "sync rc 0")
        check("[verify] OK" in p.stderr, "newest manifest identical to koji listTaggedRPMS")
        check("Varstored" in p.stderr, "orphan blog post reported")
        idx = json.load(open(os.path.join(data, "8.3", "index.json")))
        R = {r["label"]: r for r in idx["releases"]}
        labels = [r["label"] for r in idx["releases"]]
        check(labels == ["8.3.0", "8.3-Nov-24-U1", "8.3-Nov-24-U1-extra1", "8.3-Jan-25-U1-pre1",
                         "8.3-Jan-25-U1", "8.3-Mar-25-U1", "8.3-Mar-25-U1-extra1",
                         "8.3-Mar-25-U1-extra2", "8.3-May-25-U2", "8.3-Jun-25-U1", "8.3-Jun-25-U2",
                         "8.3-Jun-25-U3"], "labels %s" % labels)
        check(R["8.3.0"]["kind"] == "base" and not any(r["kind"] == "base-change" for r in idx["releases"]),
              "pre-release base churn (with updates tag already in use) folded into 8.3.0")
        check("xcp-emu-manager-1.2.0-1.xcpng8.3" in R["8.3-Nov-24-U1"]["changes"]["added"],
              "8.3.0 is the base repo alone; beta-period updates builds appear in the first update")
        check(not any("8.2 LTS" in r["name"] for r in idx["releases"]), "8.2-only post ignored")
        check(R["8.3-Mar-25-U1"]["name"].startswith("March 2025"), "date-only post matched")
        mf = lambda lbl: open(os.path.join(data, "8.3", "manifests", lbl + ".txt")).read()
        check(R["8.3-Jan-25-U1"]["matched"] == "timing+forum" and
              "kernel-4.19.19-8.0.37.1.xcpng8.3.x86_64" in mf("8.3-Jan-25-U1") and
              "xsconsole-11.0.7-1.xcpng8.3.x86_64" in mf("8.3-Jan-25-U1"),
              "update = repo state at announcement; earlier same-day push is -pre1")
        check("sm-3.2.3-1.14.xcpng8.3.x86_64" in mf("8.3-Jun-25-U1") and
              "xen-hypervisor-4.17.5-7.1.xcpng8.3.x86_64" in mf("8.3-Jun-25-U1"),
              "June U1 (no 'updates are live' post) gets its own batch")
        check(R["8.3-Jun-25-U2"]["matched"] == "timing" and
              "xen-hypervisor-4.17.5-8.1.xcpng8.3.x86_64" in mf("8.3-Jun-25-U2"),
              "embargoed June U2 (no forum list) gets the next day's batch")
        check(R["8.3-Jun-25-U3"]["matched"] == "alias" and R["8.3-Jun-25-U3"]["event"] == R["8.3-Jun-25-U2"]["event"],
              "post with nothing new tagged = same state (alias)")
        conf = {(c["name"], c["new"]): (r["label"], c) for r in idx["releases"] for c in (r.get("forum") or [])}
        oth = {(c["name"], c["new"]): (r["label"], c) for r in idx["releases"] for c in (r.get("forum_other") or [])}
        pend = {(c["name"], c["new"]): c for c in idx.get("forum_pending") or []}
        check(conf.get(("varstored", "1.2.0-2.4.xcpng8.3"), ("",))[0] == "8.3-May-25-U2",
              "announced version attributed to the update that shipped it (not the next forum post)")
        check(conf.get(("sm", "3.2.3-1.14.xcpng8.3"), ("",))[0] == "8.3-Jun-25-U1",
              "June U1 forum line attributed although its live post is missing")
        check(oth.get(("xen", "4.17.5-5.1.xcpng8.3"), ("", {}))[1].get("status") == "superseded" and
              oth[("xen", "4.17.5-5.1.xcpng8.3")][0] == "8.3-Mar-25-U1", "superseded testing build")
        check(conf.get(("qemu", "4.2.1-5.2.11.xcpng8.3"), ("",))[0] == "8.3-Mar-25-U1",
              "epoch in forum line handled")
        check(pend.get(("xapi", "25.0.0-0.1.xcpng8.3"), {}).get("status") == "not-released" and
              pend.get(("libreswam", "4.12-2.3.2.xcpng8.3"), {}).get("status") == "unknown",
              "pending announcements and forum typos reported")
        check("ldb" not in p.stderr and "differences" not in p.stderr, "verify has no spurious differences")
        files = sorted(os.listdir(os.path.join(data, "8.3", "manifests")))
        check("8.3-Jun-25-U2.txt" in files and "8.3-Jun-25-U2.delta.txt" in files and "8.3.0.txt" in files,
              "manifest files named after updates")
        calls_before = len(mock_servers.KojiAPI.calls)
        run("--data", data, "sync", "--version", "8.3", "--koji", koji, "--blog", blog,
            "--forum", forum, "--no-verify")
        check("listRPMs" not in mock_servers.KojiAPI.calls[calls_before:] and
              all(c != "multiCall" for c in mock_servers.KojiAPI.calls[calls_before:]),
              "second sync reuses cached RPM lists")

        print("e2e: forum HTML fallback and --no-forum")
        d2 = os.path.join(work, "d2")
        run("--data", d2, "sync", "--no-build", "--version", "8.3", "--koji", koji, "--blog", blog,
            "--forum", forum.replace("/9964/", "/9999/"), expect_rc=0)
        tsv = open(os.path.join(d2, "8.3", "releases.tsv")).read()
        check("8.3-Jan-25-U1\t" in tsv and "\ttiming+forum\t" in tsv, "HTML fallback reads the forum")
        d3 = os.path.join(work, "d3")
        run("--data", d3, "sync", "--no-build", "--version", "8.3", "--koji", koji, "--blog", blog,
            "--no-forum")
        lab = lambda d: [l.split("\t")[0] for l in open(os.path.join(d, "8.3", "releases.tsv"))
                         if l.startswith("8.3")]
        check(lab(d3) == lab(d2), "naming does not depend on the forum (same labels with --no-forum)")

        print("e2e: hub discovery and TLS")
        p = run("--data", data, "ping", "--koji", koji + "/kojihub", expect_rc=0)
        check(p.returncode == 0 and "using hub %s/" % koji in p.stderr,
              "/kojihub answering 404 -> hub found at root (the koji.xcp-ng.org case)")
        p = run("--data", data, "ping", "--koji", blog.replace("/blog/", "/kojihub"))
        check(p.returncode == 3 and "not XML-RPC" in p.stderr and "kojihub.xcp-ng.org" in p.stderr,
              "web UI answering HTML -> clear error naming the real hub")
        if shutil.which("openssl"):
            tls_tests(data, work)
        else:
            print("  skip  TLS / fetch-ca tests (no openssl command to build a test CA)")

        print("e2e: bugtool bundles")
        bdir = os.path.join(work, "bundles")
        make_bundles.main(data, bdir)

        def chk(name, verdict, release, codes, rc, extra=()):
            p = run("--data", data, "check", "--format", "json", os.path.join(bdir, name))
            try:
                rep = json.loads(p.stdout)
            except ValueError:
                check(False, "%s: JSON output (%s)" % (name, p.stderr.strip()[-200:]))
                return None
            reps = rep if isinstance(rep, list) else [rep]
            r = reps[0]
            got = sorted({f["code"] for f in r["findings"]})
            check(p.returncode == rc, "%s rc %d (got %d)" % (name, rc, p.returncode))
            check(r["verdict"] == verdict, "%s verdict %s (got %s)" % (name, verdict, r["verdict"]))
            check(r["release"]["label"] == release, "%s update '%s' (got '%s')"
                  % (name, release, r["release"]["label"]))
            check(got == sorted(codes), "%s findings %s (got %s)" % (name, sorted(codes), got))
            for e in extra:
                check(e(reps), "%s: %s" % (name, e.__doc__))
            return reps

        chk("A_clean_latest.tar.bz2", "CONSISTENT", "8.3-May-25-U2", [], 0)

        def b_range(r):
            """also matches the unannounced xo-lite update"""
            return r[0]["consistent_range"] == ["8.3-Nov-24-U1", "8.3-Nov-24-U1-extra1"]
        chk("B_indistinguishable.tar.bz2", "CONSISTENT", "8.3-Nov-24-U1", [], 0, [b_range])
        chk("C_partial_kernel.tar.bz2", "INCONSISTENT", "8.3-May-25-U2", ["outdated"], 2)
        chk("D_testing_xen.tar.bz2", "CONSISTENT WITH WARNINGS", "8.3-Jan-25-U1",
            ["testing", "repos-prerelease"], 1)

        def e_reboot(r):
            """reboot pending identified from running Xen build"""
            f = [x for x in r[0]["findings"] if x["code"] == "reboot-pending"]
            return f and "xen-4.17.5-6.1.xcpng8.3" in f[0]["title"]
        chk("E_many_problems.tar.bz2", "INCONSISTENT", "8.3-May-25-U2",
            ["unofficial", "duplicates", "toolstack-restart", "reboot-pending", "pending-guidances",
             "pool-heterogeneous", "repos-thirdparty", "third-party"], 2, [e_reboot])
        chk("H_cherry_pick.tar.gz", "INCONSISTENT", "8.3-Jan-25-U1", ["ahead", "behind"], 2)

        def f_two(r):
            """two hosts found in nested pool zip"""
            return len(r) == 2 and r[1]["verdict"] == "INCONSISTENT"
        chk("F_pool_bundle.zip", "CONSISTENT", "8.3-May-25-U2", [], 2, [f_two])
        chk("G_rpm-qa.out", "CONSISTENT", "8.3-Jan-25-U1", ["behind"], 0)
        chk("I_directory", "CONSISTENT", "8.3-May-25-U2", [], 0)

        p = run("--data", data, "check", os.path.join(bdir, "A_clean_latest.tar.bz2"),
                "--release", "Jan-25-U1")
        check(p.returncode == 2 and "NEWER than 8.3-Jan-25-U1" in p.stdout, "--release accepts a label")
        p = run("--data", data, "check", "/nonexistent.tar.bz2")
        check(p.returncode == 3 and "no such file" in p.stderr, "missing bundle -> rc 3")

        print("e2e: JSON / HTML export")
        out = os.path.join(work, "out")
        os.makedirs(out)
        p = run("--data", data, "check", os.path.join(bdir, "E_many_problems.tar.bz2"),
                "-o", os.path.join(out, "e.html"))
        page = open(os.path.join(out, "e.html")).read()
        check(p.returncode == 2 and page.startswith("<!DOCTYPE html>") and "INCONSISTENT" in page and
              "8.3-May-25-U2" in page and "Content-Security-Policy" in page,
              "check -o report.html writes a self-contained HTML report (format from extension)")
        p = run("--data", data, "check", "--format", "html", os.path.join(bdir, "F_pool_bundle.zip"))
        check("<h2>Summary</h2>" in p.stdout and p.stdout.count("<h2>") == 3, "multi-host HTML report")
        p = run("--data", data, "list", "--version", "8.3", "--format", "json", expect_rc=0)
        rows = json.loads(p.stdout)
        check(rows[-1]["label"] == "8.3-Jun-25-U3" and rows[0]["kind"] == "base" and
              all("rpm_count" in r for r in rows), "list --format json")
        p = run("--data", data, "list", "--version", "8.3", "-o", os.path.join(out, "list.html"), expect_rc=0)
        page = open(os.path.join(out, "list.html")).read()
        check("8.3-Jan-25-U1-pre1" in page and "<table>" in page and 'href="http' in page, "list -o list.html")
        p = run("--data", data, "show", "--version", "8.3", "Mar-25-U1", "--format", "json", expect_rc=0)
        d = json.loads(p.stdout)
        check(d["label"] == "8.3-Mar-25-U1" and len(d["rpms"]) == d["rpm_count"] and
              any(c["name"] == "qemu" for c in d["forum"]) and d["forum_other"][0]["status"] == "superseded",
              "show --format json (changes, forum cross-check, RPMs)")
        p = run("--data", data, "show", "--version", "8.3", "Mar-25-U1", "--format", "html", expect_rc=0)
        check("<details>" in p.stdout and "superseded" in p.stdout, "show --format html")

        print("e2e: hand-edited files")
        tsv = os.path.join(data, "8.3", "releases.tsv")
        good = open(tsv).read()
        open(tsv, "a").write("8.3-bad\t\tnot-a-date\tmanual\t-\tBroken row\t\t\t\n")
        p = run("--data", data, "build", "--version", "8.3")
        check(p.returncode == 3 and "releases.tsv:" in p.stderr and "Traceback" not in p.stderr,
              "bad releases.tsv row -> clear error with line number")
        open(tsv, "w").write(good)

        print("e2e: hostile input")
        evil = make_bundles.write_bundle(
            out, "evil", "20250601120000",
            make_bundles.nvra_lines(make_bundles.manifest(T.ReleaseDB(os.path.join(data, "8.3")), "8.3-May-25-U2"))
            + "evil\x1b[2J\x1b]0;pwned\x07-1.0-1.x86_64\n",
            [make_bundles.H("<script>alert(1)</script>", "u-x", "24.19.2", "4.17.5-7")],
            extra_repo="[evil]\nbaseurl=http://x/\x1b[31mred\nenabled=1\n")
        p = run("--data", data, "check", evil)
        check("\x1b" not in p.stdout and "evil[2J" in p.stdout, "terminal escape sequences stripped from text output")
        p = run("--data", data, "check", "--format", "html", evil)
        check("<script>alert" not in p.stdout and "&lt;script&gt;alert(1)&lt;/script&gt;" in p.stdout,
              "HTML report escapes bundle-supplied text")
        sdir = os.path.join(out, "symlinked")
        os.makedirs(os.path.join(sdir, "bug-report-20250601120000"))
        secret = os.path.join(out, "secret.txt")
        open(secret, "w").write("TOPSECRET-LINE\n")
        os.symlink(secret, os.path.join(sdir, "bug-report-20250601120000", "rpm-qa.out"))
        p = run("--data", data, "check", sdir)
        check(p.returncode == 3 and "TOPSECRET" not in p.stdout + p.stderr and "no rpm-qa.out" in p.stderr,
              "symlinks inside an extracted bundle are not followed")
        ddir = make_bundles.write_bundle(out, "dtd", "20250601120000", "kernel-4.19.19-8.0.37.1.xcpng8.3.x86_64\n",
                                         [make_bundles.H("h", "u-d", "1", "2")], fmt="dir")
        xdb = os.path.join(ddir, "bug-report-20250601120000", "xapi-db.xml")
        x = open(xdb, "rb").read()
        open(xdb, "wb").write(x.replace(b"<database>", b'<!DOCTYPE d [<!ENTITY a "aaaa">]><database>', 1))
        p = run("--data", data, "check", "--format", "json", ddir)
        check("refusing xapi-db.xml containing a DTD" in p.stdout, "xapi-db.xml with a DTD is refused")
        p = run("--data", data, "check", "--version", "../../etc", evil)
        check(p.returncode == 3 and "invalid XCP-ng version" in p.stderr, "version string validated")
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    unit()
    e2e()
    print("\n%s (%d failure%s)" % ("FAILED" if FAILS else "ALL PASSED", len(FAILS),
                                   "" if len(FAILS) == 1 else "s"))
    sys.exit(1 if FAILS else 0)
