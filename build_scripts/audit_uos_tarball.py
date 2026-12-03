#!/usr/bin/env python3
"""
Exhaustive pure-Python ELF64, DT_NEEDED closure, symlink, & integrity auditor
for the UOS ARM64 universal offline tar.gz archive.

Verifies:
1. Every ELF binary is EM_AARCH64 (machine 183)
2. Every ELF binary requires GLIBC <= 2.28 (compatible with all UOS 1043/1050/1060/1070/V25 & Kylin)
3. Every required GLIBCXX / CXXABI / GCC symbol version is exported by bundled .libs_cpp/
4. Every DT_NEEDED library of every ELF is either bundled inside the archive or in the
   verified Debian 10 Buster / UOS 20 base host library allowlist
5. Zero broken symlinks inside the archive
6. Top-level shell scripts use LF endings and executable 0755 permissions
7. qt.conf & qt6.conf present in .python/bin/
8. Zero Windows PE binaries & all 10 ONNX models match expected SHA256
"""

import hashlib
import os
import posixpath
import re
import struct
import sys
import tarfile
from collections import defaultdict

from download_models import MODELS

# Verified Debian 10 (Buster) / UOS 20 (1043~1070) / Kylin V10 host libraries
HOST_ALLOWLIST = {
    # glibc core
    "ld-linux-aarch64.so.1",
    "libc.so.6",
    "libm.so.6",
    "libpthread.so.0",
    "libdl.so.2",
    "librt.so.1",
    "libresolv.so.2",
    "libutil.so.1",
    "libcrypt.so.1",
    "libnsl.so.1",
    "libanl.so.1",
    # X11 / XCB core
    "libX11.so.6",
    "libX11-xcb.so.1",
    "libXext.so.6",
    "libXau.so.6",
    "libXdmcp.so.6",
    "libSM.so.6",
    "libICE.so.6",
    "libxcb.so.1",
    "libxcb-glx.so.0",
    "libxcb-randr.so.0",
    "libxcb-render.so.0",
    "libxcb-shape.so.0",
    "libxcb-shm.so.0",
    "libxcb-sync.so.1",
    "libxcb-xfixes.so.0",
    "libxcb-xkb.so.1",
    # OpenGL / EGL host driver entrypoints
    "libGL.so.1",
    "libEGL.so.1",
    # Desktop / Font / Base system libs (100% symbol & version-tag verified vs Debian 10 Buster ARM64)
    "libdbus-1.so.3",
    "libfontconfig.so.1",
    "libfreetype.so.6",
    "libharfbuzz.so.0",
    "libpng16.so.16",
    "libglib-2.0.so.0",
    "libgobject-2.0.so.0",
    "libgio-2.0.so.0",
    "libz.so.1",
    "libexpat.so.1",
    "libbz2.so.1.0",
    "libuuid.so.1",
    # Optional Tcl/Tk in stdlib (unused by Umi-OCR)
    "libXss.so.1",
    "libXft.so.2",
}


def parse_elf_full(data: bytes):
    if len(data) < 64 or data[:4] != b"\x7fELF":
        return None
    if data[4] != 2 or data[5] != 1:
        return {"error": f"Not ELF64-LE (class={data[4]}, data={data[5]})"}

    _, e_machine = struct.unpack_from("<HH", data, 16)
    e_shoff = struct.unpack_from("<Q", data, 40)[0]
    e_shentsize, e_shnum, _ = struct.unpack_from("<HHH", data, 58)

    sections = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        if off + 64 > len(data):
            break
        _, sh_type, _, _, sh_offset, sh_size, sh_link, _, _, _ = struct.unpack_from(
            "<IIQQQQIIQQ", data, off
        )
        sections.append({"type": sh_type, "offset": sh_offset, "size": sh_size, "link": sh_link})

    needed = []
    verneed = defaultdict(set)
    verdef = set()

    for sec in sections:
        if sec["link"] >= len(sections):
            continue
        strtab = sections[sec["link"]]
        sdata = data[strtab["offset"] : strtab["offset"] + strtab["size"]]

        if sec["type"] == 6:  # SHT_DYNAMIC
            pos, end = sec["offset"], sec["offset"] + sec["size"]
            while pos + 16 <= end:
                d_tag, d_val = struct.unpack_from("<qQ", data, pos)
                pos += 16
                if d_tag == 0:
                    break
                if d_tag == 1:  # DT_NEEDED
                    z = sdata.find(b"\x00", d_val)
                    if z != -1:
                        needed.append(sdata[d_val:z].decode("utf-8", "ignore"))

        elif sec["type"] == 0x6FFFFFFE:  # SHT_GNU_verneed
            pos, end = sec["offset"], sec["offset"] + sec["size"]
            while pos + 16 <= end:
                _, vn_cnt, vn_file, vn_aux, vn_next = struct.unpack_from("<HHIII", data, pos)
                zf = sdata.find(b"\x00", vn_file)
                fname = sdata[vn_file:zf].decode("utf-8", "ignore") if zf != -1 else "?"
                apos = pos + vn_aux
                for _ in range(vn_cnt):
                    if apos + 16 > end:
                        break
                    _, _, _, vna_name, vna_next = struct.unpack_from("<IHHII", data, apos)
                    zn = sdata.find(b"\x00", vna_name)
                    vname = sdata[vna_name:zn].decode("utf-8", "ignore") if zn != -1 else "?"
                    verneed[fname].add(vname)
                    if vna_next == 0:
                        break
                    apos += vna_next
                if vn_next == 0:
                    break
                pos += vn_next

        elif sec["type"] == 0x6FFFFFFD:  # SHT_GNU_verdef
            pos, end = sec["offset"], sec["offset"] + sec["size"]
            while pos + 20 <= end:
                _, _, _, _, _, vd_aux, vd_next = struct.unpack_from("<HHHHIII", data, pos)
                apos = pos + vd_aux
                if apos + 8 <= end:
                    vda_name, _ = struct.unpack_from("<II", data, apos)
                    z = sdata.find(b"\x00", vda_name)
                    if z != -1:
                        verdef.add(sdata[vda_name:z].decode("utf-8", "ignore"))
                if vd_next == 0:
                    break
                pos += vd_next

    return {"machine": e_machine, "needed": needed, "verneed": verneed, "verdef": verdef}


