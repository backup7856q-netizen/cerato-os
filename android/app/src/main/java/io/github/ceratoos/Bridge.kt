package io.github.ceratoos

import android.content.ComponentName
import android.content.Intent
import android.media.AudioManager
import android.provider.Settings
import android.webkit.JavascriptInterface
import org.json.JSONArray
import org.json.JSONObject

/** Funções que a página chama como window.CeratoNative.xxx(). */
class Bridge(private val act: MainActivity) {

    private val audio = act.getSystemService(AudioManager::class.java)
    private val updater = Updater(act)

    @JavascriptInterface fun version(): String = BuildConfig.VERSION_NAME

    // ---------- Partida da tela (diagnóstico) ----------
    @JavascriptInterface fun ready() = act.onPageReady()
    @JavascriptInterface fun jsError(m: String) = act.logErr(m)
    @JavascriptInterface fun bootFailed(m: String) = act.onBootFailed(m)
    @JavascriptInterface fun safeMode() = act.reloadSafe(true)
    @JavascriptInterface fun safeOff() = act.reloadSafe(false)
    @JavascriptInterface fun isSafe(): Boolean = act.safe
    @JavascriptInterface fun diagLog(): String = act.evLog()
    @JavascriptInterface fun diagClear() = act.clearEvLog()
    @JavascriptInterface fun alive(rf: Int) = act.onBeat(rf)
    @JavascriptInterface fun ev(m: String) = act.logEv(m.take(200))
    @JavascriptInterface fun reloadPage(why: String) = act.recover(why.take(120))

    // Bipe dos alertas pelo sistema (ToneGenerator): toca por cima da música sem pedir o foco de áudio,
    // então o Spotify NÃO pausa (o som pela página fazia o Android pausar a música).
    private var tone: android.media.ToneGenerator? = null
    @JavascriptInterface fun beep(n: Int) {
        act.runOnUiThread {
            try {
                val tg = tone ?: android.media.ToneGenerator(AudioManager.STREAM_MUSIC, 85).also { tone = it }
                for (k in 0 until n.coerceIn(1, 5)) act.window.decorView.postDelayed({ try { tg.startTone(android.media.ToneGenerator.TONE_PROP_BEEP, 140) } catch (_: Throwable) {} }, k * 220L)
            } catch (_: Throwable) {}
        }
    }

    // ---------- Tela inicial ----------
    @JavascriptInterface fun isDefaultHome(): Boolean = act.isDefaultHome()
    @JavascriptInterface fun setDefaultHome() { act.runOnUiThread { act.requestHome() } }

    // ---------- Volume ----------
    @JavascriptInterface fun getVolume(): Int = audio.getStreamVolume(AudioManager.STREAM_MUSIC)
    @JavascriptInterface fun getMaxVolume(): Int = audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
    @JavascriptInterface fun setVolume(v: Int) {
        val max = getMaxVolume()
        audio.setStreamVolume(AudioManager.STREAM_MUSIC, v.coerceIn(0, max), 0)
    }

