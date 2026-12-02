# RapidOCR ONNX 离线模型目录

本目录用于存放 `RapidOCR_onnx` 插件所需的 10 个官方 PP-OCRv5 / PP-OCRv4 / PP-OCRv3 ONNX 离线模型（每个模型均已内置字符词典，无需额外字典文件，全程零联网请求）。

由于单个 `.onnx` 模型文件体积较大（合计约 84 MB），Git 仓库中不直接追踪 `.onnx` 二进制文件。请通过以下任一方式获取：

1. **直接下载预构建离线包**：从本仓库 Releases 下载 `Umi-OCR_Kylin_V10SP1_ARM64.tar.gz`，其中已包含全部 10 个校验通过的模型。
2. **脚本一键拉取并校验 SHA256**：
   ```bash
   python3 build_scripts/download_models.py
   ```
