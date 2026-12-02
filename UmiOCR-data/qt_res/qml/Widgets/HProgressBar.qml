// =========================================
// =============== 水平进度条 ===============
// =========================================

import QtQuick 2.15
import QtQuick.Effects

Item {
    id: progressBarRoot
    property real percent: 0 // 百分比，0~1
    property color color: theme.coverColor1 // 背景颜色
    property color highlightColor: theme.yesColor // 高亮颜色
    property real radius: size_.btnRadius // 整体圆角

    // 内圆角裁切遮罩（须为进度条内容层的兄弟节点）
    Rectangle {
        id: progressBarMask
        anchors.fill: parent
        radius: progressBarRoot.radius
        visible: false
        layer.enabled: GraphicsInfo.api !== GraphicsInfo.Software
    }
    Rectangle {
        anchors.fill: parent
        color: progressBarRoot.color
        radius: progressBarRoot.radius
        Rectangle {
            width: progressBarRoot.percent * parent.width // 宽度动态计算
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            radius: progressBarRoot.radius
            color: progressBarRoot.highlightColor
        }
        // 内圆角裁切
        layer.enabled: GraphicsInfo.api !== GraphicsInfo.Software
        layer.effect: MultiEffect {
            maskEnabled: true
            maskSource: progressBarMask
        }
    }
}