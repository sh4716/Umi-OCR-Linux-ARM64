#!/usr/bin/env bash
# ================================================================
# Umi-OCR 统信 UOS ARM64 全版本通用离线运行环境自检脚本
# ================================================================

set -u

SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
cd "$SCRIPT_DIR"
PY_DIR="${SCRIPT_DIR}/UmiOCR-data/.python"
PY_BIN="${PY_DIR}/bin/python3.11"
PY_SITE="${PY_DIR}/lib/python3.11/site-packages"
QT6_DIR="${PY_DIR}/lib/qt6"

echo "=========================================="
echo " Umi-OCR UOS ARM64 通用版 离线环境自检"
echo "=========================================="
echo "[1] 系统信息:"
echo "    Arch    : $(uname -m)"
echo "    Kernel  : $(uname -r)"
if [ -f /etc/os-release ]; then
    grep -E '^(PRETTY_NAME|VERSION|VERSION_ID)=' /etc/os-release | sed 's/^/    /'
fi
if [ -f /etc/os-version ]; then
    grep -E '^(MinorVersion|EditionName|SystemName)=' /etc/os-version | sed 's/^/    /'
fi
echo "    glibc   : $(ldd --version 2>&1 | head -n 1)"
echo "    DISPLAY : ${DISPLAY:-<empty>}  WAYLAND_DISPLAY: ${WAYLAND_DISPLAY:-<empty>}  SESSION: ${XDG_SESSION_TYPE:-<empty>}"

unset PYTHONPATH PYTHONHOME QT_QPA_PLATFORMTHEME QT_STYLE_OVERRIDE QT_PLUGIN_PATH QML_IMPORT_PATH QML2_IMPORT_PATH QT_QPA_PLATFORM_PLUGIN_PATH
export PYTHONNOUSERSITE=1
export PYTHONUTF8=1
export QT_PLUGIN_PATH="${QT6_DIR}/plugins"
export QML_IMPORT_PATH="${QT6_DIR}/qml"
export QML2_IMPORT_PATH="${QT6_DIR}/qml"
export QT_QUICK_CONTROLS_STYLE="Basic"

# 检测并按需挂载内置 C++ 运行库（libstdc++.so.6.0.33 + libgcc_s.so.1）
CPP_DIR="${SCRIPT_DIR}/UmiOCR-data/.libs_cpp"
CPP_LD=""
CPP_MODE="使用宿主 libstdc++"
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
        CPP_MODE="已自动挂载内置 libstdc++.so.6.0.33 + libgcc_s.so.1 (宿主 ${HOST_STDCPP:-未找到} 低于 GLIBCXX_3.4.32)"
    fi
fi