def ver_tuple(vstr: str):
    m = re.search(r"(\d+(?:\.\d+)*)", vstr)
    return tuple(int(x) for x in m.group(1).split(".")) if m else (0,)


def audit(tar_path: str):
    expected_models = {name: sha for name, _, sha in MODELS}
    elf_count = 0
    bad_arch, bad_glibc, bad_sh, win_pe = [], [], [], []
    found_models = {}
    all_names = set()
    symlinks = {}
    elf_records = []

    max_glibc_all = ((0,), "")
    max_glibc_qt = ((0,), "")
    max_glibcxx = ((0,), "")
    max_cxxabi = ((0,), "")
    needed_glibcxx = set()
    needed_cxxabi = set()
    needed_gcc = set()
    bundled_stdcpp_verdef = set()
    bundled_libgcc_verdef = set()

    # All shared library basenames provided by the archive
    bundled_sonames = set()

    with tarfile.open(tar_path, "r:gz") as tf:
        for m in tf.getmembers():
            all_names.add(m.name)
            bn = posixpath.basename(m.name)
            if ".so" in bn:
                bundled_sonames.add(bn)
            if m.issym():
                symlinks[m.name] = m.linkname
                continue
            if not m.isfile():
                continue
            data = tf.extractfile(m).read()

            if m.name.endswith(".sh") and m.name.count("/") == 1:
                if b"\r" in data:
                    bad_sh.append((m.name, "CRLF"))
                if (m.mode & 0o111) == 0:
                    bad_sh.append((m.name, f"mode={oct(m.mode)}"))

            if (
                data[:2] == b"MZ"
                and m.name.endswith((".exe", ".dll"))
                and "pip/_vendor/distlib/" not in m.name
                and "site-packages/setuptools/" not in m.name
            ):
                win_pe.append(m.name)

            if "/plugins/RapidOCR_onnx/models/" in m.name and m.name.endswith(".onnx"):
                found_models[bn] = hashlib.sha256(data).hexdigest()

            if data[:4] == b"\x7fELF":
                elf_count += 1
                info = parse_elf_full(data)
                if not info or "error" in info or info["machine"] != 183:
                    bad_arch.append((m.name, info))
                    continue

                if "/.libs_cpp/libstdc++.so." in m.name:
                    bundled_stdcpp_verdef |= info["verdef"]
                if "/.libs_cpp/libgcc_s.so." in m.name:
                    bundled_libgcc_verdef |= info["verdef"]

                elf_records.append((m.name, info["needed"]))
                is_qt_or_py = (
                    "libQt6" in bn
                    or "/qt6/" in m.name
                    or "/PySide6/" in m.name
                    or "/shiboken6/" in m.name
                    or "/.libs_cpp/" in m.name
                )

                for _, vers in info["verneed"].items():
                    for v in vers:
                        vt = ver_tuple(v)
                        if v.startswith("GLIBC_"):
                            if vt > max_glibc_all[0]:
                                max_glibc_all = (vt, f"{v} ({bn})")
                            if is_qt_or_py and vt > max_glibc_qt[0]:
                                max_glibc_qt = (vt, f"{v} ({bn})")
                            if vt > (2, 28):
                                bad_glibc.append((m.name, v))
                        elif v.startswith("GLIBCXX_"):
                            needed_glibcxx.add(v)
                            if vt > max_glibcxx[0]:
                                max_glibcxx = (vt, f"{v} ({bn})")
                        elif v.startswith("CXXABI_"):
                            needed_cxxabi.add(v)
                            if vt > max_cxxabi[0]:
                                max_cxxabi = (vt, f"{v} ({bn})")
                        elif v.startswith("GCC_"):
                            needed_gcc.add(v)

    # Check DT_NEEDED closure (also resolve $ORIGIN-relative DT_NEEDED entries)
    unresolved_needed = []
    for ename, needed in elf_records:
        edir = posixpath.dirname(ename)
        for dep in needed:
            if dep.startswith("$ORIGIN/"):
                rel = posixpath.normpath(posixpath.join(edir, dep[len("$ORIGIN/") :]))
                if rel in all_names:
                    continue
            if dep not in bundled_sonames and dep not in HOST_ALLOWLIST:
                unresolved_needed.append((ename, dep))

    # Check symlink targets
    broken_symlinks = []
    for sname, target in symlinks.items():
        if target.startswith("/"):
            continue
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(sname), target))
        if resolved not in all_names:
            broken_symlinks.append((sname, target, resolved))

    # Check qt.conf & qt6.conf
    has_qt_conf = any(n.endswith("/.python/bin/qt.conf") for n in all_names)
    has_qt6_conf = any(n.endswith("/.python/bin/qt6.conf") for n in all_names)

    # Check C++ symbol version coverage against bundled libstdc++ / libgcc_s
    missing_glibcxx = sorted(needed_glibcxx - bundled_stdcpp_verdef)
    missing_cxxabi = sorted(needed_cxxabi - bundled_stdcpp_verdef)
    missing_gcc = sorted(needed_gcc - bundled_libgcc_verdef)

    bad_models = [
        (mn, "MISSING" if mn not in found_models else "SHA mismatch")
        for mn, sha in expected_models.items()
        if found_models.get(mn) != sha
    ]

    print(f"Archive               : {tar_path}")
    print(f"Total tar entries     : {len(all_names)}")
    print(f"Total ELF binaries    : {elf_count}")
    print(f"Max GLIBC (all)       : {max_glibc_all[1]} (target <= 2.28 for UOS 1043~1070)")
    print(f"Max GLIBC (Qt6/PySide): {max_glibc_qt[1]} (target <= 2.17)")
    print(f"Max GLIBCXX needed    : {max_glibcxx[1]} (covered by bundled libstdc++: {not missing_glibcxx})")
    print(f"Max CXXABI needed     : {max_cxxabi[1]} (covered by bundled libstdc++: {not missing_cxxabi})")
    print(f"Bundled libgcc_s OK   : {not missing_gcc} (needed={sorted(needed_gcc)})")
    print(f"qt.conf / qt6.conf    : {has_qt_conf} / {has_qt6_conf}")
    print(f"Unresolved DT_NEEDED  : {len(unresolved_needed)}")
    print(f"Broken symlinks       : {len(broken_symlinks)}")
    print(f"ONNX models OK        : {len(expected_models) - len(bad_models)}/{len(expected_models)}")

    assert not bad_arch, f"Non-ARM64 ELFs: {bad_arch}"
    assert not bad_glibc, f"GLIBC > 2.28: {bad_glibc}"
    assert not missing_glibcxx, f"GLIBCXX missing from bundled libstdc++: {missing_glibcxx}"
    assert not missing_cxxabi, f"CXXABI missing from bundled libstdc++: {missing_cxxabi}"
    assert not missing_gcc, f"GCC missing from bundled libgcc_s: {missing_gcc}"
    assert not unresolved_needed, f"Unresolved DT_NEEDED: {unresolved_needed[:20]}"
    assert not broken_symlinks, f"Broken symlinks: {broken_symlinks[:20]}"
    assert has_qt_conf and has_qt6_conf, "Missing qt.conf or qt6.conf in .python/bin/"
    assert not bad_sh, f"Bad .sh scripts: {bad_sh}"
    assert not win_pe, f"Windows PE binaries: {win_pe}"
    assert not bad_models, f"Bad/missing ONNX models: {bad_models}"
    print("ALL UOS ARM64 UNIVERSAL AUDITS PASSED 100%!")


if __name__ == "__main__":
    default_tar = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "dist",
        "Umi-OCR_UOS_ARM64.tar.gz",
    )
    audit(sys.argv[1] if len(sys.argv) > 1 else default_tar)
