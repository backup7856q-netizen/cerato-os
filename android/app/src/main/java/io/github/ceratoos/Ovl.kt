package io.github.ceratoos

import android.annotation.SuppressLint
import android.content.Intent
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.webkit.WebViewAssetLoader

/**
 * "Waze de fundo": o Waze (ou Google Maps) abre em tela cheia e a Cerato OS desenha por cima,
 * com a permissão "sobrepor a outros apps":
 *  - uma janela de degradê preto à esquerda que NÃO pega toque (alpha 0.8: o Android 12+ só deixa o
 *    toque passar para o app de baixo se a janela por cima for no máximo 80% opaca);
 *  - uma janela estreita com os cartões (overlay.html), que vira uma aba pequena quando escondida.
 * Fora dessas áreas o toque vai direto para o Waze. A tela principal continua calculando
 * velocidade, limite e rua e manda os dados por push().
 */
class Ovl(private val act: MainActivity) {
    private val app = act.applicationContext
    private val wm = app.getSystemService(WindowManager::class.java)
    private var fade: View? = null
    private var web: WebView? = null
    private var webLp: WindowManager.LayoutParams? = null
    private var shown = false

    /** modo ligado (o usuário escolheu Waze de fundo); as janelas aparecem quando a Cerato sai da frente */
    var mode = false
        private set
    var hidden = false
        private set
    var pkg = "com.waze"
        private set

    fun canDraw(): Boolean = Build.VERSION.SDK_INT < 23 || Settings.canDrawOverlays(act)

    fun askPermission() {
        try {
            act.startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:" + act.packageName)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } catch (_: Exception) {
            try { act.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + act.packageName)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) } catch (_: Exception) {}
        }
    }

    /** Liga o modo e abre o app de mapa em tela cheia. Retorna "ok", "perm" ou "sem app". */
    fun start(p: String): String {
        if (!canDraw()) { askPermission(); return "perm" }
        val i = act.packageManager.getLaunchIntentForPackage(p) ?: return "sem app"
        pkg = p; mode = true; hidden = false
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED)
        act.startActivity(i)
        return "ok"
    }

    /** Volta ao app de mapa (com o modo já ligado). */
    fun toMap() {
        val i = act.packageManager.getLaunchIntentForPackage(pkg) ?: return
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK); act.startActivity(i)
    }

    fun stop() {
        mode = false; hide()
        act.bringFront()
    }

    private fun scale(): Float {
        val m = act.resources.displayMetrics
        return maxOf(m.widthPixels, m.heightPixels) / 1280f
    }

    private fun type() = if (Build.VERSION.SDK_INT >= 26) WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        else @Suppress("DEPRECATION") WindowManager.LayoutParams.TYPE_PHONE

    @SuppressLint("SetJavaScriptEnabled")
    fun show() {
        if (!mode || shown || !canDraw()) return
        val m = act.resources.displayMetrics
        val W = maxOf(m.widthPixels, m.heightPixels)
        val s = scale()
        try {
            // degradê (não pega toque)
            val f = View(app)
            f.background = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT,
                intArrayOf(0xF5000000.toInt(), 0xE6000000.toInt(), 0xAA000000.toInt(), 0x55000000, 0x00000000))
            val flp = WindowManager.LayoutParams((W * 0.6f).toInt(), WindowManager.LayoutParams.MATCH_PARENT, type(),
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                    WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN, PixelFormat.TRANSLUCENT)
            flp.gravity = Gravity.TOP or Gravity.START
            flp.alpha = 0.8f
            f.visibility = if (hidden) View.GONE else View.VISIBLE
            wm.addView(f, flp); fade = f

            // cartões
            val loader = WebViewAssetLoader.Builder().addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(app)).build()
            val w = WebView(app)
            w.setBackgroundColor(0)
            w.settings.javaScriptEnabled = true
            w.settings.domStorageEnabled = true
            w.settings.textZoom = 100
            w.settings.useWideViewPort = false
            w.setInitialScale((s * 100).toInt())
            w.isVerticalScrollBarEnabled = false; w.isHorizontalScrollBarEnabled = false
            w.webViewClient = object : WebViewClient() {
                override fun shouldInterceptRequest(v: WebView, r: WebResourceRequest): WebResourceResponse? = loader.shouldInterceptRequest(r.url)
            }
            w.addJavascriptInterface(Js(), "CeratoOvl")
            val lp = WindowManager.LayoutParams(0, 0, type(),
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN, PixelFormat.TRANSLUCENT)
            lp.gravity = Gravity.TOP or Gravity.START
            webLp = lp; size(lp)
            wm.addView(w, lp); web = w
            w.loadUrl("https://appassets.androidplatform.net/assets/web/overlay.html")
            shown = true
        } catch (e: Exception) {
            act.logErr("sobreposição: " + e.message)
            hide()
        }
    }

    /** tamanho da janela dos cartões: coluna de 360 (escala 1280) ou aba 72x150 no meio da borda esquerda */
    private fun size(lp: WindowManager.LayoutParams) {
        val s = scale()
        val m = act.resources.displayMetrics
        val H = minOf(m.widthPixels, m.heightPixels)
        if (hidden) { lp.width = (72 * s).toInt(); lp.height = (150 * s).toInt(); lp.x = 0; lp.y = (H - lp.height) / 2 }
        else { lp.width = (360 * s).toInt(); lp.height = WindowManager.LayoutParams.MATCH_PARENT; lp.x = 0; lp.y = 0 }
    }

    fun hide() {
        fade?.let { try { wm.removeView(it) } catch (_: Exception) {} }
        web?.let { try { wm.removeView(it) } catch (_: Exception) {}; try { it.destroy() } catch (_: Exception) {} }
        fade = null; web = null; webLp = null; shown = false
    }

    fun setHidden(h: Boolean) {
        hidden = h
        fade?.visibility = if (h) View.GONE else View.VISIBLE
        val w = web; val lp = webLp
        if (w != null && lp != null) { size(lp); try { wm.updateViewLayout(w, lp) } catch (_: Exception) {} }
    }

    /** dados da tela principal (velocidade, limite, rua, música, óleo...) */
    fun push(json: String) {
        val w = web ?: return
        w.post { w.evaluateJavascript("window.ovl&&ovl($json)", null) }
    }

    inner class Js {
        @JavascriptInterface fun cmd(c: String) { act.runOnUiThread { PhoneListenerService.command(act, c) } }
        @JavascriptInterface fun setHidden(h: Boolean) { act.runOnUiThread { this@Ovl.setHidden(h) } }
        @JavascriptInterface fun home() { act.runOnUiThread { act.bringFront() } }
        @JavascriptInterface fun stop() { act.runOnUiThread { this@Ovl.stop() } }
        @JavascriptInterface fun ready() { act.runOnUiThread { act.push("ovl", org.json.JSONObject().put("ready", true).put("hid", hidden)) } }
    }
}