# 建立按需缺失库回退目录
LIBS_SRC="${SCRIPT_DIR}/UmiOCR-data/.libs"
LIBS_ACTIVE="/tmp/umi-ocr-uos-arm64-libs-$(id -u)"
mkdir -p "$LIBS_ACTIVE"
rm -f "${LIBS_ACTIVE}"/*.so* 2>/dev/null || true
LD_CACHE="$(/sbin/ldconfig -p 2>/dev/null || ldconfig -p 2>/dev/null || true)"
MISSING_HOST=()
if [ -d "$LIBS_SRC" ]; then
    for f in "${LIBS_SRC}"/*.so*; do
        [ -e "$f" ] || continue
        base="$(basename "$f")"
        if ! printf '%s\n' "$LD_CACHE" | grep -Fq " ${base} " \
           && [ ! -e "/usr/lib/aarch64-linux-gnu/${base}" ] \
           && [ ! -e "/lib/aarch64-linux-gnu/${base}" ] \
           && [ ! -e "/usr/lib64/${base}" ] \
           && [ ! -e "/lib64/${base}" ]; then
            ln -sf "$f" "${LIBS_ACTIVE}/${base}"
            MISSING_HOST+=("$base")
        fi
    done
fi

EXTRA_LD="${PY_DIR}/lib"
if [ -n "$CPP_LD" ]; then
    EXTRA_LD="${EXTRA_LD}:${CPP_LD}"
fi
EXTRA_LD="${EXTRA_LD}:${LIBS_ACTIVE}"
export LD_LIBRARY_PATH="${EXTRA_LD}${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"

echo ""
echo "[2] 运行库与缺失库按需补齐:"
echo "    C++ 运行库: ${CPP_MODE}"
if [ ${#MISSING_HOST[@]} -eq 0 ]; then
    echo "    辅助回退库: 宿主系统已自带全部 XCB/OpenGL 分发库，无需回退。"
else
    echo "    辅助回退库: 已自动挂载 ${MISSING_HOST[*]}"
fi

echo ""
echo "[3] 关键动态库 ldd 依赖检查:"
FAIL_CNT=0
for so in \
    "${QT6_DIR}/plugins/platforms/libqxcb.so" \
    "${QT6_DIR}/plugins/platforms/libqoffscreen.so" \
    "${PY_DIR}/lib/libQt6XcbQpa.so.6" \
    "${PY_DIR}/lib/libQt6Quick.so.6" \
    "${PY_DIR}/lib/libQt6Widgets.so.6" \
    "${PY_SITE}/PySide6/QtCore.cpython-311-aarch64-linux-gnu.so" \
    "${PY_SITE}/PySide6/QtGui.cpython-311-aarch64-linux-gnu.so" \
    "${PY_SITE}/onnxruntime/capi/libonnxruntime.so."*
do
    [ -e "$so" ] || continue
    miss="$(ldd "$so" 2>&1 | grep -E 'not found|version `.*not found' || true)"
    if [ -n "$miss" ]; then
        echo "    [FAIL] $(basename "$so") 缺失依赖:"
        echo "$miss" | sed 's/^/      /'
        FAIL_CNT=$((FAIL_CNT + 1))
    else
        echo "    [OK]   $(basename "$so")"
    fi
done

echo ""
echo "[4] Python 模块、Qt6 插件与离线 OCR 模型加载测试:"
"$PY_BIN" - <<'PYEOF'
import os, sys
import PySide6
from PySide6 import QtCore, QtGui, QtWidgets, QtQml, QtQuick, QtQuickControls2
import fitz, PIL, psutil, fontTools, zxingcpp, onnxruntime, rapidocr, cv2, numpy
print(f"    Python      : {sys.version.split()[0]}")
print(f"    PySide6     : {PySide6.__version__} (Qt {QtCore.qVersion()})")
print(f"    ONNXRuntime : {onnxruntime.__version__} (providers={onnxruntime.get_available_providers()})")
print(f"    PyMuPDF     : {fitz.__doc__.splitlines()[0] if fitz.__doc__ else 'OK'}")
print(f"    OpenCV      : {cv2.__version__}")
print(f"    zxing-cpp   : OK")

# 验证 Qt6 offscreen QApplication 与图像插件（不依赖 X11 也能验通 Qt6 初始化）
os.environ["QT_QPA_PLATFORM"] = "offscreen"
app = QtWidgets.QApplication([])
fmts = sorted(bytes(f).decode("ascii", "ignore") for f in QtGui.QImageReader.supportedImageFormats())
print(f"    Qt6 Formats : {','.join(fmts[:12])} (共 {len(fmts)} 种)")
app.quit()

# 测试离线模型初始化与推理（100% 不联网）
umi_data = os.path.join(os.getcwd(), "UmiOCR-data")
models_dir = os.path.join(umi_data, "plugins", "RapidOCR_onnx", "models")
from rapidocr import RapidOCR, EngineType
eng = RapidOCR(params={
    "Global.use_det": True,
    "Global.use_cls": True,
    "Global.use_rec": True,
    "Global.log_level": "error",
    "Global.model_root_dir": models_dir,
    "EngineConfig.onnxruntime.intra_op_num_threads": 4,
    "EngineConfig.onnxruntime.enable_cpu_mem_arena": False,
    "Det.engine_type": EngineType.ONNXRUNTIME,
    "Det.model_path": os.path.join(models_dir, "ch_PP-OCRv5_det_mobile.onnx"),
    "Cls.engine_type": EngineType.ONNXRUNTIME,
    "Cls.model_path": os.path.join(models_dir, "ch_ppocr_mobile_v2.0_cls_mobile.onnx"),
    "Rec.engine_type": EngineType.ONNXRUNTIME,
    "Rec.model_path": os.path.join(models_dir, "ch_PP-OCRv5_rec_mobile.onnx"),
})
img = numpy.full((120, 420, 3), 255, dtype=numpy.uint8)
cv2.putText(img, "UOS ARM64 OK", (25, 75), cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0, 0, 0), 3)
res = eng(img)
txts = list(res.txts) if res and res.txts else []
print(f"    Offline OCR : {txts}")
assert txts and "UOS" in " ".join(txts).upper(), f"Unexpected OCR output: {txts}"
print("    [ALL CHECKS PASSED]")
PYEOF
exit "$FAIL_CNT"
