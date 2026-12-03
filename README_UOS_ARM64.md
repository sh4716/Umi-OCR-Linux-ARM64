# Umi-OCR 统信 UOS (ARM64) 全版本通用离线适配版

本发行包基于开源项目 [hiroi-sora/Umi-OCR](https://github.com/hiroi-sora/Umi-OCR)（v2.1.5）构建，与银河麒麟 ARM64 版共享同一套已验证的 `UmiOCR-data` Python/QML 源码与 10 个离线多语言 ONNX 模型，**专为统信 UOS ARM64 全系列（1043 / 1050 / 1060 / 1070 / 1070 HWE / V25）打造单一通用离线包**，无需按 UOS 小版本分别适配，也无需修改宿主系统的 `glibc` 或 `libstdc++`，拷贝解压即可运行。

---

## 一、为什么一个包就能通用所有 UOS ARM64 版本？

1. **统一 ABI 基线（全包 `GLIBC <= 2.28`，核心引擎 `<= 2.27`，Qt6/Python `<= 2.17`）**
   - 统信 UOS Desktop 20 的 **1043、1050、1060、1070（含 HWE 内核版）** 均基于 Debian 10 (Buster) 二进制兼容基线，核心运行库统一为 **`glibc 2.28`** + **GCC 8.3 (`GLIBCXX_3.4.25`)**；更新的 UOS V25 / Deepin 23 为 `glibc 2.36+`，银河麒麟 V10 SP1 为 `glibc 2.31`。
   - 原银河麒麟发行包使用了 PyPI 的 `PySide6-Essentials 6.8.0.2 (manylinux_2_31_aarch64)`，其中 Qt6 动态库要求 `GLIBC_2.29/2.30`，导致在 UOS 20 (`glibc 2.28`) 上无法加载。
   - 本通用版将 Qt6 / PySide6 替换为**同版本 LGPLv3 协议的 `conda-forge` ARM64 构建（`pyside6 6.8.0.2` + `qt6-main 6.8.0`）**，其全部 275 个 ELF 文件最高仅依赖 **`GLIBC_2.17`**；其余 Python/ONNXRuntime/PyMuPDF/OpenCV 组件最高仅依赖 **`GLIBC_2.27`**。
   - 由于 Linux `glibc` 严格向下兼容，本单包可在 **UOS 1043 / 1050 / 1060 / 1070 / V25** 以及 **银河麒麟 V10 SP1 / V11、Debian 10/11/12、Ubuntu 20.04+ ARM64** 上原生直接运行。

2. **智能按需挂载 `libstdc++.so.6`（不污染系统、兼容未来高版本 GCC）**
   - 内置 `GLIBC_2.17` 基线编译的 `libstdc++.so.6.0.33` + `libgcc_s.so.1`（存放于独立目录 `UmiOCR-data/.libs_cpp/`）。
   - 启动脚本在运行时自动检测宿主 `libstdc++.so.6`：在 UOS 1043–1070（GCC 8.3）和麒麟 V10 SP1（GCC 9.4）上自动按需挂载；在未来自带 GCC 14+/15+ 的新系统上自动优先使用宿主 `libstdc++`，避免与新版 Mesa/GPU 驱动冲突。

3. **原生复用宿主显卡、字体与桌面通道**
   - 绝不打包替换宿主 `glibc`、`libGL`、`libEGL`、`libX11`、`libfontconfig`、`libdbus-1`，自动继承系统显卡驱动、中文字体配置与 DDE 系统托盘。
   - 内置基于 Debian 10 ARM64（`GLIBC <= 2.28`）构建的 XCB / OpenGL 分发回退库（`UmiOCR-data/.libs/`），仅在宿主缺失对应 `.so` 时按需挂载。

---

## 二、内网安装与运行步骤

> **重要提示**：请将 `Umi-OCR_UOS_ARM64.tar.gz` 压缩包拷贝到 UOS 电脑后再解压，**不要**在 Windows 上解压后再拷贝散文件（否则会破坏 Linux 可执行权限与动态库软链接）。

### 1. 解压离线包

```bash
tar -xzf Umi-OCR_UOS_ARM64.tar.gz
cd Umi-OCR_UOS_ARM64
```

### 2. 运行一键环境自检（推荐首次运行验证）

```bash
./check_env.sh
```

看到 `[ALL CHECKS PASSED]` 即表示 Qt6、PySide6、XCB 及离线 PP-OCRv5 模型均已验证通过。

### 3. 启动桌面客户端

```bash
./umi-ocr.sh
```

### 4. 一键创建 UOS 桌面与启动器快捷方式（可选）

```bash
./install_desktop.sh
```

---

## 三、统信 UOS 常见问题排查

1. **窗口黑屏、花屏、无法创建 OpenGL 上下文（部分国产显卡如景嘉微 JM7200/JM9100、飞腾 X100、虚拟机等）**
   - 使用软件渲染模式启动：
     ```bash
     ./umi-ocr.sh --software
     ```
   - 或在软件打开后进入「全局设置 → 界面和外观 → 渲染器」切换为「关闭硬件加速」并重启。

2. **安全中心拦截未知来源程序（UOS 专业版未开开发者模式时）**
   - UOS 专业版默认开启应用执行保护，首次运行非应用商店二进制可能被安全中心拦截。请在「控制中心 → 通用 → 开发者模式」开启，或在安全中心将本目录加入白名单。

3. **截图功能异常**
   - 截图依赖 X11 / XWayland。`umi-ocr.sh` 已在检测到 `$DISPLAY` 时自动优先启用 `QT_QPA_PLATFORM=xcb`。

4. **无头模式（仅提供 HTTP 接口，默认端口 1224）**
   ```bash
   HEADLESS=true ./umi-ocr.sh
   ```

---

## 四、从源码重新构建离线包（开源构建说明）

本仓库保留原有银河麒麟构建脚本 `build_scripts/build_offline_bundle.py` 不变，新增独立的 UOS 通用构建与审计脚本：

```bash
# 1. 构建统信 UOS ARM64 全版本通用离线包（Windows / Linux 均可运行，支持 Python 3.9+）
python build_scripts/build_uos_arm64_bundle.py

# 2. 对产物进行全量 ELF 架构、GLIBC <= 2.28、DT_NEEDED 闭包、软链接与 ONNX 模型 SHA256 审计
python build_scripts/audit_uos_tarball.py
```
