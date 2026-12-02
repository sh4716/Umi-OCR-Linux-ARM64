# Umi-OCR Linux ARM64 (aarch64) 离线适配版

> 基于开源项目 [hiroi-sora/Umi-OCR](https://github.com/hiroi-sora/Umi-OCR)（v2.1.5）与 [Umi-OCR_runtime_linux](https://github.com/hiroi-sora/Umi-OCR_runtime_linux) 进行的 **Linux ARM64 (aarch64) 桌面端深度适配与全离线构建方案**，已在**银河麒麟桌面操作系统 V10 SP1 2503（飞腾 D3000M / 16GB 内存 / 内网断网环境）**实机验证可用。

## ✨ 核心特性

- **原生 ARM64 完整桌面 GUI**：前端全部由 `PySide2 (Qt5)` 迁移至 **`PySide6-Essentials 6.8.0.2`（`manylinux_2_31_aarch64`）**，无需自行编译 Qt/PySide，最高仅依赖 `GLIBC_2.30` / `GLIBCXX_3.4.28`，开箱兼容银河麒麟 V10 SP1（glibc 2.31）及更新的 Linux ARM64 发行版（银河麒麟 V11、统信 UOS、Ubuntu 20.04+/Debian 11+ ARM64 等）。
- **全新纯 Python 离线多语言 OCR 插件（`RapidOCR_onnx`）**：
  - 基于 `ONNX Runtime 1.20.1 (aarch64)` + `RapidOCR 3.10.0` + `opencv-python-headless`（避免 OpenCV Qt 符号冲突），**无需 AVX 指令集、无需现场编译 PaddlePaddle**。
  - 支持 7 套多语言配置切换（词典内置于 ONNX 模型中，100% 离线、零网络请求）：
    - `简体中文 / 繁 / 英 / 日 (PP-OCRv5)`（默认高精度）
    - `简体中文 / 英文 (PP-OCRv4)`
    - `繁體中文 (PP-OCRv3)`
    - `English (PP-OCRv5)`
    - `日本語 (PP-OCRv4)`
    - `한국어 (PP-OCRv5)`
    - `Русский / Cyrillic (PP-OCRv5)`
  - 支持 180° 方向分类、图像边长限制、线程数配置、内存上限与闲时自动回收（Linux 下自动调用 `malloc_trim(0)` 归还系统内存）。
- **内网全离线一体化便携运行**：
  - 发行包内置独立便携式 ARM64 `Python 3.11.18`（`GLIBC_2.17` 基线）、全部 32 个 ARM64 Python 轮子、10 个 SHA256 校验通过的 ONNX 模型，以及 Ubuntu 20.04 ARM64 的 `libxcb-cursor.so.0` 等按需回退库。
  - 启动脚本 [umi-ocr.sh](umi-ocr.sh) 自动隔离宿主系统 Python 与麒麟 UKUI Qt5 环境变量，**无需 apt / pip 即可运行**。
- **Linux / 银河麒麟实机体验修复**：
  - 修复截图时主窗口隐藏后，因 Qt6 `transientParent` 指向已隐藏主窗导致麒麟 UKUI-KWin 窗口管理器抑制截图覆盖层弹出的问题（改为独立 `transientParent: null` + X11 `BypassWindowManagerHint` + 事件循环派发等待）。
  - 修复 Qt6 `MultiEffect` 圆角遮罩层级问题，确保各功能页二级菜单（「设置 / 记录 / 生成」）、弹窗、表格与进度条在 OpenGL 和软件渲染下均正常显示。
  - 入口改用 `QApplication`，修复 Linux 系统托盘图标与右键菜单不可用的问题，并支持麒麟 UKUI 托盘单击唤起主窗。
  - 修复原版 Linux 下 `os.startfile` 报错（改用 `xdg-open`）、`file:///` 路径丢失根斜杠 `/`、ARM64 CPU 信息获取、XDG 开机自启快捷方式；升级至 `PyMuPDF 1.26.7` 并为双层 PDF 导出增加损坏 `xref` 自动修复与干净容器重建兜底（解决扫描件/公文 PDF 导出报 `code=7: cannot find object in xref` 的问题）。

---

## 📦 快速开始（内网/离线用户推荐）

从本仓库 **[Releases](https://github.com/sh4716/Umi-OCR-Linux-ARM64/releases)** 下载构建好的离线压缩包 `Umi-OCR_Kylin_V10SP1_ARM64.tar.gz` 并拷贝至目标 ARM64 Linux 电脑（**请在 Linux 下解压，勿在 Windows 解压后散拷以免丢失权限与软链接**）：

```bash
# 1. 可选：校验完整性
sha256sum -c Umi-OCR_Kylin_V10SP1_ARM64.tar.gz.sha256

# 2. 解压离线包
tar -xzf Umi-OCR_Kylin_V10SP1_ARM64.tar.gz
cd Umi-OCR_Kylin_ARM64

# 3. 可选：一键运行离线环境与模型自检
./check_env.sh

# 4. 启动桌面客户端
./umi-ocr.sh

# 5. 可选：一键创建桌面与开始菜单快捷方式
./install_desktop.sh
```

### 常用启动参数

```bash
# 软件渲染模式（适合国产显卡驱动偶发黑屏/闪烁或虚拟机环境）
./umi-ocr.sh --software

# 无头 HTTP 接口服务模式（默认端口 1224，内置 Qt6 offscreen 插件，无需 Xvfb）
HEADLESS=true ./umi-ocr.sh

# 命令行调用（需保持 Umi-OCR 主进程运行）
./umi-ocr.sh --path /path/to/image.png
./umi-ocr.sh --screenshot
./umi-ocr.sh --qrcode_read /path/to/qrcode.png
```

---

## 🛠️ 从源码自行构建离线包（支持 Windows / Linux 构建机）

仓库代码本身不包含大型二进制依赖（`.onnx` / `.whl` / Python 运行时），任何有网机器均可使用 `build_scripts/` 一键复现完整的内网 ARM64 离线包并执行全量 ELF 兼容性审计：

```bash
# 1. 克隆本仓库
git clone https://github.com/sh4716/Umi-OCR-Linux-ARM64.git
cd Umi-OCR-Linux-ARM64

# 2. 一键下载 ARM64 Python 3.11 + 全部 ARM64 轮子 + 10 个 ONNX 模型 + focal XCB 补丁库并打包
python3 build_scripts/build_offline_bundle.py

# 3. 对生成的 tar.gz 执行全量 ELF 架构 / GLIBC / GLIBCXX / 模型 SHA256 审计
python3 build_scripts/audit_tarball.py dist/Umi-OCR_Kylin_V10SP1_ARM64.tar.gz
```

如果只需要在已有 Python 3.11 环境中直接从源码运行测试，可仅下载离线 ONNX 模型：

```bash
python3 build_scripts/download_models.py
pip install -r requirements.txt
python3 UmiOCR-data/main_linux.py
```

---

## 🔍 实机验证环境与兼容基线

| 项目 | 验证结果 |
| --- | --- |
| 实机系统 | 银河麒麟桌面操作系统 V10 SP1 2503（内核 `5.4.18-167-generic`，`glibc 2.31`） |
| 实机硬件 | 飞腾腾锐 D3000M（8 核 ARMv8 / aarch64），16 GB 内存 |
| 功能验证 | 截图 OCR、粘贴 OCR、批量图片 OCR、PDF 双层可搜索导出、二维码生成/识别、HTTP API (`/api/ocr`)、命令行调用 |
| 二进制审计 | 364 个 ELF 文件全部为 `EM_AARCH64`，最高依赖 `GLIBC_2.30`、`GLIBCXX_3.4.28`、`CXXABI_1.3.11` |

---

## 📝 相比原版 Umi-OCR v2.1.5 的主要改动清单

- **Qt6 / PySide6 迁移**：
  - `UmiOCR-data/py_src/` 全部切换至 `PySide6`，修复 `QClipboard()`、`QTimer.start(int)`、`.toVariant()`、`app_opengl.py` Qt6 RHI、默认 `Basic` 控件样式。
  - `UmiOCR-data/qt_res/qml/` 移除全部 `QtGraphicalEffects`，改用 `QtQuick.Effects`（`MultiEffect`），重写 `Widgets/FileDialog_.qml`（Qt6 `FileDialog`/`FolderDialog` + `StandardPaths`）与 `Configs/Settings_.qml`（`QtCore.Settings` + JSON 安全序列化），修复 `ResultTextContainer.qml` `focus` 成员与 Qt6 `Item.focus` 冲突。
- **Linux / 麒麟桌面专项修复**：
  - `py_src/platform/linux/linux_api.py`、`py_src/imports/umi_log.py`、`py_src/imports/umi_about.py`、`py_src/server/cmd_client.py`
  - `py_src/image_controller/image_provider.py`、`py_src/image_controller/screenshot_controller.py`、`qt_res/qml/Widgets/Image_.qml`
  - `qt_res/qml/ImageManager/ScreenshotManager.qml`、`qt_res/qml/ImageManager/ScreenshotWindowComp.qml`
  - `py_src/ocr/output/output_pdf_layered.py`、`py_src/event_bus/key_mouse/keyboard.py`
- **新增 OCR 插件与离线部署工具**：
  - `UmiOCR-data/plugins/RapidOCR_onnx/`
  - `umi-ocr.sh`、`install_desktop.sh`、`check_env.sh`、`build_scripts/`

---

## 🙏 致谢与开源协议

- 衷心感谢原作者 [hiroi-sora](https://github.com/hiroi-sora) 开源的 [Umi-OCR](https://github.com/hiroi-sora/Umi-OCR)！
- 感谢 [RapidAI/RapidOCR](https://github.com/RapidAI/RapidOCR)、[ONNX Runtime](https://github.com/microsoft/onnxruntime)、[Qt for Python (PySide6)](https://www.qt.io/qt-for-python) 及 [astral-sh/python-build-standalone](https://github.com/astral-sh/python-build-standalone)。
- 本项目沿用原版 **MIT License**，详见 [LICENSE](LICENSE)。
