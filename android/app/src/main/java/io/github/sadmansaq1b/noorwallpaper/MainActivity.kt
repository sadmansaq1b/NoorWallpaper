package io.github.sadmansaq1b.noorwallpaper

import android.app.Activity
import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlin.concurrent.thread

/** The Set Mood screen. */
class MainActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var date: TextView
    private val moods = HashMap<String?, TextView>()
    private lateinit var where: TextView
    private lateinit var hijri: TextView
    private lateinit var daily: TextView

    private val serif by lazy { Typeface.createFromAsset(assets, "fonts/CormorantGaramond-Medium.ttf") }
    private val sans by lazy { Typeface.createFromAsset(assets, "fonts/Inter-Regular.ttf") }
    private val bold by lazy { Typeface.createFromAsset(assets, "fonts/Inter-SemiBold.ttf") }

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        val page = column().apply { setPadding(dp(20), dp(28), dp(20), dp(24)) }
        page.addView(text("NOOR", 13f, GOLD, bold).apply { letterSpacing = .25f })
        page.addView(text("How is your heart today?", 32f, TEXT, serif), space(top = 8))
        date = text("", 13f, MUTED, sans)
        page.addView(date, space(top = 6))

        page.addView(View(this), LinearLayout.LayoutParams(1, dp(22)))
        for (pair in MOODS.entries.chunked(2)) {
            page.addView(row(pair.map { (mood, name) -> button(name, TEXT, LINE) { pick(mood) }.also { moods[mood] = it } }))
        }
        page.addView(row(listOf(button("No mood", TEXT, LINE) { pick(null) }.also { moods[null] = it })))

        page.addView(row(listOf(button("Shuffle today's picks", GOLD, GOLD) {
            run("Shuffling today's picks…") { shuffle += 1 }
        })), space(top = 14))
        page.addView(row(listOf(
            button("New photo", MUTED, LINE, 13f) { run("Choosing another photo…") { photo += 1 } },
            button("Copy text", MUTED, LINE, 13f) { copyText() },
        )))
        page.addView(row(listOf(
            button("Save image", MUTED, LINE, 13f) { saveImage() },
            button("Read more", MUTED, LINE, 13f) { readMore() },
        )))
        status = text("", 14f, GOLD, sans)
        page.addView(status, space(top = 14))

        page.addView(View(this).apply { setBackgroundColor(LINE) }, LinearLayout.LayoutParams(MATCH_PARENT, dp(1)).apply { topMargin = dp(18) })
        daily = setting("New wallpaper every day") { change { daily = !daily } }.also { page.addView(it.first) }.second
        where = setting("Ayah and hadith on") { chooseWhere() }.also { page.addView(it.first) }.second
        hijri = setting("Hijri date") { chooseHijri() }.also { page.addView(it.first) }.second

        // a phone-width column, centred on tablets
        val frame = LinearLayout(this).apply { gravity = Gravity.CENTER_HORIZONTAL }
        val width = minOf(resources.displayMetrics.widthPixels, dp(480))
        frame.addView(page, LinearLayout.LayoutParams(width, WRAP_CONTENT))
        setContentView(ScrollView(this).apply {
            fitsSystemWindows = true
            setBackgroundColor(NIGHT)
            isFillViewport = true
            addView(frame)
        })
    }

    override fun onStart() {
        super.onStart()
        // Setting a wallpaper makes Android rebuild this screen (its colours may follow the wallpaper),
        // so what is going on is kept outside it.
        listener = ::refresh
        refresh()
    }

    override fun onStop() {
        listener = null
        super.onStop()
    }

    private fun refresh() {
        val st = Engine.load(this)
        val today = LocalDate.now()
        val h = toHijri(today, st.hijriOffset)
        date.text = "${DAY.format(today)}  ·  ${h.day} ${HIJRI_MONTHS[h.month - 1]} ${h.year}"
        for ((mood, view) in moods) {
            val on = mood == st.mood && st.lastRendered != null
            view.setTextColor(if (on) GOLD else TEXT)
            view.typeface = if (on) bold else sans
            view.background = card(if (on) GOLD else LINE)
            view.isSelected = on
        }
        status.text = message
        status.setTextColor(if (failed) RED else GOLD)
        daily.text = if (st.daily) "On" else if (st.lastRendered == null) "After your first pick" else "Off"
        where.text = when (st.where) { "both" -> "Lock and home screen"; "home_only" -> "Home screen only"; else -> "Lock screen" }
        hijri.text = when (st.hijriOffset) {
            0 -> "Umm al-Qura (Saudi)"
            else -> "${if (st.hijriOffset > 0) "+" else "−"}${kotlin.math.abs(st.hijriOffset)} day" + if (st.hijriOffset == -1) " (Bangladesh)" else ""
        }
    }

    // ── actions ──
    private fun pick(name: String?) = run(if (name == null) "Setting a wallpaper…" else "Setting a wallpaper for “${MOODS[name]}”…") { mood = name }

    private fun run(doing: String, edit: Engine.State.() -> Unit) {
        if (busy) return
        busy = true
        say(doing)
        val app = applicationContext
        thread {
            var error: Throwable? = null
            try {
                Engine.change(app, edit)
                Engine.apply(app, force = true)
                Daily.schedule(app)
            } catch (e: Throwable) {
                Log.e(Engine.TAG, "could not set the wallpaper", e)
                error = e
            }
            Handler(Looper.getMainLooper()).post {
                busy = false
                if (error == null) say("Done. Your wallpaper is set.")
                else say("Couldn't set the wallpaper: ${error.message ?: error.javaClass.simpleName}", bad = true)
            }
        }
    }

    /** Change a setting, and redraw if there is a wallpaper to redraw. */
    private fun change(redraw: Boolean = false, edit: Engine.State.() -> Unit) {
        if (busy) return
        if (redraw && Engine.load(this).lastRendered != null) return run("Updating your wallpaper…", edit)
        if (Engine.load(this).lastRendered == null && !redraw) return say("Pick a mood first")
        Engine.change(this, edit)
        Daily.schedule(this)
        if (Engine.load(this).daily) Daily.checkNow(this)
        say("")
    }

    private fun chooseWhere() {
        val keys = listOf("lock", "both", "lock_only", "home_only")
        choose("Ayah and hadith on", listOf("Lock screen, and the photo alone on the home screen", "Lock and home screen",
            "Lock screen only (keep my home wallpaper)", "Home screen only (keep my lock wallpaper)"),
            keys.indexOf(Engine.load(this).where)) { change(redraw = true) { where = keys[it] } }
    }

    private fun chooseHijri() {
        val offsets = listOf(-2, -1, 0, 1)
        val today = LocalDate.now()
        val names = offsets.map { o -> toHijri(today, o).let { "${it.day} ${HIJRI_MONTHS[it.month - 1]}" } + if (o == -1) "  (Bangladesh)" else if (o == 0) "  (Saudi)" else "" }
        choose("What is today's date?", names, offsets.indexOf(Engine.load(this).hijriOffset)) {
            change(redraw = true) { hijriOffset = offsets[it] }
        }
    }

    private fun choose(title: String, names: List<String>, now: Int, done: (Int) -> Unit) {
        AlertDialog.Builder(this).setTitle(title)
            .setSingleChoiceItems(names.toTypedArray(), now) { d, i -> d.dismiss(); if (i != now) done(i) }
            .setNegativeButton("Cancel", null).show()
    }

    private fun picks() = Engine.current(this).also { if (it == null) say("Pick a mood first") }

    private fun copyText() {
        val (ayah, hadith) = picks() ?: return
        getSystemService(ClipboardManager::class.java)
            .setPrimaryClip(ClipData.newPlainText("Ayah and hadith", Engine.shareText(ayah, hadith)))
        say("Copied the ayah and hadith")
    }

    private fun readMore() {
        val (ayah, hadith) = picks() ?: return
        val pages = listOfNotNull(ayah.ref to Engine.ayahUrl(ayah), Engine.hadithUrl(hadith)?.let { hadith.ref to it })
        AlertDialog.Builder(this).setTitle("Read with explanation")
            .setItems(pages.map { it.first }.toTypedArray()) { _, i -> launch(Intent(Intent.ACTION_VIEW, Uri.parse(pages[i].second)), null) }
            .show()
    }

    private fun saveImage() {
        if (picks() == null) return
        launch(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/png")
            .putExtra(Intent.EXTRA_TITLE, "noor_${LocalDate.now()}.png"), SAVE)
    }

    private fun launch(intent: Intent, request: Int?) = try {
        if (request == null) startActivity(intent) else @Suppress("DEPRECATION") startActivityForResult(intent, request)
    } catch (e: ActivityNotFoundException) {
        say("No app on this phone can do that", bad = true)
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(request: Int, result: Int, data: Intent?) {
        val to = data?.data
        if (request != SAVE || result != RESULT_OK || to == null) return
        try {
            contentResolver.openOutputStream(to)!!.use { out -> Engine.image(this).inputStream().use { it.copyTo(out) } }
            say("Image saved")
        } catch (e: Exception) {
            say("Couldn't save the image: ${e.message}", bad = true)
        }
    }

    // ── building blocks ──
    private fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()

    private fun column() = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }

    private fun space(top: Int) = LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(top) }

    private fun text(s: String, size: Float, colour: Int, face: Typeface) = TextView(this).apply {
        text = s
        textSize = size
        typeface = face
        gravity = Gravity.CENTER
        setTextColor(colour)
    }

    private fun card(line: Int) = RippleDrawable(ColorStateList.valueOf(RIPPLE), GradientDrawable().apply {
        setColor(CARD)
        cornerRadius = dp(6).toFloat()
        setStroke(dp(1), line)
    }, null)

    private fun button(name: String, colour: Int, line: Int, size: Float = 15f, click: () -> Unit) = text(name, size, colour, sans).apply {
        minHeight = dp(if (size < 15) 48 else 52)
        setPadding(dp(6), dp(6), dp(6), dp(6))
        background = card(line)
        isClickable = true
        isFocusable = true
        accessibilityDelegate = AS_BUTTON
        setOnClickListener { click() }
    }

    private fun row(views: List<View>) = LinearLayout(this).apply {
        for (v in views) addView(v, LinearLayout.LayoutParams(0, MATCH_PARENT, 1f).apply { setMargins(dp(4), dp(4), dp(4), dp(4)) })
    }

    private fun setting(name: String, click: () -> Unit): Pair<View, TextView> {
        val value = text("", 14f, GOLD, sans).apply { gravity = Gravity.END }
        val line = LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(52)
            setPadding(dp(4), 0, dp(4), 0)
            background = RippleDrawable(ColorStateList.valueOf(RIPPLE), null, GradientDrawable().apply { setColor(Color.WHITE) })
            accessibilityDelegate = AS_BUTTON
            addView(text(name, 14f, TEXT, sans), LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT))
            addView(value, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f).apply { marginStart = dp(12) })
            setOnClickListener { click() }
        }
        return line to value
    }

    private companion object {
        val NIGHT = Color.parseColor("#0A1730")
        val CARD = Color.parseColor("#12233F")
        val LINE = Color.parseColor("#223556")
        val RIPPLE = Color.parseColor("#33D8B670")
        val GOLD = Color.parseColor("#D8B670")
        val TEXT = Color.parseColor("#F4F0E6")
        val MUTED = Color.parseColor("#AEB4BF")
        val RED = Color.parseColor("#E08A8A")
        val DAY: DateTimeFormatter = DateTimeFormatter.ofPattern("EEEE", Locale.ENGLISH)
        const val SAVE = 1

        val AS_BUTTON = object : View.AccessibilityDelegate() {
            override fun onInitializeAccessibilityNodeInfo(host: View, info: android.view.accessibility.AccessibilityNodeInfo) {
                super.onInitializeAccessibilityNodeInfo(host, info)
                info.className = "android.widget.Button"
            }
        }

        // main thread only
        var busy = false
        var message = ""
        var failed = false
        var listener: (() -> Unit)? = null

        fun say(text: String, bad: Boolean = false) {
            message = text
            failed = bad
            listener?.invoke()
        }
    }
}
