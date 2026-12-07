#!/usr/bin/env python3
"""
Build the self-contained air-gapped Linux ARM64 universal distribution archive
for UnionTech OS (UOS Desktop 20: 1043 / 1050 / 1060 / 1070 / 1070 HWE, glibc 2.28,
as well as UOS V25 / Kylin V10 SP1 / V11, glibc >= 2.27).

Runs on Windows or Linux (Python 3.9+; uses stdlib compression.zstd on 3.14+,
or falls back to zstandard / zstd CLI). Does NOT modify any Kylin build artifacts
or scripts.
"""

import glob
import gzip
import hashlib
import io
import lzma
import os
import posixpath
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
import zipfile

from download_models import download_all as download_models

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARENT_CACHE = os.path.join(os.path.dirname(REPO_ROOT), "_build_cache")
CACHE_DIR = os.environ.get("UMI_BUILD_CACHE") or (
    PARENT_CACHE if os.path.isdir(PARENT_CACHE) else os.path.join(REPO_ROOT, "_build_cache")
)
DIST_DIR = os.path.join(REPO_ROOT, "dist")
TOP_DIR = "Umi-OCR_UOS_ARM64"
OUT_TAR = os.path.join(DIST_DIR, "Umi-OCR_UOS_ARM64.tar.gz")

PYTHON_URL = (
    "https://github.com/astral-sh/python-build-standalone/releases/download/"
    "20261201/cpython-3.11.18%2B20261201-aarch64-unknown-linux-gnu-install_only_stripped.tar.gz"
)

