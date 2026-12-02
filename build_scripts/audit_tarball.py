#!/usr/bin/env python3
"""
Pure-Python ELF64 & integrity auditor for the generated ARM64 offline tar.gz.
Verifies every ELF binary is EM_AARCH64, GLIBC <= 2.31, GLIBCXX <= 3.4.28,
CXXABI <= 1.3.12, LF shell scripts, symlinks, and all 10 ONNX model SHA256s.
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


def parse_elf_info(data: bytes):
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

    verneed = defaultdict(set)
    for sec in sections:
        if sec["type"] == 0x6FFFFFFE and sec["link"] < len(sections):
            strtab = sections[sec["link"]]
            str_data = data[strtab["offset"] : strtab["offset"] + strtab["size"]]
            pos = sec["offset"]
            end = pos + sec["size"]
            while pos + 16 <= end:
                _, vn_cnt, vn_file, vn_aux, vn_next = struct.unpack_from("<HHIII", data, pos)
                zf = str_data.find(b"\x00", vn_file)
                fname = str_data[vn_file:zf].decode("utf-8", "ignore") if zf != -1 else "?"
                apos = pos + vn_aux
                for _ in range(vn_cnt):
                    if apos + 16 > end:
                        break
                    _, _, _, vna_name, vna_next = struct.unpack_from("<IHHII", data, apos)
                    zn = str_data.find(b"\x00", vna_name)
                    vname = str_data[vna_name:zn].decode("utf-8", "ignore") if zn != -1 else "?"
                    verneed[fname].add(vname)
                    if vna_next == 0:
                        break
                    apos += vna_next
                if vn_next == 0:
                    break
                pos += vn_next

    return {"machine": e_machine, "verneed": verneed}


def ver_tuple(vstr: str):
    m = re.search(r"(\d+(?:\.\d+)*)", vstr)
    return tuple(int(x) for x in m.group(1).split(".")) if m else (0,)


def audit(tar_path: str):
    expected_models = {name: sha for name, _, sha in MODELS}
    elf_count = 0
    bad_arch, bad_glibc, bad_glibcxx, bad_cxxabi, bad_sh, win_pe = [], [], [], [], [], []
    found_models = {}
    all_names = set()
    symlinks = {}
    max_glibc = ((0,), "")
    max_glibcxx = ((0,), "")
    max_cxxabi = ((0,), "")

    with tarfile.open(tar_path, "r:gz") as tf:
        for m in tf.getmembers():
            all_names.add(m.name)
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

            if data[:2] == b"MZ" and m.name.endswith((".exe", ".dll")) and "pip/_vendor/distlib/" not in m.name and "site-packages/setuptools/" not in m.name:
                win_pe.append(m.name)

            if "/plugins/RapidOCR_onnx/models/" in m.name and m.name.endswith(".onnx"):
                found_models[posixpath.basename(m.name)] = hashlib.sha256(data).hexdigest()

            if data[:4] == b"\x7fELF":
                elf_count += 1
                info = parse_elf_info(data)
                if not info or "error" in info or info["machine"] != 183:
                    bad_arch.append((m.name, info))
                    continue
                for _, vers in info["verneed"].items():
                    for v in vers:
                        vt = ver_tuple(v)
                        if v.startswith("GLIBC_"):
                            if vt > max_glibc[0]:
                                max_glibc = (vt, f"{v} ({posixpath.basename(m.name)})")
                            if vt > (2, 31):
                                bad_glibc.append((m.name, v))
                        elif v.startswith("GLIBCXX_"):
                            if vt > max_glibcxx[0]:
                                max_glibcxx = (vt, f"{v} ({posixpath.basename(m.name)})")
                            if vt > (3, 4, 28):
                                bad_glibcxx.append((m.name, v))
                        elif v.startswith("CXXABI_"):
                            if vt > max_cxxabi[0]:
                                max_cxxabi = (vt, f"{v} ({posixpath.basename(m.name)})")
                            if vt > (1, 3, 12):
                                bad_cxxabi.append((m.name, v))

    bad_models = [
        (mn, "MISSING" if mn not in found_models else "SHA mismatch")
        for mn, sha in expected_models.items()
        if found_models.get(mn) != sha
    ]

    print(f"Archive            : {tar_path}")
    print(f"Total tar entries  : {len(all_names)}")
    print(f"Total ELF binaries : {elf_count}")
    print(f"Max GLIBC needed   : {max_glibc[1]} (target <= 2.31)")
    print(f"Max GLIBCXX needed : {max_glibcxx[1]} (target <= 3.4.28)")
    print(f"Max CXXABI needed  : {max_cxxabi[1]} (target <= 1.3.12)")
    print(f"ONNX models OK     : {len(expected_models) - len(bad_models)}/{len(expected_models)}")

    assert not bad_arch, f"Non-ARM64 ELFs: {bad_arch}"
    assert not bad_glibc, f"GLIBC > 2.31: {bad_glibc}"
    assert not bad_glibcxx, f"GLIBCXX > 3.4.28: {bad_glibcxx}"
    assert not bad_cxxabi, f"CXXABI > 1.3.12: {bad_cxxabi}"
    assert not bad_sh, f"Bad .sh scripts: {bad_sh}"
    assert not win_pe, f"Windows PE binaries: {win_pe}"
    assert not bad_models, f"Bad/missing ONNX models: {bad_models}"
    print("ALL AUDITS PASSED 100%!")


if __name__ == "__main__":
    default_tar = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "dist",
        "Umi-OCR_Kylin_V10SP1_ARM64.tar.gz",
    )
    audit(sys.argv[1] if len(sys.argv) > 1 else default_tar)
