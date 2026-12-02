# Umi-OCR 插件接口： RapidOCR ONNX (Linux ARM64 / 银河麒麟离线适配版)
# 基于 RapidOCR + ONNX Runtime，全离线加载本地 PP-OCRv4 / PP-OCRv5 ONNX 模型。

import base64
import ctypes
import gc
import io
import os
import sys
import threading

import cv2
import numpy as np
import psutil
from PIL import Image

from call_func import CallFunc
from .rapidocr_config import CLS_MODEL, MODEL_PROFILE_MAP, MODELS_DIR


def _trim_memory():
    """释放 Python 与 glibc 堆内存（Linux 上调用 malloc_trim 立即归还给操作系统）。"""
    gc.collect()
    if sys.platform.startswith("linux"):
        try:
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except Exception:
            pass


def _decode_image_bytes(imageBytes: bytes):
    """将图片字节流解码为 OpenCV BGR ndarray，失败时回退使用 Pillow 解码。"""
    arr = np.frombuffer(imageBytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is not None:
        return img
    # 回退到 Pillow（支持部分 OpenCV 无法直接解码的格式如某些 TIFF/GIF/RGBA PNG）
    with Image.open(io.BytesIO(imageBytes)) as pil_img:
        rgb = pil_img.convert("RGB")
        return cv2.cvtColor(np.array(rgb), cv2.COLOR_RGB2BGR)


def _decode_image_path(imgPath: str):
    """支持中文及任意 Unicode 路径读取图片。"""
    if not os.path.isfile(imgPath):
        raise FileNotFoundError(f"Image file not found: {imgPath}")
    with open(imgPath, "rb") as f:
        data = f.read()
    return _decode_image_bytes(data)


class Api:
    def __init__(self, globalArgd):
        self.engine = None
        self.lock = threading.Lock()
        self.activeKey = None
        self.currentArgd = {}

        # 全局配置
        self.cpu_threads = int(globalArgd.get("cpu_threads", 4) or 4)
        self.ramInfo = {"max": -1, "time": -1, "timerID": ""}
        m = globalArgd.get("ram_max", -1)
        if isinstance(m, (int, float)):
            self.ramInfo["max"] = m
        t = globalArgd.get("ram_time", -1)
        if isinstance(t, (int, float)):
            self.ramInfo["time"] = t

        if not os.path.isdir(MODELS_DIR):
            raise ValueError(f'[Error] Models directory "{MODELS_DIR}" does not exist.')

    def _build_params(self, argd):
        from rapidocr import EngineType

        lang = argd.get("language", "ch_v5")
        if lang not in MODEL_PROFILE_MAP:
            lang = "ch_v5"
        profile = MODEL_PROFILE_MAP[lang]
        detPath = os.path.join(MODELS_DIR, profile["det"])
        recPath = os.path.join(MODELS_DIR, profile["rec"])
        clsPath = os.path.join(MODELS_DIR, CLS_MODEL)

        for p in (detPath, recPath, clsPath):
            if not os.path.isfile(p):
                raise FileNotFoundError(f"Offline ONNX model not found: {p}")

        use_cls = bool(argd.get("cls", False))
        limit_side_len = int(argd.get("limit_side_len", 960) or 960)
        if limit_side_len <= 0:
            limit_side_len = 960

        cfg_key = (lang, use_cls, limit_side_len, self.cpu_threads)
        params = {
            "Global.use_det": True,
            "Global.use_cls": use_cls,
            "Global.use_rec": True,
            "Global.max_side_len": max(2000, limit_side_len) if limit_side_len < 999999 else 100000,
            "Global.log_level": "error",
            "Global.model_root_dir": MODELS_DIR,
            "EngineConfig.onnxruntime.intra_op_num_threads": self.cpu_threads,
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
            "EngineConfig.onnxruntime.enable_cpu_mem_arena": False,
            "Det.engine_type": EngineType.ONNXRUNTIME,
            "Det.model_path": detPath,
            "Det.limit_type": "max",
            "Det.limit_side_len": limit_side_len,
            "Cls.engine_type": EngineType.ONNXRUNTIME,
            "Cls.model_path": clsPath,
            "Rec.engine_type": EngineType.ONNXRUNTIME,
            "Rec.model_path": recPath,
        }
        return cfg_key, params

    def _init_engine_locked(self, argd):
        from rapidocr import RapidOCR

        cfg_key, params = self._build_params(argd)
        if self.engine is not None and self.activeKey == cfg_key:
            return
        self.engine = None
        self.activeKey = None
        _trim_memory()
        self.engine = RapidOCR(params=params)
        self.activeKey = cfg_key
        self.currentArgd = dict(argd)

    # 启动引擎。返回： "" 成功，"[Error] xxx" 失败
    def start(self, argd):
        with self.lock:
            try:
                self._init_engine_locked(argd)
                return ""
            except Exception as e:
                self.engine = None
                self.activeKey = None
                return f"[Error] RapidOCR ONNX init fail. Argd: {argd}\n{e}"

    def stop(self):
        with self.lock:
            if self.ramInfo["timerID"]:
                CallFunc.delayStop(self.ramInfo["timerID"])
                self.ramInfo["timerID"] = ""
            if self.engine is not None:
                self.engine = None
                self.activeKey = None
                _trim_memory()

    def _release_idle(self):
        """空闲定时释放引擎，下次调用时自动按 currentArgd 重建。"""
        with self.lock:
            if self.engine is not None:
                self.engine = None
                self.activeKey = None
                _trim_memory()

    def _run_ndarray(self, img):
        self._runBefore()
        with self.lock:
            try:
                if self.engine is None:
                    self._init_engine_locked(self.currentArgd)
                result = self.engine(img)
            except Exception as e:
                return {"code": 102, "data": f"[Error] RapidOCR inference failed: {e}"}

        self._ramClear()

        if (
            result is None
            or result.boxes is None
            or result.txts is None
            or len(result.txts) == 0
        ):
            return {"code": 101, "data": ""}

        data = []
        scores = result.scores if result.scores is not None else [1.0] * len(result.txts)
        for box, txt, score in zip(result.boxes, result.txts, scores):
            pts = [[int(round(float(p[0]))), int(round(float(p[1])))] for p in box]
            data.append(
                {
                    "text": str(txt),
                    "box": pts,
                    "score": float(score),
                }
            )
        if not data:
            return {"code": 101, "data": ""}
        return {"code": 100, "data": data}

    def runPath(self, imgPath: str):
        try:
            img = _decode_image_path(imgPath)
        except Exception as e:
            return {"code": 102, "data": f"[Error] Failed to read image path: {e}"}
        return self._run_ndarray(img)

    def runBytes(self, imageBytes):
        try:
            img = _decode_image_bytes(imageBytes)
        except Exception as e:
            return {"code": 102, "data": f"[Error] Failed to decode image bytes: {e}"}
        return self._run_ndarray(img)

    def runBase64(self, imageBase64):
        try:
            if isinstance(imageBase64, str) and "," in imageBase64[:64] and "base64" in imageBase64[:64]:
                imageBase64 = imageBase64.split(",", 1)[1]
            raw = base64.b64decode(imageBase64)
        except Exception as e:
            return {"code": 102, "data": f"[Error] Failed to decode base64: {e}"}
        return self.runBytes(raw)

    def _runBefore(self):
        if self.ramInfo["timerID"]:
            CallFunc.delayStop(self.ramInfo["timerID"])
            self.ramInfo["timerID"] = ""

    def _ramClear(self):
        if self.ramInfo["max"] > 0:
            try:
                rss_mb = psutil.Process(os.getpid()).memory_info().rss / 1048576
                if rss_mb > self.ramInfo["max"]:
                    self._release_idle()
            except Exception:
                pass
        if self.ramInfo["time"] > 0:
            self.ramInfo["timerID"] = CallFunc.delay(
                self._release_idle, self.ramInfo["time"]
            )
