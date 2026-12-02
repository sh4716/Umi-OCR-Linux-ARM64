#!/usr/bin/env bash
# ================================================================
# Umi-OCR 银河麒麟桌面操作系统 V10 SP1 (ARM64 / aarch64) 离线启动脚本
# 特点：内置独立 Python 3.11 + PySide6 (Qt6) + RapidOCR ONNX 多语言模型
#       无需联网、无需 apt/pip 安装依赖，解压即用。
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

# 2. 解析额外启动开关（--software 强制软件渲染，解决部分国产显卡驱动兼容问题）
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

# 3. 隔离宿主系统 Python 与 Qt5 (UKUI) 环境变量，防止冲突
unset PYTHONPATH PYTHONHOME
unset QT_QPA_PLATFORMTHEME QT_STYLE_OVERRIDE QT_PLUGIN_PATH QML_IMPORT_PATH QML2_IMPORT_PATH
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
    echo "请确认使用 tar -xzf 完整解压离线包（避免从 Windows 直接拷贝导致可执行权限和软链接丢失）。" >&2
    exit 1
fi

PY_SITE="${PY_DIR}/lib/python3.11/site-packages"
PYSIDE_QT_DIR="${PY_SITE}/PySide6/Qt"

# 5. 配置 Qt6 插件与 QML 模块路径
export QT_PLUGIN_PATH="${PYSIDE_QT_DIR}/plugins"
export QML_IMPORT_PATH="${PYSIDE_QT_DIR}/qml"
export QML2_IMPORT_PATH="${PYSIDE_QT_DIR}/qml"
export QT_QUICK_CONTROLS_STYLE="Basic"

# 6. 为麒麟 V10 SP1 可能缺失的系统动态库（如 libxcb-cursor.so.0）建立按需回退目录
#    仅补充系统尚未安装的库，不覆盖系统已有的核心图形/系统库。
LIBS_SRC="${SCRIPT_DIR}/UmiOCR-data/.libs"
LIBS_FALLBACK=""
if [ -d "$LIBS_SRC" ]; then
    LIBS_ACTIVE="/tmp/umi-ocr-arm64-libs-$(id -u)"
    mkdir -p "$LIBS_ACTIVE"
    rm -f "${LIBS_ACTIVE}"/*.so* 2>/dev/null || true
    LD_CACHE="$(/sbin/ldconfig -p 2>/dev/null || ldconfig -p 2>/dev/null || true)"
    for f in "${LIBS_SRC}"/*.so*; do
        [ -e "$f" ] || continue
        base="$(basename "$f")"
        if ! printf '%s\n' "$LD_CACHE" | grep -Fq " ${base} " \
           && [ ! -e "/usr/lib/aarch64-linux-gnu/${base}" ] \
           && [ ! -e "/lib/aarch64-linux-gnu/${base}" ]; then
            ln -sf "$f" "${LIBS_ACTIVE}/${base}"
        fi
    done
    LIBS_FALLBACK="${LIBS_ACTIVE}"
fi

EXTRA_LD="${PY_DIR}/lib:${PYSIDE_QT_DIR}/lib:${PY_SITE}/shiboken6"
if [ -n "$LIBS_FALLBACK" ]; then
    EXTRA_LD="${EXTRA_LD}:${LIBS_FALLBACK}"
fi
export LD_LIBRARY_PATH="${EXTRA_LD}${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"

# 7. 处理无头模式（HEADLESS=true）与桌面 GUI 模式
XVFB_PID=""
cleanup() {
    if [ -n "$XVFB_PID" ]; then
        kill "$XVFB_PID" 2>/dev/null || true
    fi
}
trap cleanup EXIT

if [ "${HEADLESS:-false}" = "true" ]; then
    echo "Use headless mode."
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
    echo "Use GUI mode (Kylin ARM64)."
    if [ -z "${DISPLAY:-}" ] && [ -z "${WAYLAND_DISPLAY:-}" ]; then
        echo "[Error] 未检测到图形会话（\$DISPLAY 与 \$WAYLAND_DISPLAY 均为空）。" >&2
        echo "请在桌面终端中启动，或使用无头服务模式：HEADLESS=true ./umi-ocr.sh" >&2
        exit 1
    fi
    # 若处于 Wayland 会话但可用 XWayland，默认优先走 xcb 以支持全局截图功能
    if [ -z "${QT_QPA_PLATFORM:-}" ] && [ -n "${DISPLAY:-}" ]; then
        export QT_QPA_PLATFORM="xcb"
    fi
fi

# 8. 启动 Umi-OCR 主程序
exec "$PY_BIN" "${SCRIPT_DIR}/UmiOCR-data/main_linux.py" "${ARGS[@]}"
