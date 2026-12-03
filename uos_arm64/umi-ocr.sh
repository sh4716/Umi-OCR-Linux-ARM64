#!/usr/bin/env bash
# ================================================================
# Umi-OCR 统信 UOS 桌面操作系统 (ARM64 / aarch64) 全版本通用离线启动脚本
# 适用范围：UOS 20 全系列（1043 / 1050 / 1060 / 1070 / 1070 HWE，glibc 2.28）
#          及 UOS V25 / Deepin 23 / 银河麒麟 V10 SP1 / V11 等所有 ARM64 桌面系统（glibc >= 2.27）
# 特点：内置独立 Python 3.11 + PySide6/Qt 6.8.0 (GLIBC 2.17 基线) + RapidOCR ONNX 多语言模型
#       无需联网、无需 apt/pip、不修改系统 glibc/libstdc++，解压即用。
# ================================================================

set -e

# 1. 解析脚本绝对路径与安装目录（兼容符号链接与含空格路径）
SOURCE="${BASH_SOURCE[0]}"
while [ -L "$SOURCE" ]; do
    DIR="$(cd -P "$(dirname "$SOURCE")" >/dev/null 2>&1 && pwd)"
    SOURCE="$(readlink "$SOURCE")"
    [[ "$SOURCE" != /* ]] && SOURCE="${DIR}/${SOURCE}"
done
SCRIPT_DIR="$(cd -P "$(dirname "$SOURCE")" >/dev/null 2>&1 && pwd)"
cd "$SCRIPT_DIR"

export UMI_APP_PATH="${SCRIPT_DIR}/umi-ocr.sh"

# 2. 解析额外启动开关（--software 强制软件渲染，解决部分国产显卡/旧内核驱动兼容问题）
ARGS=()
for arg in "$@"; do
    case "$arg" in
        --software)
            export UMI_SOFTWARE_RENDER=1
            export LIBGL_ALWAYS_SOFTWARE=1
            ;;
        *)
            ARGS+=("$arg")
            ;;
    esac
done

# 3. 隔离宿主系统 Python 与 Qt5 (DDE / UKUI) 环境变量，防止加载系统 Qt5 插件导致崩溃
unset PYTHONPATH PYTHONHOME
unset QT_QPA_PLATFORMTHEME QT_STYLE_OVERRIDE QT_PLUGIN_PATH QML_IMPORT_PATH QML2_IMPORT_PATH QT_QPA_PLATFORM_PLUGIN_PATH
export PYTHONNOUSERSITE=1
export PYTHONUTF8=1

# 保证 UTF-8 locale（避免中文路径编码异常）
if [ -z "${LANG:-}" ] || [ "${LANG}" = "C" ] || [ "${LANG}" = "POSIX" ]; then
    export LC_CTYPE="C.UTF-8"
fi

# 4. 定位内置独立 ARM64 Python 3.11 环境
PY_DIR="${SCRIPT_DIR}/UmiOCR-data/.python"
PY_BIN="${PY_DIR}/bin/python3.11"
if [ ! -x "$PY_BIN" ]; then
    PY_BIN="${PY_DIR}/bin/python3"
fi
if [ ! -x "$PY_BIN" ]; then
    echo "[Error] 未找到内置 ARM64 Python 解释器: ${PY_DIR}/bin/python3.11" >&2
    echo "请确认在 Linux 端使用 tar -xzf 完整解压离线包（不要在 Windows 上解压后再拷贝散文件，否则会丢失可执行权限和动态库软链接）。" >&2
    exit 1
fi

QT6_DIR="${PY_DIR}/lib/qt6"

# 5. 配置 Qt6 插件与 QML 模块路径
export QT_PLUGIN_PATH="${QT6_DIR}/plugins"
export QML_IMPORT_PATH="${QT6_DIR}/qml"
export QML2_IMPORT_PATH="${QT6_DIR}/qml"
export QT_QUICK_CONTROLS_STYLE="Basic"

# 6. 按需挂载高版本 C++ 运行库（libstdc++.so.6.0.33 + libgcc_s.so.1，GLIBC 2.17 基线）
#    - UOS 20 全系列 (1043/1050/1060/1070) 自带 GCC 8.3 (最高 GLIBCXX_3.4.25) -> 自动启用内置运行库
#    - 银河麒麟 V10 SP1 自带 GCC 9.4 (最高 GLIBCXX_3.4.28) -> 自动启用内置运行库
#    - 未来自带 GCC 14+/15+ 的新系统（已具备 GLIBCXX_3.4.32）-> 自动优先使用宿主运行库
CPP_DIR="${SCRIPT_DIR}/UmiOCR-data/.libs_cpp"
CPP_LD=""
if [ -d "$CPP_DIR" ]; then
    HOST_STDCPP=""
    for cand in \
        "/usr/lib/aarch64-linux-gnu/libstdc++.so.6" \
        "/lib/aarch64-linux-gnu/libstdc++.so.6" \
        "/usr/lib64/libstdc++.so.6" \
        "/lib64/libstdc++.so.6"
    do
        if [ -r "$cand" ]; then
            HOST_STDCPP="$cand"
            break
        fi
    done
    if [ -z "$HOST_STDCPP" ] || ! grep -aFq "GLIBCXX_3.4.32" "$HOST_STDCPP" 2>/dev/null; then
        CPP_LD="$CPP_DIR"
    fi
fi

# 7. 为部分精简或旧版 UOS/Linux 环境缺失的 XCB / OpenGL 分发库建立按需回退目录
#    仅补充系统尚未安装的库，绝不覆盖系统原生 libGL/libEGL/libX11/glibc。
LIBS_SRC="${SCRIPT_DIR}/UmiOCR-data/.libs"
LIBS_FALLBACK=""
if [ -d "$LIBS_SRC" ]; then
    LIBS_ACTIVE="/tmp/umi-ocr-uos-arm64-libs-$(id -u)"
    mkdir -p "$LIBS_ACTIVE"
    rm -f "${LIBS_ACTIVE}"/*.so* 2>/dev/null || true
    LD_CACHE="$(/sbin/ldconfig -p 2>/dev/null || ldconfig -p 2>/dev/null || true)"
    for f in "${LIBS_SRC}"/*.so*; do
        [ -e "$f" ] || continue
        base="$(basename "$f")"
        if ! printf '%s\n' "$LD_CACHE" | grep -Fq " ${base} " \
           && [ ! -e "/usr/lib/aarch64-linux-gnu/${base}" ] \
           && [ ! -e "/lib/aarch64-linux-gnu/${base}" ] \
           && [ ! -e "/usr/lib64/${base}" ] \
           && [ ! -e "/lib64/${base}" ]; then
            ln -sf "$f" "${LIBS_ACTIVE}/${base}"
        fi
    done
    LIBS_FALLBACK="${LIBS_ACTIVE}"
fi

EXTRA_LD="${PY_DIR}/lib"
if [ -n "$CPP_LD" ]; then
    EXTRA_LD="${EXTRA_LD}:${CPP_LD}"
fi
if [ -n "$LIBS_FALLBACK" ]; then
    EXTRA_LD="${EXTRA_LD}:${LIBS_FALLBACK}"
fi
export LD_LIBRARY_PATH="${EXTRA_LD}${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"

# 8. 处理无头模式（HEADLESS=true）与桌面 GUI 模式
XVFB_PID=""
cleanup() {
    if [ -n "$XVFB_PID" ]; then
        kill "$XVFB_PID" 2>/dev/null || true
    fi
}
trap cleanup EXIT

if [ "${HEADLESS:-false}" = "true" ]; then
    echo "Use headless mode (UOS ARM64 Universal)."
    export UMI_SOFTWARE_RENDER=1
    if command -v Xvfb >/dev/null 2>&1; then
        rm -f /tmp/.X99-lock 2>/dev/null || true
        Xvfb :99 -screen 0 1024x768x16 >/dev/null 2>&1 &
        XVFB_PID=$!
        export DISPLAY=:99
        export QT_QPA_PLATFORM="xcb"
        sleep 0.5
    else
        # 即使系统未安装 Xvfb，Qt6 内置 offscreen 插件也可直接运行无头 HTTP 服务
        export QT_QPA_PLATFORM="offscreen"
    fi
else
    echo "Use GUI mode (UOS ARM64 Universal)."
    if [ -z "${DISPLAY:-}" ] && [ -z "${WAYLAND_DISPLAY:-}" ]; then
        echo "[Error] 未检测到图形会话（\$DISPLAY 与 \$WAYLAND_DISPLAY 均为空）。" >&2
        echo "请在桌面终端中启动，或使用无头服务模式：HEADLESS=true ./umi-ocr.sh" >&2
        exit 1
    fi
    # 优先走 X11/XWayland (xcb) 以支持全局截图与热键功能
    if [ -z "${QT_QPA_PLATFORM:-}" ] && [ -n "${DISPLAY:-}" ]; then
        export QT_QPA_PLATFORM="xcb"
    fi
fi

# 9. 启动 Umi-OCR 主程序
exec "$PY_BIN" "${SCRIPT_DIR}/UmiOCR-data/main_linux.py" "${ARGS[@]}"
