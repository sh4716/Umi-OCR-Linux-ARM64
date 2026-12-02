import QtQuick
import QtQuick.Effects

Item {
    // ========================= 【设定值】 =========================

    property string icon: ""
    property color color: theme.subTextColor
    property bool mirror: false // 水平翻转

    // =============================================================
    id: iconRoot
    readonly property bool useEffect: GraphicsInfo.api !== GraphicsInfo.Software

    Image {
        id: image
        anchors.fill: parent
        source: icon ? `../../images/icons/${icon}.svg` : ""
        fillMode: Image.PreserveAspectFit // 均匀缩放
        visible: !iconRoot.useEffect // 软渲染模式直接显示原图标，避免Shader不可用时空白
        mirror: iconRoot.mirror
        layer.enabled: iconRoot.useEffect
    }
    Rectangle {
        id: colorRect
        anchors.fill: parent
        color: iconRoot.color
        visible: false
        layer.enabled: iconRoot.useEffect
    }
    // 填充颜色（Qt6 MultiEffect 等价替换 ColorOverlay）
    MultiEffect {
        id: overlay
        anchors.fill: parent
        visible: iconRoot.useEffect
        source: colorRect
        maskEnabled: true
        maskSource: image
    }
}
