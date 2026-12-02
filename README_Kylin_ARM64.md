# Umi-OCR 银河麒麟桌面系统 V10 SP1 (ARM64) 全离线适配版

本发行包基于开源项目 [hiroi-sora/Umi-OCR](https://github.com/hiroi-sora/Umi-OCR)（v2.1.5）进行深度 ARM64 / 麒麟桌面适配，**所有运行环境、Python 依赖库、Qt6 界面库、XCB 缺失库补丁及多语言 OCR 离线模型均已完整打包**，专为**内网/无网环境的银河麒麟桌面操作系统 V10 SP1（ARM64 / aarch64，glibc >= 2.31）**打造，拷贝解压即可直接运行。

---

## 一、核心适配内容

1. **界面框架升级至 PySide6 (Qt 6.8.0.2 ARM64)**
   - 原版 Umi-OCR 依赖 PySide2 (Qt5)，PyPI 官方无 Linux ARM64 预编译轮子。本版本已将全部 Python 与 QML 前端迁移至 `PySide6-Essentials 6.8.0.2`（`manylinux_2_31_aarch64`，最高依赖 `GLIBC_2.30`、`GLIBCXX_3.4.28`，完美匹配银河麒麟 V10 SP1 2503 的 `glibc 2.31` / GCC 9.4 运行库）。
   - 全量迁移 `QtGraphicalEffects` -> Qt6 原生 `QtQuick.Effects (MultiEffect)`、`QtQuick.Dialogs 1.3` -> Qt6 `FileDialog/FolderDialog`、`Qt.labs.settings` -> `QtCore.Settings`。
   - 修复 Linux 上 `QGuiApplication` 导致托盘图标与菜单不可用的问题（改用 `QApplication`，支持麒麟 UKUI 托盘单击唤起）。
   - 修复原版 Linux 平台 `os.startfile` 报错（改为 `xdg-open`）、`file:///` 路径丢失根斜杠 `/`、日志目录无法打开、ARM64 CPU 信息获取、剪贴板 CLI 适配、开机自启快捷方式等问题。

2. **全内置便携式 ARM64 运行时（零 apt / 零 pip）**
   - 内置独立 ARM64 `Python 3.11.18`（`GLIBC_2.17` 兼容基线，位于 `UmiOCR-data/.python`），完全隔离宿主系统 Python 和 Qt5 (UKUI) 环境变量。
   - 内置 Ubuntu 20.04 (`focal`) ARM64 的 `libxcb-cursor.so.0` 等 XCB 辅助共享库（位于 `UmiOCR-data/.libs`），启动时自动检测，仅在系统缺失时按需挂载，不覆盖系统原生库。

3. **原生 ARM64 离线多语言 OCR 引擎插件 (`RapidOCR_onnx`)**
   - 基于 `ONNX Runtime 1.20.1 (aarch64)` + `RapidOCR 3.10.0` + `opencv-python-headless`（避免 OpenCV Qt5 符号冲突），无需 AVX 指令集、无需现场编译 PaddlePaddle。
   - 预置 10 个官方验证（SHA256 校验通过）的 **PP-OCRv5 / PP-OCRv4 / PP-OCRv3 离线 ONNX 模型**（词典内置于模型中，100% 离线，零网络请求）：
     - `简体中文 / 繁 / 英 / 日 (PP-OCRv5)`（默认推荐，单模型高精度识别中繁英日）
     - `简体中文 / 英文 (PP-OCRv4)`
     - `繁體中文 (PP-OCRv3)`
     - `English (PP-OCRv5)`
     - `日本語 (PP-OCRv4)`
     - `한국어 (PP-OCRv5)`
     - `Русский / Cyrillic (PP-OCRv5)`
     - 文本方向分类模型（180° 倒置文本自动纠正）

---

## 二、内网安装与运行步骤

> **重要提示**：请将 `Umi-OCR_Kylin_V10SP1_ARM64.tar.gz` 压缩包拷贝到麒麟电脑后再解压，**不要**在 Windows 上解压后再通过 U 盘拷贝散文件（否则会破坏 Linux 可执行权限与动态库软链接）。

### 1. 解压离线包

在麒麟系统终端执行：

```bash
tar -xzf Umi-OCR_Kylin_V10SP1_ARM64.tar.gz
cd Umi-OCR_Kylin_ARM64
```

### 2. 启动桌面客户端

```bash
./umi-ocr.sh
```

### 3. 一键创建桌面与开始菜单快捷方式（可选）

```bash
./install_desktop.sh
```

执行后即可在桌面或开始菜单直接双击图标启动 Umi-OCR，也可在软件“全局设置 → 快捷方式”中管理桌面、开始菜单与开机自启。

---

## 三、常见问题排查（银河麒麟专用）

1. **窗口黑屏、花屏或闪烁（部分国产显卡如景嘉微/虚拟机驱动兼容问题）**
   - 使用软件渲染参数启动：
     ```bash
     ./umi-ocr.sh --software
     ```
   - 或在软件打开后进入「全局设置 → 界面和外观 → 渲染器」切换为「关闭硬件加速」并重启。

2. **截图功能抓图全黑**
   - 截图功能依赖 X11 / XWayland 协议。`umi-ocr.sh` 已在检测到 `$DISPLAY` 时自动优先启用 `QT_QPA_PLATFORM=xcb`。如仍全黑，请在麒麟登录界面将桌面会话切换为 Xorg 会话。

3. **无头模式（仅提供 HTTP 接口，默认端口 1224）**
   ```bash
   HEADLESS=true ./umi-ocr.sh
   ```
   （内置 Qt6 `offscreen` 平台插件，即使系统未安装 `xvfb` 也可运行。）

4. **命令行调用示例**
   先保持 Umi-OCR 主程序运行，然后在另一终端调用：
   ```bash
   ./umi-ocr.sh --path /path/to/image.png
   ./umi-ocr.sh --screenshot
   ./umi-ocr.sh --qrcode_read /path/to/qrcode.png
   ```

5. **一键离线自检脚本**
   若需验证当前麒麟机器上的 glibc、XCB 依赖、Qt6 及离线 OCR 模型加载情况，可运行：
   ```bash
   ./check_env.sh
   ```
