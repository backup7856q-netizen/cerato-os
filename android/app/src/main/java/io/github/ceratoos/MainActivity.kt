package io.github.ceratoos

import android.Manifest
import android.app.role.RoleManager
import android.provider.Settings
import android.annotation.SuppressLint
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.location.GnssStatus
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.media.AudioManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.webkit.ConsoleMessage
import android.webkit.RenderProcessGoneDetail
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.webkit.WebViewCompat
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.webkit.WebViewAssetLoader
import org.json.JSONObject
import java.io.File

class MainActivity : ComponentActivity() {

    private var webOrNull: WebView? = null
    /** Waze de fundo com os cartões por cima (Ovl.kt) */
    val ovl by lazy { Ovl(this) }

    /** Traz a Cerato OS para a frente (botão "Cerato" dos cartões, "Sair do modo"). */
    fun bringFront() {
        try { startActivity(Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_REORDER_TO_FRONT)) } catch (_: Exception) {}
    }
    private val web: WebView get() = webOrNull!!
    private lateinit var root: FrameLayout
    private var diag: View? = null
    private var ready = false
    private var crashes = 0
    private var splash: TextView? = null
    private var blackChecks = 0
    private val errs = ArrayDeque<String>()
    private val prefs by lazy { getSharedPreferences("cerato", MODE_PRIVATE) }
    var safe: Boolean
        get() = prefs.getBoolean("safe", false)
        set(v) { prefs.edit().putBoolean("safe", v).apply() }
    private lateinit var audio: AudioManager
    private val main = Handler(Looper.getMainLooper())
    private var pageReady = false
    // vigia: a página manda um "estou viva" a cada 2 s com o nº de quadros desenhados
    @Volatile private var beatT = 0L
    @Volatile private var beatRf = -1
    @Volatile private var rfT = 0L
    private var resumed = false
    private var backWait = 0
    private var backDone = 0
    private var locStarted = false

    /** Pacote de mapa do RS (files/mapa/). */
    val mapPack by lazy { MapPack(this) }
    private val pickMap = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) mapPack.importFrom(uri)
    }
    fun pickMapFile() {
        try { pickMap.launch(arrayOf("application/zip", "application/x-zip-compressed", "application/octet-stream", "*/*")) }
        catch (e: Exception) { Bus.emit("mapa", JSONObject().put("msg", "Não consegui abrir o seletor de arquivos.")) }
    }

    private val volReceiver = object : BroadcastReceiver() {
        override fun onReceive(c: Context, i: Intent) = sendVolume()
    }

    private val locListener = object : LocationListener {
        override fun onLocationChanged(l: Location) {
            val o = JSONObject()
                .put("lat", l.latitude).put("lon", l.longitude)
                .put("spd", if (l.hasSpeed()) l.speed.toDouble() else 0.0)
                .put("brg", if (l.hasBearing()) l.bearing.toDouble() else JSONObject.NULL)
                .put("alt", if (l.hasAltitude()) l.altitude else JSONObject.NULL)
                .put("acc", if (l.hasAccuracy()) l.accuracy.toDouble() else 99.0)
                .put("prov", l.provider ?: "")
                .put("age", ((System.currentTimeMillis() - l.time) / 1000).coerceAtLeast(0))
            Bus.emit("loc", o)
        }
        @Deprecated("Deprecated in Java")
        override fun onStatusChanged(p: String?, s: Int, e: Bundle?) {}
        override fun onProviderEnabled(p: String) {}
        override fun onProviderDisabled(p: String) {}
    }

    private val gnssCallback by lazy {
        if (Build.VERSION.SDK_INT >= 24) object : GnssStatus.Callback() {
            override fun onSatelliteStatusChanged(st: GnssStatus) {
                var used = 0
                for (i in 0 until st.satelliteCount) if (st.usedInFix(i)) used++
                Bus.emit("sats", JSONObject().put("used", used).put("seen", st.satelliteCount))
            }
        } else null
    }

    /** Janela do app sempre no brilho máximo do painel (o dono reclamou que dentro do app ficava mais escuro que fora). */
    fun fullBright() {
        val lp = window.attributes; lp.screenBrightness = 1f; window.attributes = lp
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        audio = getSystemService(AUDIO_SERVICE) as AudioManager
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        fullBright()
        immersive()

        // erro fatal do app: guarda o motivo para mostrar na próxima abertura (em vez de só tela preta)
        val prev = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { t, e ->
            try {
                val sw = java.io.StringWriter(); e.printStackTrace(java.io.PrintWriter(sw))
                logEv("erro no app: " + e.javaClass.simpleName + ": " + (e.message ?: "").take(160))
                prefs.edit().putString("fatal", sw.toString().take(1500)).putBoolean("safe", true).commit()
            } catch (_: Throwable) {}
            prev?.uncaughtException(t, e)
        }
        root = TapRoot(this) { showDiag("Diagnóstico aberto pelo atalho (5 toques no canto).") }.apply { setBackgroundColor(0xFF000000.toInt()) }
        setContentView(root)
        splash = TextView(this).apply {
            text = "Cerato OS " + BuildConfig.VERSION_NAME + "\niniciando…" + (if (safe) "\n(modo seguro, sem 3D)" else "")
            textSize = 22f; setTextColor(0xFF9A9CA5.toInt()); gravity = Gravity.CENTER
            setBackgroundColor(0xFF000000.toInt())
        }
        root.addView(splash, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        // a última abertura não chegou ao fim: abre no modo seguro desta vez
        val failedBoots = prefs.getInt("failedBoots", 0)
        if (failedBoots >= 1 && !safe) { safe = true; logErr("a abertura anterior não terminou: modo seguro ligado") }
        prefs.edit().putInt("failedBoots", failedBoots + 1).apply()
        Bus.sink = { type, data -> push(type, data) }

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (diag != null) { hideDiag(); return }
                val w = webOrNull ?: return
                // se a página não responder ao Voltar em 4 s, está travada: recria a tela
                val myWeb = w; val ask = ++backWait
                main.postDelayed({ if (backDone < ask && webOrNull === myWeb && ready) recover("Voltar sem resposta") }, 4000)
                // Fecha painéis / volta ao Início; se já estiver no Início, sai do app.
                w.evaluateJavascript("window.ceratoBack?ceratoBack():false") { r ->
                    backDone = maxOf(backDone, ask)
                    // sendo a tela inicial, não há para onde voltar: fica no Início
                    if (r != "true" && !isDefaultHome()) moveTaskToBack(true)
                }
            }
        })
        exitReasons()
        createWeb()
        askLocation()
        prefs.getString("fatal", null)?.let { f ->
            prefs.edit().remove("fatal").apply()
            logErr(f)
            main.postDelayed({ showDiag("O app fechou com erro na última vez (detalhes abaixo). Foi ligado o modo seguro.") }, 300)
        }
    }

    /** Cria o WebView e carrega a central. Se o Android não tiver WebView, mostra a tela de diagnóstico. */
    @SuppressLint("SetJavaScriptEnabled")
    private fun createWeb() {
        pageReady = false; ready = false; beatT = 0L; backDone = backWait
        if (splash == null && webOrNull != null) {
            splash = TextView(this).apply {
                text = "Cerato OS\nreabrindo a tela…"; textSize = 22f; setTextColor(0xFF9A9CA5.toInt()); gravity = Gravity.CENTER
                setBackgroundColor(0xFF000000.toInt())
            }
            root.addView(splash, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        }
        webOrNull?.let { root.removeView(it); try { it.destroy() } catch (_: Exception) {} }
        webOrNull = null
        val w = try { WebView(this) } catch (e: Throwable) {
            logErr("WebView não abriu: " + e.javaClass.simpleName + ": " + e.message)
            showDiag("O Android System WebView desta central não abriu. Atualize ou ative o \"Android System WebView\" (ou o Chrome) nas configurações de apps.")
            return
        }
        webOrNull = w
        root.addView(w, 0, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        w.setBackgroundColor(0xFF000000.toInt())

        val loader = WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this))
            .addPathHandler("/mapa/", WebViewAssetLoader.InternalStoragePathHandler(this, File(filesDir, "mapa").apply { mkdirs() }))
            .build()
        w.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            mediaPlaybackRequiresUserGesture = false
            allowFileAccess = false
            allowContentAccess = false
            setSupportZoom(false)
            builtInZoomControls = false
            displayZoomControls = false
            useWideViewPort = true
            loadWithOverviewMode = true
            textZoom = 100
        }
        w.webChromeClient = object : WebChromeClient() {
            override fun onConsoleMessage(m: ConsoleMessage): Boolean {
                if (m.messageLevel() == ConsoleMessage.MessageLevel.ERROR)
                    logErr(m.message() + " (" + (m.sourceId() ?: "").substringAfterLast('/') + ":" + m.lineNumber() + ")")
                return false
            }
        }
        w.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(v: WebView, r: WebResourceRequest): WebResourceResponse? =
                loader.shouldInterceptRequest(r.url)

            override fun onPageFinished(v: WebView, url: String) {
                pageReady = true
                Bus.lastMedia?.let { push("media", it) }
                // a posição conhecida chega antes da página: reenvia para o GPS 3D abrir onde o carro está
                Bus.lastLoc?.let { push("loc", it) }
                sendVolume()
            }

            override fun onRenderProcessGone(v: WebView, d: RenderProcessGoneDetail): Boolean {
                // o motor da página caiu (falta de memória ou GPU): recria em vez de ficar preto
                crashes++
                logErr("motor da página caiu (" + (if (d.didCrash()) "travou" else "sem memória") + "), vez " + crashes)
                logEv("tela recarregada: motor da página " + (if (d.didCrash()) "travou" else "foi fechado pelo Android por falta de memória"))
                // só liga o modo seguro (sem 3D) quando o motor TRAVA seguidamente; falta de memória só recarrega
                if (d.didCrash() && crashes >= 2 && !safe) safe = true
                main.post {
                    if (crashes >= 4) { root.removeView(v); webOrNull = null; showDiag("A tela da central caiu várias vezes seguidas.") }
                    else createWeb()
                }
                return true
            }
        }
        // mantém o motor da página com prioridade alta mesmo com outro app (Spotify) na frente
        try { w.setRendererPriorityPolicy(WebView.RENDERER_PRIORITY_IMPORTANT, false) } catch (_: Throwable) {}
        w.addJavascriptInterface(Bridge(this), "CeratoNative")
        w.loadUrl("https://appassets.androidplatform.net/assets/web/index.html" + if (safe) "?safe=1" else "")
        // se a página não avisar que abriu em 40 s, mostra o diagnóstico (com opção de continuar esperando)
        val myWeb = w
        main.postDelayed({ if (!ready && webOrNull === myWeb && diag == null) showDiag("A tela da central não terminou de abrir.") }, 40_000)
    }

    /** Chamado pela página a cada 2 s (Bridge.alive). */
    fun onBeat(rf: Int) {
        val now = android.os.SystemClock.uptimeMillis()
        beatT = now
        if (rf != beatRf) { beatRf = rf; rfT = now }
    }

    /** Vigia: se a página parar de responder (JS travado) ou de desenhar (GPU travada), recria a tela sozinho
     *  em vez de ficar preto e preso. Só confere com o app na frente e a página já aberta. */
    private val watchdog = object : Runnable {
        override fun run() {
            main.postDelayed(this, 3000)
            if (!resumed || !ready || diag != null || webOrNull == null || beatT == 0L) return
            val now = android.os.SystemClock.uptimeMillis()
            val why = when {
                now - beatT > 12_000 -> "a tela parou de responder"
                now - rfT > 12_000 -> "a tela parou de desenhar (GPU)"
                else -> null
            } ?: return
            recover(why)
        }
    }

    fun recover(why: String) = main.post {
        if (webOrNull == null || diag != null) return@post
        crashes++
        logErr("vigia: $why, vez $crashes")
        logEv("tela recarregada sozinha: $why")
        beatT = 0L; backDone = backWait
        if (crashes >= 4) { webOrNull?.let { root.removeView(it); try { it.destroy() } catch (_: Exception) {} }; webOrNull = null; showDiag("A tela da central travou várias vezes seguidas.") }
        else createWeb()
    }

    /** Registro permanente (últimos 30) do que fez o app fechar ou recarregar; aparece em Ajustes → Avançado. */
    fun logEv(m: String, t: Long = System.currentTimeMillis()) {
        try {
            val a = org.json.JSONArray(prefs.getString("evlog", "[]"))
            a.put(org.json.JSONObject().put("t", t).put("m", m))
            val b = org.json.JSONArray(); for (i in maxOf(0, a.length() - 30) until a.length()) b.put(a.get(i))
            prefs.edit().putString("evlog", b.toString()).commit()
        } catch (_: Throwable) {}
    }
    fun evLog(): String = prefs.getString("evlog", "[]") ?: "[]"
    fun clearEvLog() { prefs.edit().putString("evlog", "[]").apply() }

    /** Android 11+: motivo das últimas vezes que o processo do app morreu (memória, erro, travou...). */
    private fun exitReasons() {
        if (Build.VERSION.SDK_INT < 30) return
        try {
            val am = getSystemService(android.app.ActivityManager::class.java)
            val seen = prefs.getLong("exitSeen", 0L)
            val list = am.getHistoricalProcessExitReasons(packageName, 0, 8).filter { it.timestamp > seen }.sortedBy { it.timestamp }
            val txt = mapOf(1 to "o app saiu sozinho", 2 to "encerrado pelo sistema", 3 to "falta de memória", 4 to "erro no app",
                5 to "erro nativo (WebView ou GPU)", 6 to "travou e não respondeu", 7 to "falha ao iniciar", 8 to "permissão mudou",
                9 to "uso excessivo de recursos", 10 to "fechado pelo usuário", 11 to "parado pelo usuário", 12 to "dependência fechou",
                13 to "outro motivo", 14 to "congelado pelo sistema", 15 to "app mudou", 16 to "atualização do app")
            for (r in list) {
                if (r.reason == 16) continue
                val mem = if (r.pss > 0) " · usava " + (r.pss / 1024) + " MB" else ""
                logEv("app fechou: " + (txt[r.reason] ?: ("motivo " + r.reason)) + (r.description?.let { " (" + it.take(80) + ")" } ?: "") + mem, r.timestamp)
            }
            if (list.isNotEmpty()) prefs.edit().putLong("exitSeen", list.last().timestamp).apply()
        } catch (_: Throwable) {}
    }

    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)
        if (level >= 15) { // TRIM_MEMORY_RUNNING_CRITICAL / COMPLETE: libera cache de mapa na página
            logEv("Android avisou: memória quase acabando (nível $level)")
            webOrNull?.evaluateJavascript("window.ceratoTrim&&ceratoTrim()", null)
        }
    }

    fun logErr(m: String) {
        main.post { errs.addLast(m); while (errs.size > 12) errs.removeFirst() }
        android.util.Log.w("CeratoOS", m)
    }

    fun onPageReady() = main.post {
        ready = true; crashes = 0; hideDiag()
        prefs.edit().putInt("failedBoots", 0).apply()
        splash?.let { root.removeView(it) }; splash = null
        main.postDelayed({ checkBlack() }, 2500)
    }

    /** Confere se a tela realmente aparece: algumas centrais montam a página mas a GPU desenha tudo preto. */
    private fun checkBlack() {
        if (Build.VERSION.SDK_INT < 26 || diag != null || webOrNull == null) return
        val w = window.decorView.width; val hh = window.decorView.height
        if (w <= 0 || hh <= 0) return
        val bmp = android.graphics.Bitmap.createBitmap(w / 4, hh / 4, android.graphics.Bitmap.Config.ARGB_8888)
        try {
            android.view.PixelCopy.request(window, bmp, { res ->
                if (res != android.view.PixelCopy.SUCCESS) return@request
                var lit = 0
                val px = IntArray(bmp.width * bmp.height); bmp.getPixels(px, 0, bmp.width, 0, 0, bmp.width, bmp.height)
                for (c in px) { val l = ((c shr 16) and 255) + ((c shr 8) and 255) + (c and 255); if (l > 240) lit++ }
                if (lit * 1000 < px.size) onBlack() else blackChecks = 0
            }, main)
        } catch (e: Throwable) { logErr("PixelCopy: " + e.message) }
    }

    private fun onBlack() {
        blackChecks++
        logErr("a página abriu mas a tela ficou preta (tentativa " + blackChecks + ")")
        when (blackChecks) {
            1 -> { if (!safe) { safe = true; createWeb() } else { webOrNull?.setLayerType(View.LAYER_TYPE_SOFTWARE, null); main.postDelayed({ checkBlack() }, 2500) } }
            2 -> { webOrNull?.setLayerType(View.LAYER_TYPE_SOFTWARE, null); main.postDelayed({ checkBlack() }, 2500) }
            else -> showDiag("A página abriu, mas a central desenha a tela toda preta.")
        }
    }
    fun onBootFailed(m: String) = main.post { logErr(m); showDiag(m) }
    fun reloadSafe(on: Boolean) = main.post { safe = on; hideDiag(); createWeb() }

    private fun hideDiag() { diag?.let { root.removeView(it) }; diag = null }

    private fun webViewInfo(): String = try {
        val p = WebViewCompat.getCurrentWebViewPackage(this)
        if (p == null) "nenhum" else p.packageName + " " + p.versionName
    } catch (e: Throwable) { "?" }

    /** Tela nativa de socorro: nunca deixa a central presa numa tela preta. */
    private fun showDiag(why: String) {
        hideDiag()
        val d = 1.coerceAtLeast((resources.displayMetrics.density).toInt())
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(32 * d, 24 * d, 32 * d, 24 * d)
            setBackgroundColor(0xFF0B0B0D.toInt())
        }
        fun txt(s: String, size: Float, color: Int) = TextView(this).apply { text = s; textSize = size; setTextColor(color); setPadding(0, 4 * d, 0, 4 * d) }
        box.addView(txt("Cerato OS " + BuildConfig.VERSION_NAME, 26f, 0xFFFFFFFF.toInt()))
        box.addView(txt(why, 18f, 0xFFFF5A5F.toInt()))
        val info = StringBuilder()
            .append("Android ").append(Build.VERSION.RELEASE).append(" (SDK ").append(Build.VERSION.SDK_INT).append(") · ")
            .append(Build.MANUFACTURER).append(" ").append(Build.MODEL).append("\n")
            .append("WebView: ").append(webViewInfo()).append("\n")
            .append("Modo seguro (sem 3D): ").append(if (safe) "ligado" else "desligado").append(" · quedas: ").append(crashes)
        if (errs.isNotEmpty()) info.append("\n\nÚltimos erros:\n").append(errs.joinToString("\n"))
        box.addView(txt(info.toString(), 14f, 0xFFB8BAC2.toInt()))
        val row1 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setPadding(0, 12 * d, 0, 0) }
        val row2 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        fun btn(row: LinearLayout, label: String, act: () -> Unit) = row.addView(Button(this).apply {
            text = label; isAllCaps = false; textSize = 16f
            setOnClickListener { try { act() } catch (_: Exception) {} }
        }, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply { setMargins(4 * d, 4 * d, 4 * d, 4 * d) })
        btn(row1, "Tentar de novo") { hideDiag(); crashes = 0; createWeb() }
        btn(row1, if (safe) "Abrir no modo normal" else "Abrir no modo seguro (sem 3D)") { crashes = 0; reloadSafe(!safe) }
        if (webOrNull != null && !ready) btn(row1, "Continuar esperando") { hideDiag() }
        btn(row2, "Configurações do Android") { startActivity(Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
        btn(row2, "Trocar tela inicial") { startActivity(Intent(Settings.ACTION_HOME_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
        btn(row2, "Atualizar WebView") {
            val pk = try { WebViewCompat.getCurrentWebViewPackage(this)?.packageName } catch (_: Throwable) { null } ?: "com.google.android.webview"
            try { startActivity(Intent(Intent.ACTION_VIEW, android.net.Uri.parse("market://details?id=$pk")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
            catch (_: Exception) { startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, android.net.Uri.parse("package:$pk")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
        }
        box.addView(row1); box.addView(row2)
        val sv = ScrollView(this).apply { setBackgroundColor(0xFF0B0B0D.toInt()); addView(box) }
        root.addView(sv, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT, Gravity.CENTER))
        diag = sv
    }

    fun isDefaultHome(): Boolean {
        val i = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME)
        val r = packageManager.resolveActivity(i, PackageManager.MATCH_DEFAULT_ONLY)
        return r?.activityInfo?.packageName == packageName
    }

    /** Abre o pedido do Android para escolher a Cerato OS como tela inicial. */
    fun requestHome() {
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                val rm = getSystemService(RoleManager::class.java)
                if (rm != null && rm.isRoleAvailable(RoleManager.ROLE_HOME) && !rm.isRoleHeld(RoleManager.ROLE_HOME)) {
                    @Suppress("DEPRECATION")
                    startActivityForResult(rm.createRequestRoleIntent(RoleManager.ROLE_HOME), 9)
                    return
                }
            }
            startActivity(Intent(Settings.ACTION_HOME_SETTINGS))
        } catch (_: Exception) {
            try { startActivity(Intent(Settings.ACTION_SETTINGS)) } catch (_: Exception) {}
        }
    }

    private fun immersive() {
        WindowCompat.setDecorFitsSystemWindows(window, false)
        WindowInsetsControllerCompat(window, window.decorView).apply {
            hide(WindowInsetsCompat.Type.systemBars())
            systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
        }
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) immersive()
    }

    override fun onResume() {
        super.onResume()
        fullBright()
        ContextCompat.registerReceiver(
            this, volReceiver, IntentFilter("android.media.VOLUME_CHANGED_ACTION"),
            ContextCompat.RECEIVER_EXPORTED
        )
        sendVolume()
        startLocation()
        webOrNull?.onResume()
        webOrNull?.resumeTimers()
        // de volta na frente: tira os cartões de cima do Waze e a tela principal volta a desenhar
        ovl.hide(); push("bg", JSONObject().put("on", false).put("mode", ovl.mode))
        resumed = true; beatT = 0L  // dá tempo para a página voltar a mandar sinal
        main.removeCallbacks(watchdog); main.postDelayed(watchdog, 3000)
    }

    override fun onPause() {
        super.onPause()
        resumed = false; main.removeCallbacks(watchdog)
        if (ovl.mode) {
            // Waze de fundo: a página continua viva (sem 3D) calculando velocidade/limite e mandando aos cartões
            ovl.show(); push("bg", JSONObject().put("on", true).put("mode", true))
        } else {
            // Em segundo plano a tela 3D para de desenhar (economiza a central).
            webOrNull?.onPause()
            webOrNull?.pauseTimers()
        }
        try { unregisterReceiver(volReceiver) } catch (_: Exception) {}
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        // botão da casinha da central: volta para o Início da Cerato OS
        if (intent.hasCategory(Intent.CATEGORY_HOME) || intent.action == Intent.ACTION_MAIN) {
            if (diag == null) {
                val myWeb = webOrNull ?: return
                var ok = false
                myWeb.evaluateJavascript("window.ceratoHome&&ceratoHome();1") { ok = true }
                main.postDelayed({ if (!ok && webOrNull === myWeb && ready) recover("Início sem resposta") }, 4000)
            }
        }

    }

    override fun onDestroy() {
        Bus.sink = null
        ovl.hide()
        stopLocation()
        webOrNull?.destroy()
        super.onDestroy()
    }

    // ---------- Eventos para a página ----------
    fun push(type: String, data: JSONObject) {
        main.post {
            if (!pageReady) return@post
            webOrNull?.evaluateJavascript("window.ceratoNativeEvent&&ceratoNativeEvent('$type',$data)", null)
        }
    }

    fun sendVolume() {
        val o = JSONObject()
            .put("v", audio.getStreamVolume(AudioManager.STREAM_MUSIC))
            .put("max", audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC))
        push("vol", o)
    }

    // ---------- GPS ----------
    private fun askLocation() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_FINE_LOCATION)
            != PackageManager.PERMISSION_GRANTED
        ) {
            requestPermissions(
                arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION), 7
            )
        }
    }

    @Deprecated("Deprecated in Java")
    override fun onRequestPermissionsResult(code: Int, perms: Array<String>, res: IntArray) {
        super.onRequestPermissionsResult(code, perms, res)
        if (code == 7) startLocation()
    }

    fun hasLocPerm() = ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_FINE_LOCATION) ==
        PackageManager.PERMISSION_GRANTED || ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_COARSE_LOCATION) ==
        PackageManager.PERMISSION_GRANTED

    /** Melhor posição já conhecida entre todos os provedores (GPS da central, rede, fused, passivo). */
    @SuppressLint("MissingPermission")
    fun bestLastKnown(): Location? {
        if (!hasLocPerm()) return null
        val lm = getSystemService(LOCATION_SERVICE) as LocationManager
        var best: Location? = null
        for (p in try { lm.allProviders } catch (_: Exception) { emptyList<String>() }) {
            val l = try { lm.getLastKnownLocation(p) } catch (_: Exception) { null } ?: continue
            if (best == null || l.time > best.time + 60_000 || (l.time > best.time - 60_000 && l.accuracy < best.accuracy)) best = l
        }
        return best
    }

    /** Liga todos os provedores ativos. Chamado no início, ao voltar ao app e quando a página pede (sem fix). */
    @SuppressLint("MissingPermission")
    fun startLocation(force: Boolean = false) {
        if (locStarted && !force) return
        if (!hasLocPerm()) return
        val lm = getSystemService(LOCATION_SERVICE) as LocationManager
        if (force) try { lm.removeUpdates(locListener) } catch (_: Exception) {}
        var any = false
        assistGps(lm, force)
        val provs = try { lm.getProviders(true) } catch (_: Exception) { emptyList<String>() }
        for (p in provs) {
            if (p == LocationManager.PASSIVE_PROVIDER) continue
            val every = if (p == LocationManager.GPS_PROVIDER) 1000L else 3000L
            try { lm.requestLocationUpdates(p, every, 0f, locListener, Looper.getMainLooper()); any = true } catch (_: Exception) {}
        }
        // o passivo pega posições que outros apps (ex.: o GPS da própria central) já estão recebendo
        try { lm.requestLocationUpdates(LocationManager.PASSIVE_PROVIDER, 1000L, 0f, locListener, Looper.getMainLooper()); any = true } catch (_: Exception) {}
        try { if (Build.VERSION.SDK_INT >= 24) gnssCallback?.let { lm.registerGnssStatusCallback(it, main) } } catch (_: Exception) {}
        bestLastKnown()?.let { locListener.onLocationChanged(it) }
        locStarted = any
    }

    private var assistT = 0L
    /**
     * Ajuda o GPS da central a achar os satélites mais rápido (A-GPS): pede ao Android para baixar
     * pela internet (4G da central) a hora certa e a posição prevista dos satélites. O celular faz isso
     * sozinho; muitas centrais não, e por isso demoram minutos no primeiro sinal.
     */
    private fun assistGps(lm: LocationManager, force: Boolean) {
        val now = System.currentTimeMillis()
        if (!force && now - assistT < 30 * 60_000L) return
        assistT = now
        try { lm.sendExtraCommand(LocationManager.GPS_PROVIDER, "force_time_injection", null) } catch (_: Exception) {}
        for (c in listOf("force_psds_injection", "force_xtra_injection")) {
            try { lm.sendExtraCommand(LocationManager.GPS_PROVIDER, c, null) } catch (_: Exception) {}
        }
    }

    private fun stopLocation() {
        val lm = getSystemService(LOCATION_SERVICE) as LocationManager
        try {
            lm.removeUpdates(locListener)
            if (Build.VERSION.SDK_INT >= 24) gnssCallback?.let { lm.unregisterGnssStatusCallback(it) }
        } catch (_: Exception) {
        }
        locStarted = false
    }
}


/** Raiz da tela: 5 toques rápidos no canto superior esquerdo abrem o diagnóstico (saída de emergência). */
class TapRoot(ctx: Context, private val onSecret: () -> Unit) : FrameLayout(ctx) {
    private var n = 0
    private var t0 = 0L
    override fun onInterceptTouchEvent(e: android.view.MotionEvent): Boolean {
        if (e.actionMasked == android.view.MotionEvent.ACTION_DOWN) {
            val lim = 140 * resources.displayMetrics.density
            if (e.x < lim && e.y < lim) {
                val now = System.currentTimeMillis()
                if (now - t0 > 3000) { n = 0; t0 = now }
                if (++n >= 5) { n = 0; post { onSecret() } }
            }
        }
        return false
    }
}
