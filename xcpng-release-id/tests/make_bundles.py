# make_bundles.py - synthetic xen-bugtool bundles for the xcpng-release-id tests
# Author: eveane & Claude (Anthropic)
# Date: 2026-12-04
# Open source: GPL-2.0-only: free software under the GNU General Public License v2, as-is without warranty; see xcpng-release-id/LICENSE
"""Generate synthetic xen-bugtool bundles from the manifests built against the
mock Koji, covering the situations the analyser must recognise."""
import io
import os
import sys
import tarfile
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import xcpng_release_id as T  # noqa: E402


def protect(s):
    """xapi's Xml_spaces.protect, then XML attribute escaping."""
    s = s.replace("%", "%%").replace(" ", "%.").replace("\n", "%n")
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def sexpr_map(d):
    def q(x):
        return "'" + x.replace("\\", "\\\\").replace("'", "\\'") + "'"
    return "(" + " ".join("(%s %s)" % (q(k), q(v)) for k, v in d.items()) + ")"


def xapi_db(hosts, master_idx=0):
    rows = []
    for i, h in enumerate(hosts):
        sv = {"product_version": "8.3.0", "product_version_text": "8.3",
              "product_brand": "XCP-ng", "platform_name": "XCP", "platform_version": "3.4.0",
              "build_number": h.get("build", "cloud"), "hostname": h["name"],
              "xapi": "24.19", "xapi_build": h["xapi"], "xen": h["xen"],
              "linux": "4.19.0+1", "network_backend": "openvswitch", "db_schema": "5.786"}
        rows.append('<row ref="OpaqueRef:h%d" uuid="%s" name__label="%s" hostname="%s" '
                    'address="10.0.0.%d" software_version="%s" pending_guidances="%s" '
                    'last_software_update="19700101T00:00:00Z"/>' % (
                        i, h["uuid"], protect(h["name"]), protect(h["name"]), 10 + i,
                        protect(sexpr_map(sv)),
                        protect("(" + " ".join("'%s'" % g for g in h.get("guid", [])) + ")")))
    return ('<?xml version="1.0" encoding="UTF-8"?><database><manifest>'
            '<pair key="schema_major_vsn" value="5"/><pair key="schema_minor_vsn" value="786"/>'
            '</manifest><table name="pool"><row ref="OpaqueRef:p" uuid="p-1" name__label="lab%%.pool" '
            'master="OpaqueRef:h%d"/></table><table name="host">%s</table>'
            '<table name="VM"></table></database>' % (master_idx, "".join(rows))).encode()


REPO_DEFAULT = """[xcp-ng-base]
name=XCP-ng Base Repository
baseurl=http://mirrors.xcp-ng.org/8/8.3/base/x86_64/
enabled=1
gpgcheck=1

[xcp-ng-updates]
name=XCP-ng Updates Repository
baseurl=http://mirrors.xcp-ng.org/8/8.3/updates/x86_64/
enabled=1

[xcp-ng-candidates]
name=XCP-ng Candidates Repository
baseurl=http://mirrors.xcp-ng.org/8/8.3/candidates/x86_64/
enabled=0

[xcp-ng-testing]
name=XCP-ng Testing Repository
baseurl=http://mirrors.xcp-ng.org/8/8.3/testing/x86_64/
enabled=%(testing)s
"""

EPEL = """[epel]
name=Extra Packages for Enterprise Linux 7
mirrorlist=https://mirrors.fedoraproject.org/metalink?repo=epel-7&arch=$basearch
"""


def manifest(db, ref):
    return dict(db.releases[db.find(ref)]["pkgs"])


def nvra_lines(pk):
    return "\n".join(sorted(T.nvra(p) for p in pk.values())) + "\n"


def write_bundle(outdir, name, stamp, rpms_text, hosts, local=0, testing="0", extra_repo="",
                 yumlog="", xl=None, fmt="tar.bz2"):
    root = "bug-report-%s" % stamp
    files = {
        "%s/rpm-qa.out" % root: rpms_text.encode(),
        "%s/xapi-db.xml" % root: xapi_db(hosts),
        "%s/etc/xensource-inventory" % root: (
            "PRODUCT_BRAND='XCP-ng'\nPRODUCT_VERSION='8.3.0'\nBUILD_NUMBER='cloud'\n"
            "INSTALLATION_UUID='%s'\n" % hosts[local]["uuid"]).encode(),
        "%s/etc/yum.repos.d/xcp-ng.repo" % root: (REPO_DEFAULT % {"testing": testing}).encode(),
        "%s/var/log/yum.log" % root: yumlog.encode(),
        "%s/messages" % root: b"noise\n",
    }
    if extra_repo:
        files["%s/etc/yum.repos.d/epel.repo" % root] = extra_repo.encode()
    if xl:
        files["%s/xl-info-n.out" % root] = xl.encode()
    path = os.path.join(outdir, name + "." + fmt)
    if fmt == "dir":
        for k, v in files.items():
            p = os.path.join(outdir, name, k)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(v)
        return os.path.join(outdir, name)
    mode = {"tar.bz2": "w:bz2", "tar.gz": "w:gz"}[fmt]
    with tarfile.open(path, mode) as tf:
        for k, v in files.items():
            ti = tarfile.TarInfo(k)
            ti.size = len(v)
            tf.addfile(ti, io.BytesIO(v))
    return path


