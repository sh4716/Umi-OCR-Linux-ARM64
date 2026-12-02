import os
import psutil
from plugin_i18n import Translator

tr = Translator(__file__, "i18n.csv")

PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(PLUGIN_DIR, "models")
CLS_MODEL = "ch_ppocr_mobile_v2.0_cls_mobile.onnx"

# 离线内置多语言模型配置（全部使用本地 ONNX 文件，内置词典，零联网依赖）
MODEL_PROFILES = [
    (
        "ch_v5",
        "简体中文 / 繁 / 英 / 日 (PP-OCRv5)",
        "ch_PP-OCRv5_det_mobile.onnx",
        "ch_PP-OCRv5_rec_mobile.onnx",
    ),
    (
        "ch_v4",
        "简体中文 / 英文 (PP-OCRv4)",
        "ch_PP-OCRv4_det_mobile.onnx",
        "ch_PP-OCRv4_rec_mobile.onnx",
    ),
    (
        "cht",
        "繁體中文 (PP-OCRv3)",
        "ch_PP-OCRv4_det_mobile.onnx",
        "chinese_cht_PP-OCRv3_rec_mobile.onnx",
    ),
    (
        "en",
        "English (PP-OCRv5)",
        "ch_PP-OCRv5_det_mobile.onnx",
        "en_PP-OCRv5_rec_mobile.onnx",
    ),
    (
        "japan",
        "日本語 (PP-OCRv4)",
        "ch_PP-OCRv4_det_mobile.onnx",
        "japan_PP-OCRv4_rec_mobile.onnx",
    ),
    (
        "korean",
        "한국어 (PP-OCRv5)",
        "ch_PP-OCRv5_det_mobile.onnx",
        "korean_PP-OCRv5_rec_mobile.onnx",
    ),
    (
        "cyrillic",
        "Русский / Cyrillic (PP-OCRv5)",
        "ch_PP-OCRv5_det_mobile.onnx",
        "cyrillic_PP-OCRv5_rec_mobile.onnx",
    ),
]

MODEL_PROFILE_MAP = {
    key: {"label": label, "det": det, "rec": rec}
    for key, label, det, rec in MODEL_PROFILES
}


def _getLanguageList():
    optionsList = []
    for key, label, det, rec in MODEL_PROFILES:
        detPath = os.path.join(MODELS_DIR, det)
        recPath = os.path.join(MODELS_DIR, rec)
        if os.path.exists(detPath) and os.path.exists(recPath):
            optionsList.append([key, label])
    if not optionsList:
        optionsList.append(["ch_v5", "简体中文 / 繁 / 英 / 日 (PP-OCRv5)"])
    return optionsList


def _getThreads():
    try:
        cores = psutil.cpu_count(logical=False) or psutil.cpu_count(logical=True) or 4
        return max(1, min(int(cores), 8))
    except Exception:
        return 4


def _getRamMax():
    try:
        totalMB = int(psutil.virtual_memory().total / 1048576 * 0.5)
        return max(512, min(totalMB, 8192))
    except Exception:
        return 2048


_LanguageList = _getLanguageList()
_threads = _getThreads()
_ramMax = _getRamMax()

globalOptions = {
    "title": tr("RapidOCR ONNX（本地离线 / ARM64适配）"),
    "type": "group",
    "cpu_threads": {
        "title": tr("线程数"),
        "default": _threads,
        "min": 1,
        "max": 32,
        "isInt": True,
        "toolTip": tr("ONNX Runtime 推理线程数，建议设为物理核心数（4~8）。"),
    },
    "ram_max": {
        "title": tr("内存占用限制"),
        "default": _ramMax,
        "min": -1,
        "unit": "MB",
        "isInt": True,
        "toolTip": tr("值>0时启用。进程内存占用超过该值时，自动释放并重建推理引擎。"),
    },
    "ram_time": {
        "title": tr("内存闲时清理"),
        "default": 60,
        "min": -1,
        "unit": tr("秒"),
        "isInt": True,
        "toolTip": tr("值>0时启用。引擎空闲时间超过该值时，自动释放内存，下次识别时按需重建。"),
    },
}

localOptions = {
    "title": tr("文字识别（RapidOCR ONNX）"),
    "type": "group",
    "language": {
        "title": tr("语言/模型库"),
        "optionsList": _LanguageList,
    },
    "cls": {
        "title": tr("纠正文本方向"),
        "default": False,
        "toolTip": tr("启用方向分类，识别倒置（180°）文本。可能略微降低识别速度。"),
    },
    "limit_side_len": {
        "title": tr("限制图像边长"),
        "optionsList": [
            [960, "960 " + tr("（默认）")],
            [2880, "2880"],
            [4320, "4320"],
            [999999, tr("无限制")],
        ],
        "toolTip": tr("将边长大于该值的图片进行压缩，可以提高识别速度，过大图片建议限制边长。"),
    },
}
