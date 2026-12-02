// =========================================
// =============== 文件选择窗 ===============
// =========================================
// Qt6 / PySide6 兼容封装，保持与原 QtQuick.Dialogs 1.3 一致的接口

import QtQuick
import QtCore
import QtQuick.Dialogs as QtDialogs

Item {
    id: root
    property string title: ""
    property bool selectExisting: true
    property bool selectFolder: false
    property bool selectMultiple: false
    property var nameFilters: []
    property url folder: shortcuts.home
    property url fileUrl: ""
    property var fileUrls: []
    property var fileUrls_: [] // 缓存处理好的本地路径字符串列表

    readonly property var shortcuts: ({
        desktop: StandardPaths.writableLocation(StandardPaths.DesktopLocation),
        pictures: StandardPaths.writableLocation(StandardPaths.PicturesLocation),
        documents: StandardPaths.writableLocation(StandardPaths.DocumentsLocation),
        home: StandardPaths.writableLocation(StandardPaths.HomeLocation)
    })

    signal accepted()
    signal rejected()

    function open() {
        if (selectFolder) {
            folderDlg.currentFolder = root.folder
            folderDlg.open()
        } else {
            fileDlg.currentFolder = root.folder
            fileDlg.open()
        }
    }

    QtDialogs.FileDialog {
        id: fileDlg
        title: root.title
        nameFilters: root.nameFilters ? root.nameFilters : []
        fileMode: !root.selectExisting
            ? QtDialogs.FileDialog.SaveFile
            : (root.selectMultiple ? QtDialogs.FileDialog.OpenFiles : QtDialogs.FileDialog.OpenFile)
        onAccepted: {
            if (root.selectMultiple) {
                root.fileUrls = selectedFiles
                root.fileUrl = selectedFiles.length > 0 ? selectedFiles[0] : ""
            } else {
                root.fileUrl = selectedFile
                root.fileUrls = selectedFile ? [selectedFile] : []
            }
            if (!root.selectExisting && root.fileUrl) {
                let s = root.fileUrl.toString()
                if (s.startsWith("file:///")) {
                    // Linux 保留根斜杠 /home/...，Windows 去掉前缀得到 C:/...
                    s = (s.length > 9 && s[9] === ":") ? s.substring(8) : s.substring(7)
                }
                root.fileUrls_ = [decodeURIComponent(s)]
            } else {
                root.fileUrls_ = qmlapp.utilsConnector.QUrl2String(root.fileUrls)
            }
            root.accepted()
        }
        onRejected: root.rejected()
    }

    QtDialogs.FolderDialog {
        id: folderDlg
        title: root.title
        onAccepted: {
            root.fileUrl = selectedFolder
            root.fileUrls = selectedFolder ? [selectedFolder] : []
            root.fileUrls_ = qmlapp.utilsConnector.QUrl2String(root.fileUrls)
            root.accepted()
        }
        onRejected: root.rejected()
    }
}
