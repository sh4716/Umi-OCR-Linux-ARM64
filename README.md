# Umi-OCR Linux ARM64 (aarch64) 离线适配版（银河麒麟 / 统信 UOS）

> 基于开源项目 [hiroi-sora/Umi-OCR](https://github.com/hiroi-sora/Umi-OCR)（v2.1.5）与 [Umi-OCR_runtime_linux](https://github.com/hiroi-sora/Umi-OCR_runtime_linux) 进行的 **Linux ARM64 (aarch64) 桌面端深度适配与全离线构建方案**。
> - **银河麒麟专版**（`glibc >= 2.31`）：已在**银河麒麟桌面操作系统 V10 SP1 2503（飞腾 D3000M / 16GB 内存 / 内网断网环境）**实机验证可用。
> - **统信 UOS 全版本通用版**（`glibc >= 2.27`）：通过 `GLIBC_2.17` 基线构建的 `PySide6 / Qt 6.8.0` 与智能按需挂载的 `libstdc++` 运行库，**单包通吃统信 UOS 20 全系列（1020 / 1030 / 1043 / 1050 / 1060 / 1070 / 1070 HWE，glibc 2.28）、UOS V25，以及银河麒麟 V10 SP1 / V10 服务器版 / V11** 等主流国产 ARM64 系统。

---

## 🖥️ 实机运行效果

以下为**银河麒麟桌面操作系统 V10 SP1 2503（飞腾 Phytium D3000M / 16GB / UKUI）**断网离线环境实机运行截图：

<p align="center">
  <img src="docs/images/kylin_v10_home.png" alt="银河麒麟 V10 SP1（飞腾 D3000M）实机运行 Umi-OCR v2.1.5 主界面" width="92%" />
  <br />
  <sub>银河麒麟 V10 SP1（飞腾 D3000M / 16GB）实机启动与主界面</sub>
</p>

<p align="center">
  <img src="docs/images/kylin_v10_screenshot_ocr.png" alt="银河麒麟 V10 SP1 实机离线截图 OCR 识别效果" width="92%" />
  <br />
  <sub>实机纯离线截图 OCR 识别效果（本地 ONNX 推理，耗时 2.07s / 置信度 0.97）</sub>
</p>

---

## ✨ 核心特性

- **双路线全覆盖，一套源码零侵入复用**：
  - 前端全部由 `PySide2 (Qt5)` 迁移至 **`PySide6 / Qt 6.8.0.2`（LGPLv3）**，银河麒麟与统信 UOS 共享同一套 `UmiOCR-data/` 源码与 10 个离线模型，互不干扰。
  - **银河麒麟专版构建**（[build_offline_bundle.py](build_scripts/build_offline_bundle.py)）：采用 PyPI `PySide6-Essentials 6.8.0.2`（`manylinux_2_31_aarch64`，最高依赖 `GLIBC_2.30` / `GLIBCXX_3.4.28`），保留原有实机验证方案不动。
  - **统信 UOS 全版本通用构建**（[build_uos_arm64_bundle.py](build_scripts/build_uos_arm64_bundle.py)）：采用同版本 `conda-forge` `linux-aarch64` 的 `pyside6 6.8.0.2` + `qt6-main 6.8.0`（全量 Qt6 / PySide6 ELF 最高仅依赖 **`GLIBC_2.17`**），整包最高仅依赖 **`GLIBC_2.27`**；内置 `GLIBC_2.17` 基线的 `libstdc++.so.6.0.33` + `libgcc_s.so.1`（存放于独立目录 `.libs_cpp/`，仅在宿主系统低于 `GLIBCXX_3.4.32` 时按需挂载），并搭配 Debian 10 (Buster) ARM64 XCB/OpenGL 分发回退库，原生复用宿主 `glibc`、`libGL/libEGL`、`libfontconfig` 与 DDE/UKUI 桌面通道。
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
  - 发行包内置独立便携式 ARM64 `Python 3.11.18`（`GLIBC_2.17` 基线）、全部 ARM64 Python 依赖、10 个 SHA256 校验通过的 ONNX 模型以及按需回退动态库。
  - 启动脚本自动隔离宿主系统 Python 与 Qt5（UKUI / DDE `QT_QPA_PLATFORMTHEME`）环境变量，**无需 apt / pip、无需升级系统 glibc 即可解压运行**。
- **Linux / 国产桌面实机体验修复**：
  - 修复截图时主窗口隐藏后，因 Qt6 `transientParent` 指向已隐藏主窗导致窗口管理器（UKUI-KWin 等）抑制截图覆盖层弹出的问题（改为独立 `transientParent: null` + X11 `BypassWindowManagerHint` + 事件循环派发等待）。
  - 修复 Qt6 `MultiEffect` 圆角遮罩层级问题，确保各功能页二级菜单（「设置 / 记录 / 生成」）、弹窗、表格与进度条在 OpenGL 和软件渲染下均正常显示。
  - 入口改用 `QApplication`，修复 Linux 系统托盘图标与右键菜单不可用的问题，并支持托盘单击唤起主窗。
  - 修复原版 Linux 下 `os.startfile` 报错（改用 `xdg-open`）、`file:///` 路径丢失根斜杠 `/`、ARM64 CPU 信息获取、XDG 开机自启快捷方式；升级至 `PyMuPDF 1.26.7` 并为双层 PDF 导出增加损坏 `xref` 自动修复与干净容器重建兜底（解决扫描件/公文 PDF 导出报 `code=7: cannot find object in xref` 的问题）。

---

## 📦 快速开始（内网/离线用户推荐）

从本仓库 **[Releases](https://github.com/sh4716/Umi-OCR-Linux-ARM64/releases)** 下载对应离线包并拷贝至目标 ARM64 Linux 电脑（**请在 Linux 下解压，勿在 Windows 解压后散拷以免丢失权限与软链接**）：

| 离线包 | 适用系统 | 说明文档 |
| --- | --- | --- |
| **`Umi-OCR_UOS_ARM64.tar.gz`**（推荐通用） | **统信 UOS 20 全系列（1020/1030/1043/1050/1060/1070/HWE）**、UOS V25，以及银河麒麟 V10 SP1 / V10 服务器版 / V11（所有 `glibc >= 2.27` 的 ARM64 系统） | [README_UOS_ARM64.md](README_UOS_ARM64.md) |
| **`Umi-OCR_Kylin_V10SP1_ARM64.tar.gz`** | 银河麒麟桌面系统 V10 SP1（`glibc >= 2.31`，飞腾 D3000M 实机已验证） | [README_Kylin_ARM64.md](README_Kylin_ARM64.md) |

### 统信 UOS 全版本通用版运行方式

```bash
# 1. 可选：校验完整性
sha256sum -c Umi-OCR_UOS_ARM64.tar.gz.sha256

# 2. 解压离线包
tar -xzf Umi-OCR_UOS_ARM64.tar.gz
cd Umi-OCR_UOS_ARM64

# 3. 可选：一键运行离线环境、Qt6 与 PP-OCRv5 模型自检
./check_env.sh

# 4. 启动桌面客户端
./umi-ocr.sh

# 5. 可选：一键创建桌面与启动器快捷方式
./install_desktop.sh
```

### 银河麒麟 V10 SP1 专版运行方式

```bash
sha256sum -c Umi-OCR_Kylin_V10SP1_ARM64.tar.gz.sha256
tar -xzf Umi-OCR_Kylin_V10SP1_ARM64.tar.gz
cd Umi-OCR_Kylin_ARM64
./check_env.sh
./umi-ocr.sh
./install_desktop.sh
```

### 常用启动参数（两版本通用）

```bash
# 软件渲染模式（适合国产显卡如景嘉微/飞腾 X100 驱动偶发黑屏/闪烁或虚拟机环境）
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

仓库代码本身不包含大型二进制依赖（`.onnx` / `.whl` / `.conda` / Python 运行时），任何有网机器均可使用 `build_scripts/` 一键复现完整的内网 ARM64 离线包并执行全量 ELF 兼容性审计：

```bash
# 1. 克隆本仓库
git clone https://github.com/sh4716/Umi-OCR-Linux-ARM64.git
cd Umi-OCR-Linux-ARM64
```

### 构建统信 UOS 全版本通用离线包（`GLIBC <= 2.27`）

> 注：Python 3.14+ 内置 `compression.zstd` 可直接运行；Python 3.9–3.13 请先 `pip install zstandard` 或确保系统已安装 `zstd` 命令。

```bash
# 打包：生成 dist/Umi-OCR_UOS_ARM64.tar.gz 与 .sha256
python3 build_scripts/build_uos_arm64_bundle.py

# 全量审计：校验所有 ELF 架构、GLIBC <= 2.28、C++ 符号覆盖、DT_NEEDED 闭包、软链接与 10 个模型 SHA256
python3 build_scripts/audit_uos_tarball.py dist/Umi-OCR_UOS_ARM64.tar.gz
```

### 构建银河麒麟 V10 SP1 专版离线包（`GLIBC <= 2.31`，原有脚本保持不变）

```bash
# 打包：生成 dist/Umi-OCR_Kylin_V10SP1_ARM64.tar.gz 与 .sha256
python3 build_scripts/build_offline_bundle.py

# 全量审计：校验 ELF 架构 / GLIBC <= 2.31 / GLIBCXX <= 3.4.28 / 模型 SHA256
python3 build_scripts/audit_tarball.py dist/Umi-OCR_Kylin_V10SP1_ARM64.tar.gz
```

如果只需要在已有 Python 3.11 环境中直接从源码运行测试，可仅下载离线 ONNX 模型：

```bash
python3 build_scripts/download_models.py
pip install -r requirements.txt
python3 UmiOCR-data/main_linux.py
```

---

## 🔍 兼容矩阵与二进制审计结果

### 系统兼容性对照（ARM64 / aarch64）

| 操作系统版本 | 底层基线 / `glibc` | UOS 通用包 (`Max GLIBC 2.27`) | 麒麟专版包 (`Max GLIBC 2.30`) |
| --- | --- | --- | --- |
| **统信 UOS 20 全系列**（1020 / 1030 / 1043 / 1050 / 1060 / 1070 / HWE） | Debian 10 / `glibc 2.28` | ✅ 直接支持（单包通用） | ❌ 宿主机 glibc 低于 2.29 |
| **统信 UOS V25 / Deepin 23+** | Debian 12+ / `glibc 2.36+` | ✅ 直接支持 | ✅ 直接支持 |
| **银河麒麟 V10 SP1 桌面版**（2107 / 2203 / 2303 / 2403 / 2503） | Ubuntu 20.04 / `glibc 2.31` | ✅ 直接支持 | ✅ 飞腾 D3000M 实机已验证 |
| **银河麒麟 V10 服务器版**（SP1 / SP2 / SP3） | openEuler / `glibc 2.28` | ✅ 直接支持 | ❌ 宿主机 glibc 低于 2.29 |
| **银河麒麟 V11**（桌面版 / 服务器版） | openKylin / `glibc 2.38` | ✅ 直接支持 | ✅ 直接支持 |
| 极老的银河麒麟 V4 / V10 原版（2016–2019） | Ubuntu 16.04 / `glibc 2.23` | ❌ `onnxruntime`/`PyMuPDF` 需 `2.27` | ❌ |

### 实机验证与产物审计摘要

| 项目 | 银河麒麟 V10 SP1 专版 | 统信 UOS 全版本通用版 |
| --- | --- | --- |
| 验证/目标环境 | 银河麒麟 V10 SP1 2503（飞腾 D3000M / 16GB，实机全功能通过） | UOS 20 (1043/1050/1060/1070) & 全主流 ARM64 (`glibc >= 2.27`) |
| ELF 二进制审计 | 364 个 `EM_AARCH64`，最高 `GLIBC_2.30` / `GLIBCXX_3.4.28` | 254 个 `EM_AARCH64`，全包最高 **`GLIBC_2.27`**（Qt6/PySide6 最高 **`GLIBC_2.17`**） |
| `DT_NEEDED` 与软链接 | 全部通过，10/10 ONNX 模型 SHA256 校验通过 | 未解析依赖 **0**、失效软链接 **0**、10/10 ONNX 模型 SHA256 校验通过 |
| 功能清单 | 截图 OCR、粘贴 OCR、批量 OCR、双层 PDF 导出、二维码、HTTP API、CLI | 与麒麟版共享同一套 `UmiOCR-data/` 源码与全部功能 |

#### 离线环境一键自检实测输出（`./check_env.sh`）

<p align="center">
  <img src="docs/images/kylin_v10_check_env.png" alt="银河麒麟 V10 SP1 ARM64 离线环境自检全部通过" width="92%" />
  <br />
  <sub>飞腾 ARM64（aarch64）实机运行 <code>./check_env.sh</code>：动态库依赖、Qt6/PySide6、ONNXRuntime 与离线 OCR 推理全部通过</sub>
</p>

---

## 📝 相比原版 Umi-OCR v2.1.5 的主要改动清单

- **Qt6 / PySide6 迁移**：
  - `UmiOCR-data/py_src/` 全部切换至 `PySide6`，修复 `QClipboard()`、`QTimer.start(int)`、`.toVariant()`、`app_opengl.py` Qt6 RHI、默认 `Basic` 控件样式。
  - `UmiOCR-data/qt_res/qml/` 移除全部 `QtGraphicalEffects`，改用 `QtQuick.Effects`（`MultiEffect`），重写 `Widgets/FileDialog_.qml`（Qt6 `FileDialog`/`FolderDialog` + `StandardPaths`）与 `Configs/Settings_.qml`（`QtCore.Settings` + JSON 安全序列化），修复 `ResultTextContainer.qml` `focus` 成员与 Qt6 `Item.focus` 冲突。
- **Linux / 国产桌面专项修复**：
  - `py_src/platform/linux/linux_api.py`、`py_src/imports/umi_log.py`、`py_src/imports/umi_about.py`、`py_src/server/cmd_client.py`
  - `py_src/image_controller/image_provider.py`、`py_src/image_controller/screenshot_controller.py`、`qt_res/qml/Widgets/Image_.qml`
  - `qt_res/qml/ImageManager/ScreenshotManager.qml`、`qt_res/qml/ImageManager/ScreenshotWindowComp.qml`
  - `py_src/ocr/output/output_pdf_layered.py`、`py_src/event_bus/key_mouse/keyboard.py`
- **新增 OCR 插件与双平台离线部署工具**：
  - `UmiOCR-data/plugins/RapidOCR_onnx/`
  - 银河麒麟专版：`umi-ocr.sh`、`install_desktop.sh`、`check_env.sh`、`README_Kylin_ARM64.md`、`build_scripts/build_offline_bundle.py`、`build_scripts/audit_tarball.py`
  - 统信 UOS 通用版：`uos_arm64/`（`umi-ocr.sh`、`check_env.sh`、`install_desktop.sh`）、`README_UOS_ARM64.md`、`build_scripts/build_uos_arm64_bundle.py`、`build_scripts/audit_uos_tarball.py`

---

## 🙏 致谢与开源协议

- 衷心感谢原作者 [hiroi-sora](https://github.com/hiroi-sora) 开源的 [Umi-OCR](https://github.com/hiroi-sora/Umi-OCR)！
- 感谢 [RapidAI/RapidOCR](https://github.com/RapidAI/RapidOCR)、[ONNX Runtime](https://github.com/microsoft/onnxruntime)、[Qt for Python (PySide6)](https://www.qt.io/qt-for-python)、[conda-forge](https://conda-forge.org/) 及 [astral-sh/python-build-standalone](https://github.com/astral-sh/python-build-standalone)。
- 本项目沿用原版 **MIT License**，详见 [LICENSE](LICENSE)。

## 关注更新与更多离线工具

Umi-OCR Linux ARM64 离线适配版由微信公众号「老沈折腾记」基于 MIT 开源项目 `hiroi-sora/Umi-OCR` 持续本地化维护。欢迎微信扫码关注，获取后续版本更新、完整教程与更多精选离线本地工具：

<p align="center">
  <img src="docs/images/wechat_qrcode.png" width="200" alt="微信公众号：离线工具箱" />
</p>
