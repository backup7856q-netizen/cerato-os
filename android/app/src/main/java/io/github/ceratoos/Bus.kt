package io.github.ceratoos

import org.json.JSONObject

/** Liga os serviços (GPS, música, notificações) à tela. */
object Bus {
    @Volatile var sink: ((String, JSONObject) -> Unit)? = null
    @Volatile var lastMedia: JSONObject? = null
    @Volatile var lastLoc: JSONObject? = null

    fun emit(type: String, data: JSONObject) {
        if (type == "media") lastMedia = data
        if (type == "loc") lastLoc = data
        sink?.invoke(type, data)
    }
}
