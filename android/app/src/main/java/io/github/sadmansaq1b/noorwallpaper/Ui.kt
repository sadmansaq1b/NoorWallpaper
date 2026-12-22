package io.github.sadmansaq1b.noorwallpaper

import android.app.Activity
import android.content.res.ColorStateList
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Outline
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.text.TextUtils
import android.util.Log
import android.util.LruCache
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.ViewOutlineProvider
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.Switch
import android.widget.TextView
import java.util.concurrent.Executors

/** Colours, type and controls shared by the app's screens. */
abstract class Ui : Activity() {
    protected val serif: Typeface by lazy { Typeface.createFromAsset(assets, "fonts/CormorantGaramond-Medium.ttf") }
    protected val sans: Typeface by lazy { Typeface.createFromAsset(assets, "fonts/Inter-Regular.ttf") }
    protected val bold: Typeface by lazy { Typeface.createFromAsset(assets, "fonts/Inter-SemiBold.ttf") }

    /** Run again by refresh(), to bring what is on the screen up to date. */
    protected val updates = ArrayList<() -> Unit>()
    protected fun live(update: () -> Unit) { updates += update }

    protected fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()
    protected fun size(w: Int, h: Int, top: Int = 0, weight: Float = 0f) =
        LinearLayout.LayoutParams(w, h, weight).apply { topMargin = dp(top) }
    protected fun wide(top: Int = 0) = size(MATCH_PARENT, WRAP_CONTENT, top)

