#!/usr/bin/env python3
"""
Build the self-contained air-gapped Linux ARM64 (Kylin V10 SP1, glibc >= 2.31)
tar.gz distribution archive on Windows or Linux.
"""

import glob
import gzip
import hashlib
import io
import lzma
import os
import posixpath
import subprocess
import sys
import tarfile
import time
import urllib.request
import zipfile

from download_models import download_all as download_models

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(REPO_ROOT, "_build_cache")
DIST_DIR = os.path.join(REPO_ROOT, "dist")
TOP_DIR = "Umi-OCR_Kylin_ARM64"
OUT_TAR = os.path.join(DIST_DIR, "Umi-OCR_Kylin_V10SP1_ARM64.tar.gz")

PYTHON_URL = (
    "https://github.com/astral-sh/python-build-standalone/releases/download/"
    "20261201/cpython-3.11.18%2B20261201-aarch64-unknown-linux-gnu-install_only_stripped.tar.gz"
)

ARM64_PACKAGES = [
    "PySide6-Essentials==6.8.0.2",
    "shiboken6==6.8.0.2",
    "PyMuPDF==1.26.7",
    "fonttools==4.59.2",
    "pillow==11.3.0",
    "psutil==7.2.2",
    "python-xlib==0.33",
    "zxing-cpp==3.1.1",
    "onnxruntime==1.20.1",
    "rapidocr==3.10.0",
    "opencv-python-headless==4.11.0.86",
    "numpy==2.2.6",
    "pyclipper==1.4.0",
    "shapely==2.1.2",
]

# Pure-Python packages downloaded with --no-deps so Linux build hosts do not fail
# resolving pynput's source-only evdev>=1.3 marker (X11 desktops use python-xlib + six).
ARM64_NO_DEPS_PACKAGES = [
    "pynput==1.8.2",
]

FOCAL_DEB_MIRRORS = [
    "https://mirrors.aliyun.com/ubuntu-ports",
    "https://mirrors.ustc.edu.cn/ubuntu-ports",
    "http://ports.ubuntu.com/ubuntu-ports",
]

FOCAL_DEBS = [
    "pool/universe/x/xcb-util-cursor/libxcb-cursor0_0.1.1-4ubuntu1_arm64.deb",
    "pool/main/x/xcb-util-wm/libxcb-icccm4_0.4.1-1.1_arm64.deb",
    "pool/main/x/xcb-util-image/libxcb-image0_0.4.0-1build1_arm64.deb",
    "pool/main/x/xcb-util-keysyms/libxcb-keysyms1_0.4.0-1build1_arm64.deb",
    "pool/main/x/xcb-util-renderutil/libxcb-render-util0_0.3.9-1build1_arm64.deb",
    "pool/main/x/xcb-util/libxcb-util1_0.4.0-0ubuntu3_arm64.deb",
    "pool/main/libx/libxkbcommon/libxkbcommon-x11-0_0.10.0-1_arm64.deb",
    "pool/main/b/brotli/libbrotli1_1.0.7-6build1_arm64.deb",
    "pool/main/libz/libzstd/libzstd1_1.4.4+dfsg-3_arm64.deb",
]

SKIP_WHEELS_PREFIX = ("pyreadline3-", "colorama-", "PySide6-6.8.0.2-")
SKIP_SRC_NAMES = {
    ".git",
    ".github",
    ".gitignore",
    ".gitattributes",
    "_build_cache",
    "dist",
    "build",
    "build_scripts",
    "uos_arm64",
    "__pycache__",
    ".settings",
    ".pre_settings",
    "logs",
    "temp_doc",
    "umi_temp_image.png",
    "themes.json",
    ".python",
    ".libs",
}


def download_file(url: str, dst: str, headers=None):
    if os.path.isfile(dst) and os.path.getsize(dst) > 0:
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=180) as r, open(dst, "wb") as f:
        while True:
            chunk = r.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)


