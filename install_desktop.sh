#!/usr/bin/env bash
# ================================================================
# 一键创建银河麒麟桌面与开始菜单快捷方式
# ================================================================

set -e

SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
APP_SH="${SCRIPT_DIR}/umi-ocr.sh"
ICON_PATH="${SCRIPT_DIR}/UmiOCR-data/qt_res/images/icons/umiocr.png"

chmod +x "$APP_SH"

DESKTOP_DIR=""
if command -v xdg-user-dir >/dev/null 2>&1; then
    DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
fi
if [ -z "$DESKTOP_DIR" ] || [ ! -d "$DESKTOP_DIR" ]; then
    if [ -d "${HOME}/桌面" ]; then
        DESKTOP_DIR="${HOME}/桌面"
    elif [ -d "${HOME}/Desktop" ]; then
        DESKTOP_DIR="${HOME}/Desktop"
    fi
fi

APPS_DIR="${HOME}/.local/share/applications"
mkdir -p "$APPS_DIR"

write_desktop() {
    local target="$1"
    cat > "$target" <<EOF
[Desktop Entry]
Version=2.1.5
Type=Application
Name=Umi-OCR
Name[zh_CN]=Umi-OCR 文字识别
Comment=Free, Open-source, Offline OCR (Kylin ARM64)
Comment[zh_CN]=开源免费的离线 OCR 文字识别软件（银河麒麟 ARM64 版）
Exec="${APP_SH}"
Path=${SCRIPT_DIR}
Icon=${ICON_PATH}
Terminal=false
Categories=Utility;Office;Graphics;
EOF
    chmod 755 "$target"
}

write_desktop "${APPS_DIR}/Umi-OCR.desktop"
echo "已创建开始菜单快捷方式: ${APPS_DIR}/Umi-OCR.desktop"

if [ -n "$DESKTOP_DIR" ] && [ -d "$DESKTOP_DIR" ]; then
    write_desktop "${DESKTOP_DIR}/Umi-OCR.desktop"
    echo "已创建桌面快捷方式: ${DESKTOP_DIR}/Umi-OCR.desktop"
fi

echo "完成！现在可以直接从桌面或开始菜单双击打开 Umi-OCR。"