    protected fun column() = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }

    protected fun text(s: String, size: Float, colour: Int, face: Typeface = sans) = TextView(this).apply {
        text = s
        textSize = size
        typeface = face
        setTextColor(colour)
    }

    protected fun shape(colour: Int, radius: Int = 16) = GradientDrawable().apply {
        setColor(colour)
        cornerRadius = dp(radius).toFloat()
    }

    protected fun pressable(colour: Int, radius: Int = 16) =
        RippleDrawable(ColorStateList.valueOf(RIPPLE), shape(colour, radius), shape(Color.WHITE, radius))

    protected fun round(v: View, radius: Int) {
        v.outlineProvider = object : ViewOutlineProvider() {
            override fun getOutline(view: View, outline: Outline) = outline.setRoundRect(0, 0, view.width, view.height, dp(radius).toFloat())
        }
        v.clipToOutline = true
    }

    /** One of our icons, in its own two colours or all in one. */
    protected fun icon(id: Int, colour: Int? = null) = ImageView(this).apply {
        setImageResource(id)
        if (colour != null) setColorFilter(colour)
    }

    protected fun asButton(v: View, click: () -> Unit) = v.apply {
        isClickable = true
        isFocusable = true
        accessibilityDelegate = AS_BUTTON
        setOnClickListener { click() }
    }

    /** A rounded button, with an icon before its name if there is one. */
    protected fun button(name: String, image: Int?, strong: Boolean = false, click: () -> Unit): View {
        val colour = if (strong) NIGHT else TEXT
        val b = LinearLayout(this).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(48)
            setPadding(dp(14), dp(8), dp(16), dp(8))
            background = pressable(if (strong) GOLD else CARD, 24)
            if (image != null) addView(icon(image, if (strong) NIGHT else null), size(dp(20), dp(20)).apply { marginEnd = dp(8) })
            addView(text(name, 14f, colour, bold))
        }
        return asButton(b, click)
    }

    /** An icon with its name below. */
    protected fun tile(name: String, image: Int, click: () -> Unit) = asButton(column().apply {
        gravity = Gravity.CENTER
        minimumHeight = dp(64)
        background = pressable(CARD)
        addView(icon(image), size(dp(24), dp(24)))
        addView(text(name, 12f, MUTED), size(WRAP_CONTENT, WRAP_CONTENT, 6))
    }, click)

    protected fun row(views: List<View>, gap: Int = 8) = LinearLayout(this).apply {
        views.forEachIndexed { i, v -> addView(v, LinearLayout.LayoutParams(0, MATCH_PARENT, 1f).apply { if (i > 0) marginStart = dp(gap) }) }
    }

    protected fun card(vararg rows: View) = column().apply {
        background = shape(CARD, 20)
        round(this, 20)
        for (r in rows) addView(r, wide())
    }

    protected fun section(name: String) = text(name, 13f, MUTED, bold).apply { setPadding(dp(4), 0, 0, dp(8)) }

    private fun line(name: String, about: String?) = LinearLayout(this).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = dp(56)
        setPadding(dp(18), dp(10), dp(18), dp(10))
        background = RippleDrawable(ColorStateList.valueOf(RIPPLE), null, shape(Color.WHITE, 0))
        addView(column().apply {
            addView(text(name, 15f, TEXT))
            if (about != null) addView(text(about, 12f, MUTED), wide(2))
        }, size(WRAP_CONTENT, WRAP_CONTENT))
    }

    /** A row that opens a choice. value is what is chosen now. */
    protected fun choice(name: String, value: () -> String, click: () -> Unit): View {
        val now = text("", 14f, GOLD).apply { gravity = Gravity.END; maxLines = 2; ellipsize = TextUtils.TruncateAt.END }
        live { now.text = value() }
        return asButton(line(name, null).apply { addView(now, size(0, WRAP_CONTENT, 0, 1f).apply { marginStart = dp(16) }) }, click)
    }

    protected fun switch(name: String, about: String? = null, on: () -> Boolean, click: () -> Unit): View {
        val s = Switch(this).apply {
            isClickable = false
            isFocusable = false
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        live { s.isChecked = on() }
        return line(name, about).apply {
            (getChildAt(0).layoutParams as LinearLayout.LayoutParams).apply { width = 0; weight = 1f }
            addView(s, size(WRAP_CONTENT, WRAP_CONTENT).apply { marginStart = dp(12) })
            setOnClickListener { click() }
            accessibilityDelegate = object : View.AccessibilityDelegate() {
                override fun onInitializeAccessibilityNodeInfo(host: View, info: AccessibilityNodeInfo) {
                    super.onInitializeAccessibilityNodeInfo(host, info)
                    info.className = "android.widget.Switch"
                    info.isCheckable = true
                    @Suppress("DEPRECATION")
                    info.isChecked = s.isChecked
                }
            }
        }
    }

    /** A few choices side by side. */
    protected fun segments(names: Map<String, String>, now: () -> String, choose: (String) -> Unit): View {
        val bar = LinearLayout(this).apply {
            background = shape(CARD, 22)
            setPadding(dp(4), dp(4), dp(4), dp(4))
        }
        for ((key, name) in names) {
            val v = text(name, 13f, MUTED).apply { gravity = Gravity.CENTER; minHeight = dp(40); setPadding(dp(4), 0, dp(4), 0) }
            asButton(v) { if (now() != key) choose(key) }
            bar.addView(v, size(0, WRAP_CONTENT, 0, 1f))
            live {
                val on = now() == key
                v.isSelected = on
                v.background = pressable(if (on) RAISED else CARD, 18)
                v.setTextColor(if (on) GOLD else MUTED)
                v.typeface = if (on) bold else sans
            }
        }
        return bar
    }

    /** The same, with a name in front. */
    protected fun segmentRow(name: String, names: Map<String, String>, now: () -> String, choose: (String) -> Unit) = LinearLayout(this).apply {
        gravity = Gravity.CENTER_VERTICAL
        setPadding(dp(18), dp(4), dp(8), dp(4))
        addView(text(name, 15f, TEXT), size(0, WRAP_CONTENT, 0, 3f))
        addView(segments(names, now, choose), size(0, WRAP_CONTENT, 0, 7f))
    }

    /** Show a picture once it is read. key names it, so it is read only once. */
    protected fun show(view: ImageView, key: String, read: () -> Bitmap?) {
        if (view.tag == key) return
        view.tag = key
        CACHE[key]?.let { return view.setImageBitmap(it) }
        READERS.execute {
            val b = (try { read() } catch (e: Exception) { Log.w(Engine.TAG, "can't show $key: $e"); null }) ?: return@execute
            CACHE.put(key, b)
            runOnUiThread { if (view.tag == key) view.setImageBitmap(b) }
        }
    }

    protected fun picture(radius: Int) = ImageView(this).apply {
        scaleType = ImageView.ScaleType.CENTER_CROP
        setBackgroundColor(CARD)
        round(this, radius)
    }

    protected fun ViewGroup.gap(height: Int) = addView(View(context), LinearLayout.LayoutParams(1, dp(height)))

    protected companion object {
        val NIGHT = Color.parseColor("#0A1220")
        val CARD = Color.parseColor("#141F33")
        val RAISED = Color.parseColor("#24324C")
        val RIPPLE = Color.parseColor("#33D8B670")
        val GOLD = Color.parseColor("#D8B670")
        val TEXT = Color.parseColor("#F4F0E6")
        val MUTED = Color.parseColor("#A3ABBA")
        val RED = Color.parseColor("#E9A0A0")

        val CACHE = object : LruCache<String, Bitmap>(24 * 1024 * 1024) {
            override fun sizeOf(key: String, value: Bitmap) = value.byteCount
        }
        val READERS = Executors.newFixedThreadPool(2)!!

        val AS_BUTTON = object : View.AccessibilityDelegate() {
            override fun onInitializeAccessibilityNodeInfo(host: View, info: AccessibilityNodeInfo) {
                super.onInitializeAccessibilityNodeInfo(host, info)
                info.className = "android.widget.Button"
            }
        }
    }
}
