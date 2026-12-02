// ==============================================================
// =============== 对Settings的封装，提供本地化保存 ===============
// ==============================================================

import QtCore

Settings {
    id: settingsRoot
    location: "./.settings" // Qt6 QtCore.Settings 使用 location 指定本地配置文件

    function setSafeValue(key, val) {
        if (val === undefined) {
            return
        }
        if (val !== null && typeof val === "object") {
            settingsRoot.setValue(key, "__umi_json__:" + JSON.stringify(val))
        } else {
            settingsRoot.setValue(key, val)
        }
    }

    function getSafeValue(key, defaultVal) {
        let val = settingsRoot.value(key, defaultVal)
        if (typeof val === "string" && val.startsWith("__umi_json__:")) {
            try {
                return JSON.parse(val.substring(13))
            } catch (e) {
                return defaultVal
            }
        }
        return val
    }
}