    // ---------- Música (Spotify do celular pelo Bluetooth) ----------
    @JavascriptInterface fun notifStatus(): String = PhoneListenerService.status(act).toString()
    @JavascriptInterface fun mediaRefresh() = PhoneListenerService.refresh()
    @JavascriptInterface fun openAppInfo() {
        act.runOnUiThread {
            try {
                act.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, android.net.Uri.parse("package:" + act.packageName)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            } catch (_: Exception) { act.startActivity(Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
        }
    }

    @JavascriptInterface fun mediaSeek(sec: Double) {
        act.runOnUiThread { PhoneListenerService.seek(sec) }
    }

    @JavascriptInterface fun mediaCmd(cmd: String) {
        act.runOnUiThread { PhoneListenerService.command(act, cmd) }
    }

    @JavascriptInterface fun hasNotifAccess(): Boolean {
        val flat = Settings.Secure.getString(act.contentResolver, "enabled_notification_listeners") ?: return false
        val me = ComponentName(act, PhoneListenerService::class.java).flattenToString()
        return flat.split(":").any { it == me }
    }

    @JavascriptInterface fun openNotifAccess() {
        act.runOnUiThread {
            try {
                act.startActivity(Intent("android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS"))
            } catch (_: Exception) {
                act.startActivity(Intent(Settings.ACTION_SETTINGS))
            }
        }
    }

    // ---------- Apps ----------
    @JavascriptInterface fun listApps(): String {
        val pm = act.packageManager
        val i = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        val arr = JSONArray()
        pm.queryIntentActivities(i, 0)
            .filter { it.activityInfo.packageName != act.packageName }
            .map { it.loadLabel(pm).toString() to it.activityInfo.packageName }
            .distinctBy { it.second }
            .sortedBy { it.first.lowercase() }
            .forEach { arr.put(JSONObject().put("label", it.first).put("pkg", it.second)) }
        return arr.toString()
    }

    /** Ícone do app em PNG (data URL), para os atalhos do Início. "" se não achar. */
    @JavascriptInterface fun appIcon(pkg: String): String = try {
        val d = act.packageManager.getApplicationIcon(pkg)
        val n = 96
        val bmp = android.graphics.Bitmap.createBitmap(n, n, android.graphics.Bitmap.Config.ARGB_8888)
        val c = android.graphics.Canvas(bmp)
        d.setBounds(0, 0, n, n); d.draw(c)
        val out = java.io.ByteArrayOutputStream()
        bmp.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, out)
        bmp.recycle()
        "data:image/png;base64," + android.util.Base64.encodeToString(out.toByteArray(), android.util.Base64.NO_WRAP)
    } catch (e: Throwable) { "" }

    /** Brilho da tela só nesta janela (0..1); valor < 0 devolve ao brilho do sistema. */
    @JavascriptInterface fun setBrightness(v: Float) {
        act.runOnUiThread {
            val lp = act.window.attributes
            lp.screenBrightness = if (v < 0f) android.view.WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_NONE else v.coerceIn(0.02f, 1f)
            act.window.attributes = lp
        }
    }

    @JavascriptInterface fun launchApp(pkg: String): Boolean {
        val i = act.packageManager.getLaunchIntentForPackage(pkg) ?: return false
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        act.runOnUiThread { act.startActivity(i) }
        return true
    }

    @JavascriptInterface fun openSettings() {
        act.runOnUiThread { act.startActivity(Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
    }

    // ---------- Mapa do RS ----------
    @JavascriptInterface fun mapaInfo(): String = act.mapPack.info()
    @JavascriptInterface fun mapaImportar() { act.runOnUiThread { act.pickMapFile() } }
    @JavascriptInterface fun mapaBaixar(url: String) = act.mapPack.download(url)

    // ---------- Atualização pelo GitHub ----------
    @JavascriptInterface fun checkUpdate() = updater.check()
    @JavascriptInterface fun peekUpdate() = updater.peek()
    @JavascriptInterface fun appVersion(): String = BuildConfig.VERSION_NAME

    // ---------- GPS ----------
    /** Estado do GPS: permissão, provedores ligados e a última posição conhecida (para abrir já no lugar certo). */
    @JavascriptInterface fun gpsStatus(): String {
        val lm = act.getSystemService(android.location.LocationManager::class.java)
        val o = JSONObject().put("perm", act.hasLocPerm())
        try { o.put("gps", lm.isProviderEnabled(android.location.LocationManager.GPS_PROVIDER)).put("provs", JSONArray(lm.getProviders(true))) } catch (_: Exception) {}
        act.bestLastKnown()?.let { o.put("lat", it.latitude).put("lon", it.longitude).put("acc", it.accuracy.toDouble()).put("age", (System.currentTimeMillis() - it.time) / 1000) }
        return o.toString()
    }
    @JavascriptInterface fun gpsRestart() { act.runOnUiThread { act.startLocation(true) } }
    @JavascriptInterface fun openLocationSettings() {
        act.runOnUiThread { try { act.startActivity(Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) } catch (_: Exception) {} }
    }
}