def fetch_dependencies():
    py_tar = os.path.join(CACHE_DIR, "cpython-3.11.18-aarch64-linux-gnu.tar.gz")
    wheels_dir = os.path.join(CACHE_DIR, "wheels_arm64")
    debs_dir = os.path.join(CACHE_DIR, "debs_focal_arm64")
    os.makedirs(wheels_dir, exist_ok=True)
    os.makedirs(debs_dir, exist_ok=True)

    print("[Step 1/4] Ensuring standalone ARM64 Python 3.11...", flush=True)
    download_file(PYTHON_URL, py_tar)

    print("[Step 2/4] Ensuring 10 multilingual ONNX models...", flush=True)
    download_models()

    print("[Step 3/4] Downloading Linux ARM64 Python 3.11 wheels...", flush=True)
    cmd = [
        sys.executable,
        "-m",
        "pip",
        "download",
        "--dest",
        wheels_dir,
        "--platform",
        "manylinux_2_31_aarch64",
        "--platform",
        "manylinux_2_28_aarch64",
        "--platform",
        "manylinux_2_27_aarch64",
        "--platform",
        "manylinux_2_26_aarch64",
        "--platform",
        "manylinux_2_24_aarch64",
        "--platform",
        "manylinux_2_17_aarch64",
        "--platform",
        "manylinux2014_aarch64",
        "--platform",
        "linux_aarch64",
        "--python-version",
        "3.11",
        "--implementation",
        "cp",
        "--abi",
        "cp311",
        "--only-binary=:all:",
        *ARM64_PACKAGES,
    ]
    subprocess.run(cmd, check=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "download",
            "--dest",
            wheels_dir,
            "--no-deps",
            "--only-binary=:all:",
            *ARM64_NO_DEPS_PACKAGES,
        ],
        check=True,
    )

    print("[Step 4/4] Downloading Ubuntu 20.04 focal ARM64 XCB helper .debs...", flush=True)
    for rel in FOCAL_DEBS:
        dst = os.path.join(debs_dir, os.path.basename(rel))
        if os.path.isfile(dst) and os.path.getsize(dst) > 0:
            continue
        ok = False
        for mirror in FOCAL_DEB_MIRRORS:
            try:
                download_file(
                    f"{mirror}/{rel}",
                    dst,
                    headers={"User-Agent": "Debian APT-HTTP/1.3"},
                )
                ok = True
                break
            except Exception:
                continue
        if not ok:
            raise RuntimeError(f"Failed to download {rel} from all mirrors")

    return py_tar, wheels_dir, debs_dir


def extract_deb_members(deb_bytes: bytes):
    assert deb_bytes[:8] == b"!<arch>\n"
    pos = 8
    out = []
    while pos + 60 <= len(deb_bytes):
        hdr = deb_bytes[pos : pos + 60]
        name = hdr[:16].decode("ascii").strip().rstrip("/")
        size = int(hdr[48:58].decode("ascii").strip())
        pos += 60
        payload = deb_bytes[pos : pos + size]
        pos += size + (size % 2)
        if name.startswith("data.tar"):
            if name.endswith(".xz"):
                tar_bytes = lzma.decompress(payload)
            elif name.endswith(".gz"):
                tar_bytes = gzip.decompress(payload)
            else:
                tar_bytes = payload
            with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as dtf:
                for m in dtf.getmembers():
                    bn = posixpath.basename(m.name)
                    if ".so" not in bn:
                        continue
                    if m.isfile():
                        out.append((bn, False, dtf.extractfile(m).read()))
                    elif m.issym():
                        out.append((bn, True, posixpath.basename(m.linkname)))
    return out


def add_bytes_entry(tf, arcname, data, mode, mtime):
    ti = tarfile.TarInfo(name=arcname)
    ti.size = len(data)
    ti.mode = mode
    ti.uid = ti.gid = 0
    ti.uname = ti.gname = "root"
    ti.mtime = mtime
    tf.addfile(ti, io.BytesIO(data))


def add_symlink_entry(tf, arcname, linkname, mtime):
    ti = tarfile.TarInfo(name=arcname)
    ti.type = tarfile.SYMTYPE
    ti.linkname = linkname
    ti.mode = 0o777
    ti.uid = ti.gid = 0
    ti.uname = ti.gname = "root"
    ti.mtime = mtime
    tf.addfile(ti)


