# 软件渲染选项 (Qt6 / PySide6 适配)

from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow, QSGRendererInterface
from PySide6.QtCore import Qt
import os
import sys

from umi_log import logger
from . import pre_configs
from ..platform import Platform

_GLDict = {
    "AA_UseDesktopOpenGL": Qt.AA_UseDesktopOpenGL,
    "AA_UseOpenGLES": Qt.AA_UseDesktopOpenGL,  # Qt6 已移除 AA_UseOpenGLES，统一映射至 OpenGL RHI
    "AA_UseSoftwareOpenGL": Qt.AA_UseSoftwareOpenGL,
}
_Opt = ""


def initOpengl():
    global _Opt
    # 允许通过环境变量强制软渲染（适配无 OpenGL 驱动、虚拟机或无头环境）
    if os.environ.get("UMI_SOFTWARE_RENDER", "").lower() in ("1", "true", "yes"):
        opt = "AA_UseSoftwareOpenGL"
    else:
        opt = getOpengl()
        if opt not in _GLDict:
            opt = Platform.getOpenGLUse()
            setOpengl(opt)
    # Linux 无头模式下优先使用软渲染避免 GLX/EGL 初始化失败
    if os.environ.get("HEADLESS", "").lower() == "true":
        opt = "AA_UseSoftwareOpenGL"
    if opt == "AA_UseSoftwareOpenGL":
        QGuiApplication.setAttribute(Qt.AA_UseSoftwareOpenGL, True)
        QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.Software)
    else:
        QGuiApplication.setAttribute(Qt.AA_UseDesktopOpenGL, True)
        if sys.platform.startswith("linux"):
            # Linux/麒麟平台显式走 OpenGL RHI，避免默认尝试 Vulkan 失败
            QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.OpenGL)
    _Opt = opt


def checkOpengl():
    # Qt6 RHI 已统一管理渲染后端，不再需要 Qt5 Win7 GLES 检查
    pass


def setOpengl(opt):
    if opt not in _GLDict:
        raise ValueError
    pre_configs.setValue("opengl", opt)


def getOpengl():
    return pre_configs.getValue("opengl")


# OpenGL渲染模式
# 启用 OpenGL 上下文之间的资源共享
# QGuiApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
# 渲染模式，【减少窗口调整大小时内容的抖动】
# 方式一：启用OpenGL软件渲染。性能最差，CPU占用率大幅提升，效果最好。
# QGuiApplication.setAttribute(Qt.AA_UseSoftwareOpenGL, True)
# 方式二：使用 桌面 OpenGL（例如 opengl32.dll 或 libGL.so）。性能最好，效果较差。
# QGuiApplication.setAttribute(Qt.AA_UseDesktopOpenGL, True)
# 方式三：使用 OpenGL ES 2.0 或更高版本，用d3d接口抽象成Opengl。性能和效果都很好。但兼容性很差：
# 1. ColorOverlay必须开启cache，否则无法渲染透明层。
# 2. 需要系统安装dx9和OpenGL3。虚拟机中可能无法使用。需要检查兼容性！！！
# 必须做兼容性判定，兼容时才启用AA_UseOpenGLES。
# QGuiApplication.setAttribute(Qt.AA_UseOpenGLES, True)