# Non-Qt ARM64 wheels (all verified GLIBC <= 2.27, GLIBCXX <= 3.4.22)
ARM64_NON_QT_PACKAGES = [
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

REQUIRED_WHEEL_PREFIXES = (
    "pymupdf-",
    "fonttools-",
    "pillow-",
    "psutil-",
    "pynput-",
    "python_xlib-",
    "zxing_cpp-",
    "onnxruntime-",
    "rapidocr-",
    "opencv_python_headless-",
    "numpy-",
    "pyclipper-",
    "shapely-",
)

# Skip Windows-only wheels and PyPI PySide6/shiboken6 (replaced by GLIBC-2.17 conda-forge builds)
SKIP_WHEELS_PREFIX = (
    "pyreadline3-",
    "colorama-",
    "PySide6-",
    "PySide6_Essentials-",
    "pyside6-",
    "pyside6_essentials-",
    "shiboken6-",
)

CONDA_MIRRORS = [
    "https://mirrors.tuna.tsinghua.edu.cn/anaconda/cloud/conda-forge/linux-aarch64",
    "https://mirrors.ustc.edu.cn/anaconda/cloud/conda-forge/linux-aarch64",
    "https://conda.anaconda.org/conda-forge/linux-aarch64",
]

# Exact pinned conda-forge linux-aarch64 packages (ALL verified GLIBC <= 2.17!)
CONDA_PYSIDE6 = "pyside6-6.8.0.2-py311habb2604_0.conda"
CONDA_QT6_MAIN = "qt6-main-6.8.0-h666f7c6_0.conda"
CONDA_LIBSTDCXX = "libstdcxx-14.2.0-h3f4de04_1.conda"
CONDA_LIBGCC = "libgcc-14.2.0-he277a41_1.conda"
CONDA_XCB_UTIL = "xcb-util-0.4.1-h5c728e9_2.conda"

# Private Qt6 third-party runtime libs -> unpacked into UmiOCR-data/.python/lib/
CONDA_QT6_RUNTIME_LIBS = [
    ("icu-75.1-hf9b3779_0.conda", ("libicudata.so.75", "libicui18n.so.75", "libicuuc.so.75")),
    ("double-conversion-3.3.0-h2f0025b_0.conda", ("libdouble-conversion.so.3",)),
    ("pcre2-10.44-h070dd5b_2.conda", ("libpcre2-16.so.0", "libpcre2-8.so.0")),
    ("zstd-1.5.6-h02f22dd_0.conda", ("libzstd.so.1",)),
    ("openssl-3.3.2-h86ecc28_0.conda", ("libssl.so.3", "libcrypto.so.3")),
    ("libjpeg-turbo-3.0.0-h31becfc_1.conda", ("libjpeg.so.8",)),
    ("libwebp-base-1.4.0-h31becfc_0.conda", ("libwebp.so.7", "libwebpdemux.so.2", "libwebpmux.so.3", "libsharpyuv.so.0")),
    ("libtiff-4.7.0-hca96517_2.conda", ("libtiff.so.6",)),
    ("lerc-4.0.0-hfdc4d58_1.conda", ("libLerc.so.4",)),
    ("libdeflate-1.22-h86ecc28_0.conda", ("libdeflate.so.0",)),
    ("liblzma-5.6.3-h86ecc28_1.conda", ("liblzma.so.5",)),
]

# Debian 10 (Buster) ARM64 mirrors & fallback .debs (GLIBC <= 2.28, matches UOS 1043~1070)
BUSTER_DEB_MIRRORS = [
    "https://mirrors.aliyun.com/debian-archive/debian",
    "https://archive.debian.org/debian",
]

BUSTER_DEBS = [
    "pool/main/x/xcb-util-cursor/libxcb-cursor0_0.1.1-4_arm64.deb",
    "pool/main/x/xcb-util-wm/libxcb-icccm4_0.4.1-1.1_arm64.deb",
    "pool/main/x/xcb-util-image/libxcb-image0_0.4.0-1+b2_arm64.deb",
    "pool/main/x/xcb-util-keysyms/libxcb-keysyms1_0.4.0-1+b2_arm64.deb",
    "pool/main/x/xcb-util-renderutil/libxcb-render-util0_0.3.9-1+b1_arm64.deb",
    "pool/main/x/xcb-util/libxcb-util0_0.3.8-3+b2_arm64.deb",
    "pool/main/libx/libxkbcommon/libxkbcommon0_0.8.2-1_arm64.deb",
    "pool/main/libx/libxkbcommon/libxkbcommon-x11-0_0.8.2-1_arm64.deb",
    "pool/main/libg/libglvnd/libopengl0_1.1.0-1_arm64.deb",
    "pool/main/libg/libglvnd/libglx0_1.1.0-1_arm64.deb",
    "pool/main/libg/libglvnd/libglvnd0_1.1.0-1_arm64.deb",
]

# Unused Qt6 modules skipped to avoid extra external dependencies (SQL/CUPS/Clang/EGLFS/Test)
SKIP_QT6_LIB_PREFIXES = (
    "libQt6Sql",
    "libQt6QmlLocalStorage",
    "libQt6Designer",
    "libQt6Help",
    "libQt6PrintSupport",
    "libQt6EglFS",
    "libQt6EglFs",
    "libQt6Test",
    "libQt6QuickTest",
    "libQt6QmlCompiler",
    "libQt6QuickVectorImage",
    "libQt6WebChannel",
    "libQt6WebSockets",
    "libQt6UiTools",
)

SKIP_QT6_QML_SUBPATHS = (
    "/tooling/",
    "lib/qt6/qml/Qt/test/",
    "lib/qt6/qml/QtQuick/LocalStorage/",
    "lib/qt6/qml/QtQuick/VectorImage/",
)

# PySide6 Python extension modules kept for Umi-OCR (LGPLv3, zero extra external deps)
KEEP_PYSIDE6_MODULES = {
    "QtCore",
    "QtGui",
    "QtWidgets",
    "QtQml",
    "QtQuick",
    "QtQuickControls2",
    "QtQuickWidgets",
    "QtNetwork",
    "QtOpenGL",
    "QtOpenGLWidgets",
    "QtSvg",
    "QtSvgWidgets",
    "QtDBus",
    "QtXml",
    "QtConcurrent",
}

KEEP_QT6_PLUGIN_DIRS = {
    "imageformats",
    "iconengines",
    "platforminputcontexts",
    "platformthemes",
    "networkinformation",
    "tls",
    "xcbglintegrations",
}

KEEP_QT6_PLATFORM_PLUGINS = {
    "libqxcb.so",
    "libqoffscreen.so",
    "libqminimal.so",
}

KEEP_QT6_TRANSLATION_PREFIXES = (
    "qt_zh_CN",
    "qtbase_zh_CN",
    "qtdeclarative_zh_CN",
    "qt_zh_TW",
    "qtbase_zh_TW",
    "qt_en",
    "qtbase_en",
    "qt_ja",
    "qtbase_ja",
    "qt_ko",
    "qtbase_ko",
    "qt_ru",
    "qtbase_ru",
)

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
    ".libs_cpp",
}

