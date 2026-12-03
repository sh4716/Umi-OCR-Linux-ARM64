#!/usr/bin/env bash
# ================================================================
# 一键创建统信 UOS 桌面与开始菜单快捷方式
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
    if [ -d "${HOME}/Desktop" ]; then
        DESKTOP_DIR="${HOME}/Desktop"
    elif [ -d "${HOME}/桌面" ]; then
        DESKTOP_DIR="${HOME}/桌面"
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
Comment=Free, Open-source, Offline OCR (UOS ARM64 Universal)
Comment[zh_CN]=开源免费的离线 OCR 文字识别软件（统信 UOS ARM64 通用版）
Exec="${APP_SH}"
Path=${SCRIPT_DIR}
Icon=${ICON_PATH}
Terminal=false
Categories=Utility;Office;Graphics;
StartupWMClass=Umi-OCR
EOF
    chmod 755 "$target"
    if command -v gio >/dev/null 2>&1; then
        gio set "$target" metadata::trusted true 2>/dev/null || true
    fi
}

write_desktop "${APPS_DIR}/Umi-OCR.desktop"
echo "已创建开始菜单快捷方式: ${APPS_DIR}/Umi-OCR.desktop"

if [ -n "$DESKTOP_DIR" ] && [ -d "$DESKTOP_DIR" ]; then
    write_desktop "${DESKTOP_DIR}/Umi-OCR.desktop"
    echo "已创建桌面快捷方式: ${DESKTOP_DIR}/Umi-OCR.desktop"
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" 2>/dev/null || true
fi

echo "完成！现在可以直接从桌面或启动器双击打开 Umi-OCR。"