def build_tarball():
    t0 = time.time()
    py_tar, wheels_dir, debs_dir = fetch_dependencies()
    os.makedirs(DIST_DIR, exist_ok=True)
    now = int(time.time())
    seen = set()

    print(f"\nPacking {OUT_TAR} ...", flush=True)
    with tarfile.open(OUT_TAR, "w:gz", compresslevel=6) as out_tf:
        # 1. Source, scripts, plugins, ONNX models
        src_count = 0
        for root, dirs, files in os.walk(REPO_ROOT):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_SRC_NAMES)
            for fn in sorted(files):
                if fn in SKIP_SRC_NAMES or fn.endswith((".pyc", ".tar.gz", ".sha256")):
                    continue
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, REPO_ROOT).replace("\\", "/")
                arc = f"{TOP_DIR}/{rel}"
                if arc in seen:
                    continue
                seen.add(arc)
                data = open(full, "rb").read()
                if fn.endswith(".sh"):
                    data = data.replace(b"\r\n", b"\n")
                    mode = 0o755
                else:
                    mode = 0o644
                add_bytes_entry(out_tf, arc, data, mode, now)
                src_count += 1
        print(f"  [1/4] Added {src_count} source/model/script files.")

        # 2. Standalone ARM64 Python 3.11
        py_prefix = f"{TOP_DIR}/UmiOCR-data/.python"
        py_count = 0
        with tarfile.open(py_tar, "r:gz") as ptf:
            for m in ptf.getmembers():
                name = m.name.lstrip("./")
                if not name or name == "python":
                    continue
                sub = name[len("python/") :] if name.startswith("python/") else name
                if not sub or "/test/" in sub or sub.endswith("/test") or "/idlelib/" in sub or "/turtledemo/" in sub:
                    continue
                arc = f"{py_prefix}/{sub}"
                if arc in seen:
                    continue
                seen.add(arc)
                ti = tarfile.TarInfo(name=arc)
                ti.mode = m.mode
                ti.uid = ti.gid = 0
                ti.uname = ti.gname = "root"
                ti.mtime = m.mtime
                ti.type = m.type
                if m.issym():
                    ti.linkname = m.linkname
                    out_tf.addfile(ti)
                elif m.islnk():
                    ln = m.linkname.lstrip("./")
                    if ln.startswith("python/"):
                        ln = f"{py_prefix}/{ln[len('python/'):]}"
                    ti.linkname = ln
                    out_tf.addfile(ti)
                elif m.isdir():
                    out_tf.addfile(ti)
                elif m.isfile():
                    ti.size = m.size
                    out_tf.addfile(ti, ptf.extractfile(m))
                py_count += 1
        print(f"  [2/4] Streamed {py_count} embedded ARM64 Python 3.11 entries.")

        # 3. ARM64 wheels -> site-packages
        sp_prefix = f"{py_prefix}/lib/python3.11/site-packages"
        whl_count = 0
        whl_files_count = 0
        for whl in sorted(glob.glob(os.path.join(wheels_dir, "*.whl"))):
            wbn = os.path.basename(whl)
            if any(wbn.startswith(p) for p in SKIP_WHEELS_PREFIX):
                continue
            whl_count += 1
            with zipfile.ZipFile(whl, "r") as zf:
                for zi in zf.infolist():
                    if zi.is_dir():
                        continue
                    fn = zi.filename.replace("\\", "/")
                    if ".data/" in fn:
                        if ".data/purelib/" in fn:
                            fn = fn.split(".data/purelib/", 1)[1]
                        elif ".data/platlib/" in fn:
                            fn = fn.split(".data/platlib/", 1)[1]
                        else:
                            continue
                    if fn.endswith(".pyi"):
                        continue
                    arc = f"{sp_prefix}/{fn}"
                    if arc in seen:
                        continue
                    seen.add(arc)
                    data = zf.read(zi)
                    zmode = (zi.external_attr >> 16) & 0o777
                    bn = posixpath.basename(fn)
                    if data[:4] == b"\x7fELF" or ".so" in bn or "/libexec/" in fn or bn.endswith(".sh"):
                        mode = 0o755
                    elif zmode:
                        mode = zmode | 0o644
                    else:
                        mode = 0o644
                    add_bytes_entry(out_tf, arc, data, mode, now)
                    whl_files_count += 1
        print(f"  [3/4] Unpacked {whl_count} ARM64 wheels ({whl_files_count} files).")

        # 4. Ubuntu 20.04 focal ARM64 XCB fallback libs
        libs_prefix = f"{TOP_DIR}/UmiOCR-data/.libs"
        lib_count = 0
        for deb in sorted(glob.glob(os.path.join(debs_dir, "*.deb"))):
            for bn, is_sym, val in extract_deb_members(open(deb, "rb").read()):
                arc = f"{libs_prefix}/{bn}"
                if arc in seen:
                    continue
                seen.add(arc)
                if is_sym:
                    add_symlink_entry(out_tf, arc, val, now)
                else:
                    add_bytes_entry(out_tf, arc, val, 0o755, now)
                lib_count += 1
        print(f"  [4/4] Packed {lib_count} focal ARM64 fallback shared lib entries.")

    h = hashlib.sha256()
    with open(OUT_TAR, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    digest = h.hexdigest()
    sha_file = OUT_TAR + ".sha256"
    with open(sha_file, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"{digest}  {os.path.basename(OUT_TAR)}\n")

    print(f"\nDONE in {time.time() - t0:.1f}s!")
    print(f"Archive : {OUT_TAR} ({os.path.getsize(OUT_TAR) / 1024 / 1024:.2f} MB)")
    print(f"SHA256  : {digest}")


if __name__ == "__main__":
    build_tarball()