# Kylin top-level scripts/docs replaced by uos_arm64/ counterparts inside the UOS archive
SKIP_ROOT_FILES_FOR_UOS = {
    "umi-ocr.sh",
    "check_env.sh",
    "install_desktop.sh",
    "README_Kylin_ARM64.md",
}

QT_CONF_CONTENT = b"""[Paths]
Prefix = ..
Libraries = lib
Plugins = lib/qt6/plugins
QmlImports = lib/qt6/qml
ArchData = lib/qt6
Data = share/qt6
Translations = share/qt6/translations
"""


def decompress_zstd(data: bytes) -> bytes:
    try:
        from compression import zstd  # Python 3.14+ stdlib

        return zstd.decompress(data)
    except ImportError:
        pass
    try:
        import zstandard  # pip install zstandard

        with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)) as reader:
            return reader.read()
    except ImportError:
        pass
    proc = subprocess.run(["zstd", "-dc"], input=data, capture_output=True, check=True)
    return proc.stdout


def download_file(url: str, dst: str, headers=None, timeout=180):
    if os.path.isfile(dst) and os.path.getsize(dst) > 0:
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".part"
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)
    os.replace(tmp, dst)


def download_from_mirrors(rel_path: str, dst: str, mirrors, headers=None, timeout=180):
    if os.path.isfile(dst) and os.path.getsize(dst) > 0:
        return
    last_err = None
    for mirror in mirrors:
        url = f"{mirror}/{rel_path}"
        try:
            download_file(url, dst, headers=headers, timeout=timeout)
            return
        except Exception as e:
            last_err = e
            continue
    raise RuntimeError(f"Failed to download {rel_path} from all mirrors: {last_err}")


def read_conda_pkg_tar(conda_path: str) -> bytes:
    with zipfile.ZipFile(conda_path, "r") as zf:
        pkg_members = [n for n in zf.namelist() if n.startswith("pkg-") and n.endswith(".tar.zst")]
        if not pkg_members:
            raise RuntimeError(f"Invalid .conda archive (missing pkg-*.tar.zst): {conda_path}")
        return decompress_zstd(zf.read(pkg_members[0]))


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


def wheels_cache_complete(wheels_dir: str) -> bool:
    existing = [os.path.basename(p).lower() for p in glob.glob(os.path.join(wheels_dir, "*.whl"))]
    return all(any(fn.startswith(pfx) for fn in existing) for pfx in REQUIRED_WHEEL_PREFIXES)