def H(name, uuid, xapi, xen, **kw):
    d = {"name": name, "uuid": uuid, "xapi": xapi, "xen": xen}
    d.update(kw)
    return d


def main(data, outdir):
    os.makedirs(outdir, exist_ok=True)
    db = T.ReleaseDB(os.path.join(data, "8.3"))
    R4 = manifest(db, "8.3-May-25-U2")
    R2 = manifest(db, "8.3-Jan-25-U1")
    R1 = manifest(db, "8.3-Nov-24-U1")
    base = manifest(db, "8.3.0")
    out = {}

    # A: clean, latest release
    out["A_clean_latest"] = write_bundle(outdir, "A_clean_latest", "20250601120000",
                                         nvra_lines(R4), [H("xcp1", "u-a", "24.19.2", "4.17.5-7")],
                                         yumlog="May 14 10:00:01 Updated: xen-hypervisor-4.17.5-7.1.xcpng8.3.x86_64\n",
                                         xl="xen_version            : 4.17.5-7\n")

    # B: R1 level but xo-lite not installed -> indistinguishable from the unannounced xo-lite update
    b = {k: v for k, v in R1.items() if not k.startswith("xo-lite")}
    out["B_indistinguishable"] = write_bundle(outdir, "B_indistinguishable", "20241220120000",
                                              nvra_lines(b), [H("xcp2", "u-b", "24.19.2", "4.17.5-4")])

    # C: R4 but kernel still from base (excluded / partial update)
    c = dict(R4)
    c["kernel.x86_64"] = base["kernel.x86_64"]
    out["C_partial_kernel"] = write_bundle(outdir, "C_partial_kernel", "20250601120000",
                                           nvra_lines(c), [H("xcp3", "u-c", "24.19.2", "4.17.5-7")],
                                           yumlog="Jan 20 11:00:00 Updated: xapi-core-24.19.2-1.9.xcpng8.3.x86_64\n")

    # D: R2 + xen from xcp-ng-testing, testing repo left enabled
    d = dict(R2)
    for k in list(d):
        if k.startswith("xen-"):
            p = d[k]
            d[k] = (p[0], p[1], "4.17.5", "5.1.xcpng8.3", p[4])
    out["D_testing_xen"] = write_bundle(outdir, "D_testing_xen", "20250215120000", nvra_lines(d),
                                        [H("xcp4", "u-d", "24.19.2", "4.17.5-5")], testing="1")

    # E: R4 + unofficial sm hotfix + third-party + duplicate openssl-libs + epel,
    #    running Xen from R3 (reboot pending), stale xapi, heterogeneous pool
    e = dict(R4)
    for k in ("sm.x86_64", "sm-fairlock.x86_64"):
        p = e[k]
        e[k] = (p[0], p[1], p[2], "1.13.1.hotfix.xcpng8.3", p[4])
    e["zabbix-agent.x86_64"] = ("zabbix-agent", None, "6.0.30", "1.el7", "x86_64")
    txt = nvra_lines(e) + "openssl-libs-1.0.2k-26.1.xcpng8.3.x86_64\ngpg-pubkey-3fd3ac9e-5a4f2c3b\n"
    out["E_many_problems"] = write_bundle(
        outdir, "E_many_problems", "20250601120000", txt,
        [H("xcp5", "u-e", "24.19.1", "4.17.5-6", guid=["reboot_host"]),
         H("xcp6", "u-f", "24.19.2", "4.17.5-7")], local=0, extra_repo=EPEL)

    # H: R2 host that cherry-picked xen from R4
    h = dict(R2)
    for k in list(h):
        if k.startswith("xen-"):
            h[k] = R4[k]
    out["H_cherry_pick"] = write_bundle(outdir, "H_cherry_pick", "20250601120000", nvra_lines(h),
                                        [H("xcp7", "u-h", "24.19.2", "4.17.5-7")], fmt="tar.gz")

    # F: pool-wide zip containing two host tarballs
    zpath = os.path.join(outdir, "F_pool_bundle.zip")
    with zipfile.ZipFile(zpath, "w") as zf:
        zf.write(out["A_clean_latest"], "host1/A.tar.bz2")
        zf.write(out["C_partial_kernel"], "host2/C.tar.bz2")
    out["F_pool_bundle"] = zpath

    # G: bare rpm-qa.out
    g = os.path.join(outdir, "G_rpm-qa.out")
    open(g, "w").write(nvra_lines(R2))
    out["G_bare_rpmqa"] = g

    # I: extracted directory
    out["I_directory"] = write_bundle(outdir, "I_directory", "20250601120000", nvra_lines(R4),
                                      [H("xcp8", "u-i", "24.19.2", "4.17.5-7")], fmt="dir")
    for k, v in sorted(out.items()):
        print("%-22s %s" % (k, v))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