def fetch_dependencies():
    py_tar = os.path.join(CACHE_DIR, "cpython-3.11.18-aarch64-linux-gnu.tar.gz")
    wheels_dir = os.path.join(CACHE_DIR, "wheels_arm64")
    conda_dir = os.path.join(CACHE_DIR, "conda_uos_arm64")
    debs_dir = os.path.join(CACHE_DIR, "debs_buster_arm64")
    os.makedirs(wheels_dir, exist_ok=True)
    os.makedirs(conda_dir, exist_ok=True)
    os.makedirs(debs_dir, exist_ok=True)

    print("[Step 1/5] Ensuring standalone ARM64 Python 3.11 (GLIBC 2.17)...", flush=True)
    download_file(PYTHON_URL, py_tar)

    print("[Step 2/5] Ensuring 10 multilingual ONNX models...", flush=True)
    download_models()

    print("[Step 3/5] Ensuring non-Qt Linux ARM64 Python 3.11 wheels (GLIBC <= 2.27)...", flush=True)
    if not wheels_cache_complete(wheels_dir):
        cmd = [
            sys.executable,
            "-m",
            "pip",
            "download",
            "--dest",
            wheels_dir,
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
            *ARM64_NON_QT_PACKAGES,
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
    else:
        print(f"  Reusing cached wheels in {wheels_dir}")

    print("[Step 4/5] Ensuring conda-forge ARM64 PySide6/Qt 6.8.0 & runtime deps (GLIBC 2.17)...", flush=True)
    all_conda = [
        CONDA_PYSIDE6,
        CONDA_QT6_MAIN,
        CONDA_LIBSTDCXX,
        CONDA_LIBGCC,
        CONDA_XCB_UTIL,
        *(pkg for pkg, _ in CONDA_QT6_RUNTIME_LIBS),
    ]
    for pkg in all_conda:
        dst = os.path.join(conda_dir, pkg)
        if not os.path.isfile(dst) or os.path.getsize(dst) == 0:
            print(f"  Downloading {pkg} ...", flush=True)
            download_from_mirrors(pkg, dst, CONDA_MIRRORS, timeout=180)

    print("[Step 5/5] Ensuring Debian 10 (Buster) ARM64 fallback .debs (GLIBC <= 2.28)...", flush=True)
    for rel in BUSTER_DEBS:
        dst = os.path.join(debs_dir, os.path.basename(rel))
        if not os.path.isfile(dst) or os.path.getsize(dst) == 0:
            print(f"  Downloading {os.path.basename(rel)} ...", flush=True)
            download_from_mirrors(
                rel,
                dst,
                BUSTER_DEB_MIRRORS,
                headers={"User-Agent": "Debian APT-HTTP/1.3"},
                timeout=60,
            )

    return py_tar, wheels_dir, conda_dir, debs_dir


def add_conda_lib_files(out_tf, seen, conda_path, allowed_prefixes, dst_dir, now):
    raw = read_conda_pkg_tar(conda_path)
    added = 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tf:
        file_cache = {}
        members = tf.getmembers()
        for m in members:
            if m.isfile():
                file_cache[m.name] = tf.extractfile(m).read()
        for m in members:
            name = m.name.lstrip("./")
            if not name.startswith("lib/") or name.count("/") != 1:
                continue
            bn = posixpath.basename(name)
            if not any(bn.startswith(pfx) for pfx in allowed_prefixes):
                continue
            # Skip unversioned dev symlinks like libzstd.so (keep .so.N and .so.N.M)
            if bn.endswith(".so"):
                continue
            arc = f"{dst_dir}/{bn}"
            if arc in seen:
                continue
            seen.add(arc)
            if m.issym():
                add_symlink_entry(out_tf, arc, posixpath.basename(m.linkname), now)
                added += 1
            elif m.islnk():
                ln = m.linkname.lstrip("./")
                if ln in file_cache:
                    add_bytes_entry(out_tf, arc, file_cache[ln], 0o755, now)
                    added += 1
            elif m.isfile():
                add_bytes_entry(out_tf, arc, file_cache[m.name], 0o755, now)
                added += 1
    return added


def build_tarball():
    t0 = time.time()
    py_tar, wheels_dir, conda_dir, debs_dir = fetch_dependencies()
    os.makedirs(DIST_DIR, exist_ok=True)
    now = int(time.time())
    seen = set()

    print(f"\nPacking {OUT_TAR} ...", flush=True)
    with tarfile.open(OUT_TAR, "w:gz", compresslevel=6) as out_tf:
        # 1. Source, plugins, ONNX models + UOS top-level scripts
        src_count = 0
        for root, dirs, files in os.walk(REPO_ROOT):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_SRC_NAMES)
            is_root = os.path.abspath(root) == os.path.abspath(REPO_ROOT)
            for fn in sorted(files):
                if fn in SKIP_SRC_NAMES or fn.endswith((".pyc", ".tar.gz", ".sha256")):
                    continue
                if is_root and fn in SKIP_ROOT_FILES_FOR_UOS:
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

        uos_scripts_dir = os.path.join(REPO_ROOT, "uos_arm64")
        for fn in ("umi-ocr.sh", "check_env.sh", "install_desktop.sh"):
            full = os.path.join(uos_scripts_dir, fn)
            data = open(full, "rb").read().replace(b"\r\n", b"\n")
            arc = f"{TOP_DIR}/{fn}"
            seen.add(arc)
            add_bytes_entry(out_tf, arc, data, 0o755, now)
            src_count += 1
        print(f"  [1/7] Added {src_count} source/model/UOS-script files.")

        # 2. Standalone ARM64 Python 3.11 (GLIBC 2.17)
        py_prefix = f"{TOP_DIR}/UmiOCR-data/.python"
        py_count = 0
        with tarfile.open(py_tar, "r:gz") as ptf:
            for m in ptf.getmembers():
                name = m.name.lstrip("./")
                if not name or name == "python":
                    continue
                sub = name[len("python/") :] if name.startswith("python/") else name
                if (
                    not sub
                    or "/test/" in sub
                    or sub.endswith("/test")
                    or "/idlelib/" in sub
                    or "/turtledemo/" in sub
                ):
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

        # Add qt.conf & qt6.conf next to python3.11 so Qt6 resolves plugins/qml cleanly
        for qconf_name in ("qt.conf", "qt6.conf"):
            arc = f"{py_prefix}/bin/{qconf_name}"
            if arc not in seen:
                seen.add(arc)
                add_bytes_entry(out_tf, arc, QT_CONF_CONTENT, 0o644, now)
        print(f"  [2/7] Streamed {py_count} embedded ARM64 Python 3.11 entries + qt.conf.")

        # 3. Non-Qt ARM64 wheels -> site-packages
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
        print(f"  [3/7] Unpacked {whl_count} non-Qt ARM64 wheels ({whl_files_count} files).")

        # 4. conda-forge Qt 6.8.0 (GLIBC 2.17) -> UmiOCR-data/.python/{lib,share/qt6}
        qt_raw = read_conda_pkg_tar(os.path.join(conda_dir, CONDA_QT6_MAIN))
        qt_count = 0
        with tarfile.open(fileobj=io.BytesIO(qt_raw), mode="r:") as qtf:
            for m in qtf.getmembers():
                name = m.name.lstrip("./")
                keep = False
                if name.startswith("lib/libQt6") and name.count("/") == 1:
                    bn = posixpath.basename(name)
                    if ".so." in bn and not any(bn.startswith(p) for p in SKIP_QT6_LIB_PREFIXES):
                        keep = True
                elif name.startswith("lib/qt6/plugins/"):
                    parts = name.split("/")
                    if len(parts) >= 5:
                        pdir, pfile = parts[3], parts[4]
                        if pdir == "platforms":
                            keep = pfile in KEEP_QT6_PLATFORM_PLUGINS
                        elif pdir in KEEP_QT6_PLUGIN_DIRS:
                            keep = True
                elif name.startswith("lib/qt6/qml/"):
                    parts = name.split("/")
                    if len(parts) >= 4:
                        qtop = parts[3]
                        if qtop in ("Qt", "QtCore", "QtQml", "QtQuick") and not any(
                            sp in name for sp in SKIP_QT6_QML_SUBPATHS
                        ):
                            keep = True
                elif name.startswith("share/qt6/translations/"):
                    bn = posixpath.basename(name)
                    if bn.endswith(".qm") and any(bn.startswith(p) for p in KEEP_QT6_TRANSLATION_PREFIXES):
                        keep = True

                if not keep or m.isdir():
                    continue
                arc = f"{py_prefix}/{name}"
                if arc in seen:
                    continue
                seen.add(arc)
                if m.issym():
                    add_symlink_entry(out_tf, arc, m.linkname, now)
                    qt_count += 1
                elif m.isfile():
                    data = qtf.extractfile(m).read()
                    mode = 0o755 if (data[:4] == b"\x7fELF" or ".so" in posixpath.basename(name)) else 0o644
                    add_bytes_entry(out_tf, arc, data, mode, now)
                    qt_count += 1
        print(f"  [4/7] Packed {qt_count} conda-forge Qt 6.8.0 runtime entries (GLIBC 2.17).")

        # 5. conda-forge PySide6 6.8.0.2 & shiboken6 (GLIBC 2.17)
        ps_raw = read_conda_pkg_tar(os.path.join(conda_dir, CONDA_PYSIDE6))
        ps_count = 0
        with tarfile.open(fileobj=io.BytesIO(ps_raw), mode="r:") as ptf:
            for m in ptf.getmembers():
                name = m.name.lstrip("./")
                keep = False
                if name.startswith(("lib/libshiboken6", "lib/libpyside6")) and name.count("/") == 1:
                    if ".so." in posixpath.basename(name):
                        keep = True
                elif name.startswith("lib/python3.11/site-packages/shiboken6/"):
                    if not name.endswith(".pyi") and "/__pycache__/" not in name:
                        keep = True
                elif name.startswith("lib/python3.11/site-packages/PySide6/"):
                    if name.endswith(".pyi") or "/__pycache__/" in name:
                        keep = False
                    elif name.endswith(".so"):
                        bn = posixpath.basename(name)
                        mod = bn.split(".", 1)[0]
                        keep = mod in KEEP_PYSIDE6_MODULES
                    else:
                        keep = True

                if not keep or m.isdir():
                    continue
                arc = f"{py_prefix}/{name}"
                if arc in seen:
                    continue
                seen.add(arc)
                if m.issym():
                    add_symlink_entry(out_tf, arc, m.linkname, now)
                    ps_count += 1
                elif m.isfile():
                    data = ptf.extractfile(m).read()
                    mode = 0o755 if (data[:4] == b"\x7fELF" or ".so" in posixpath.basename(name)) else 0o644
                    add_bytes_entry(out_tf, arc, data, mode, now)
                    ps_count += 1
        print(f"  [5/7] Packed {ps_count} conda-forge PySide6 6.8.0.2 entries (GLIBC 2.17).")

        # 6. Private Qt6 third-party runtime shared libraries (GLIBC 2.17) + conditional C++ runtime
        rt_count = 0
        for pkg, prefixes in CONDA_QT6_RUNTIME_LIBS:
            rt_count += add_conda_lib_files(
                out_tf, seen, os.path.join(conda_dir, pkg), prefixes, f"{py_prefix}/lib", now
            )

        cpp_prefix = f"{TOP_DIR}/UmiOCR-data/.libs_cpp"
        cpp_count = 0
        cpp_count += add_conda_lib_files(
            out_tf, seen, os.path.join(conda_dir, CONDA_LIBSTDCXX), ("libstdc++.so.6",), cpp_prefix, now
        )
        cpp_count += add_conda_lib_files(
            out_tf, seen, os.path.join(conda_dir, CONDA_LIBGCC), ("libgcc_s.so.1",), cpp_prefix, now
        )
        print(f"  [6/7] Packed {rt_count} Qt6 runtime libs + {cpp_count} conditional C++ runtime entries.")

        # 7. Debian 10 (Buster) ARM64 on-demand fallback libs (GLIBC <= 2.28) + conda-forge libxcb-util.so.1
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
        lib_count += add_conda_lib_files(
            out_tf, seen, os.path.join(conda_dir, CONDA_XCB_UTIL), ("libxcb-util.so.1",), libs_prefix, now
        )
        print(f"  [7/7] Packed {lib_count} Buster/conda-forge ARM64 fallback shared lib entries.")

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
