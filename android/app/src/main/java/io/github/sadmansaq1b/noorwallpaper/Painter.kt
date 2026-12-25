package io.github.sadmansaq1b.noorwallpaper

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorMatrix
import android.graphics.ColorMatrixColorFilter
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import java.text.Normalizer
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin

/** Draws the wallpaper: photo, shade and text, laid out for a tall screen. */
class Painter(private val ctx: Context, private val w: Int, private val h: Int) {

    /**
     * How a photo is softened for a mood, as FINISH in wallpaper_core.py.
     * tint is a colour the light leans towards, and tintBy how far (0-1). shade is 0-255.
     */
    private class Finish(val glow: Float, val contrast: Float, val colour: Float, val tint: Int, val tintBy: Float, val shade: Int)

    private val finishes = mapOf(
        "anxious" to Finish(.55f, .88f, 1.30f, Color.rgb(255, 226, 208), .10f, 8),
        "sad" to Finish(.45f, .92f, 1.20f, Color.rgb(255, 220, 182), .13f, 10),
        "lonely" to Finish(.35f, .94f, 1.20f, Color.rgb(255, 212, 168), .10f, 8),
        "overwhelmed" to Finish(.55f, .86f, 1.20f, Color.rgb(248, 236, 226), .08f, 10),
        "angry" to Finish(.30f, .90f, 1.10f, Color.rgb(200, 228, 230), .12f, 20),
        "grateful" to Finish(.22f, .96f, 1.05f, Color.rgb(255, 226, 190), .06f, 30),
        "hopeful" to Finish(.22f, .98f, 1.05f, Color.rgb(255, 220, 176), .06f, 30),
    )
    private val plain = Finish(0f, 1f, 1f, 0, 0f, 50)

    /** As LIGHT in wallpaper_core.py. By day a photo stays as it is. */
    private val lights = mapOf(
        "dawn" to Finish(0f, .97f, .95f, Color.rgb(186, 202, 238), .10f, 10),
        "dusk" to Finish(0f, 1f, 1.08f, Color.rgb(255, 196, 142), .12f, 8),
        "night" to Finish(0f, .95f, .85f, Color.rgb(146, 168, 222), .14f, 60),
    )

    private val gold = Color.rgb(222, 190, 130)
    private val white = Color.rgb(244, 240, 230)
    private val soft = Color.rgb(214, 208, 196)
    private val muted = Color.rgb(200, 195, 184)

    // The text stays between the lock screen's clock and its buttons.
    private val top = h * TOP
    private val bottom = h * BOTTOM
    private val column = min(w * .84f, h * .62f)  // the second one is for tablets and open foldables

    /** Without text it is the same photo, unshaded, for behind the icons of the home screen. */
    fun paint(day: LocalDate, hijri: Hijri, sel: Selection, photo: String, text: Boolean = true, light: String = "day"): Bitmap {
        val out = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(out)
        drawPhoto(c, photo, finishes[sel.mood] ?: plain, lights[light])
        if (text) {
            val l = fit(day, hijri, sel)
            val y = top + (bottom - top - l.total) / 2
            shade(c, out, y / h, (y + l.total) / h)
            drawText(c, l, y)
        }
        return out
    }

    // ── photo ──
    private fun drawPhoto(c: Canvas, photo: String, f: Finish, light: Finish?) {
        val src = Photos.open(ctx, photo).use { BitmapFactory.decodeStream(it) }
        val s = max(w / src.width.toFloat(), h / src.height.toFloat())
        val box = RectF((w - src.width * s) / 2, (h - src.height * s) / 2, (w + src.width * s) / 2, (h + src.height * s) / 2)

        // a small copy, for the glow and for measuring how bright the photo is
        val sw = max(1, w / 16)
        val sh = max(1, h / 16)
        val small = Bitmap.createBitmap(sw, sh, Bitmap.Config.ARGB_8888)
        val half = Bitmap.createScaledBitmap(src, max(1, src.width / 4), max(1, src.height / 4), true)
        Canvas(small).drawBitmap(half, null, RectF(box.left / 16, box.top / 16, box.right / 16, box.bottom / 16), SMOOTH)
        val px = IntArray(sw * sh)
        small.getPixels(px, 0, sw, 0, 0, sw, sh)

        val mean = px.sumOf { luma(it).toDouble() }.toFloat() / px.size
        val look = look(f, mean).apply { if (light != null) postConcat(look(light, mean * (1 - f.shade / 255f))) }
        val paint = Paint(SMOOTH).apply { colorFilter = ColorMatrixColorFilter(look) }
        c.drawBitmap(src, null, box, paint)
        src.recycle()
        if (f.glow > 0) {
            blur(px, sw, sh, max(1, sh / 60))
            small.setPixels(px, 0, sw, 0, 0, sw, sh)
            paint.alpha = (f.glow * 255).toInt()
            c.drawBitmap(small, null, RectF(0f, 0f, w.toFloat(), h.toFloat()), paint)
        }
    }

    /**
     * One even shade behind the text, fading out above and below it. Bright photos get as
     * much as they need, dark ones still get COLUMN_MIN_SHADE.
     */
    private fun shade(c: Canvas, out: Bitmap, from: Float, to: Float) {
        val check = Bitmap.createScaledBitmap(out, 40, 80, true)
        val seen = IntArray(40 * 80)
        check.getPixels(seen, 0, 40, 0, 0, 40, 80)
        val levels = seen.copyOfRange((80 * from).toInt() * 40, (80 * to).toInt() * 40).map { luma(it) }.sorted()
        val bright = levels[(levels.size * .9).toInt()]
        val alpha = max(COLUMN_MIN_SHADE, 255 * (1 - COLUMN_MAX / max(bright, 1f)))
        fun ease(t: Float) = t.coerceIn(0f, 1f).let { x -> x * x * (3 - 2 * x) }
        val stops = FloatArray(41) { it / 40f }
        val shades = IntArray(41) {
            val above = ease((stops[it] - from + .30f) / .30f)
            val below = 1 - .6f * ease((stops[it] - to) / .25f)
            Color.argb((alpha * above * below).toInt(), 0, 0, 0)
        }
        c.drawRect(0f, 0f, w.toFloat(), h.toFloat(), Paint().apply {
            isDither = true
            shader = LinearGradient(0f, 0f, 0f, h.toFloat(), shades, stops, Shader.TileMode.CLAMP)
        })
    }

    private fun luma(p: Int) = .299f * Color.red(p) + .587f * Color.green(p) + .114f * Color.blue(p)

    private fun look(f: Finish, mean: Float): ColorMatrix {
        val m = ColorMatrix()
        fun scale(r: Float, g: Float, b: Float, addR: Float, addG: Float, addB: Float) = m.postConcat(ColorMatrix(floatArrayOf(
            r, 0f, 0f, 0f, addR, 0f, g, 0f, 0f, addG, 0f, 0f, b, 0f, addB, 0f, 0f, 0f, 1f, 0f)))
        val lift = mean * (1 - f.contrast)
        scale(f.contrast, f.contrast, f.contrast, lift, lift, lift)
        m.postConcat(ColorMatrix().apply { setSaturation(f.colour) })
        if (f.tintBy > 0) {
            val r = Color.red(f.tint).toFloat()
            val g = Color.green(f.tint).toFloat()
            val b = Color.blue(f.tint).toFloat()
            val a = min(1f, f.tintBy * 4)
            scale(1 - a + a * r / 255, 1 - a + a * g / 255, 1 - a + a * b / 255, 0f, 0f, 0f)
            val k = f.tintBy * .35f
            scale(1 - k, 1 - k, 1 - k, r * k, g * k, b * k)
        }
        val s = 1 - f.shade / 255f
        scale(s, s, s, 0f, 0f, 0f)
        return m
    }

    /** Three box blurs in each direction look like a Gaussian one. */
    private fun blur(px: IntArray, w: Int, h: Int, r: Int) {
        val line = IntArray(max(w, h))
        fun run(start: Int, step: Int, n: Int) {
            for (i in 0 until n) line[i] = px[start + i * step]
            for (i in 0 until n) {
                var red = 0; var green = 0; var blue = 0
                for (k in -r..r) {
                    val p = line[(i + k).coerceIn(0, n - 1)]
                    red += p shr 16 and 255; green += p shr 8 and 255; blue += p and 255
                }
                val d = 2 * r + 1
                px[start + i * step] = Color.rgb(red / d, green / d, blue / d)
            }
        }
        repeat(3) {
            for (y in 0 until h) run(y * w, 1, w)
            for (x in 0 until w) run(x, w, h)
        }
    }

    // ── text ──
    private fun font(name: String) = fonts.getOrPut(name) { Typeface.createFromAsset(ctx.assets, "fonts/$name") }

    private inner class Style(name: String, size: Float, colour: Int, val lineHeight: Float, tracking: Float = 0f) {
        val paint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.SUBPIXEL_TEXT_FLAG).apply {
            typeface = font(name)
            textSize = size
            color = colour
            letterSpacing = tracking
        }
        val height get() = paint.textSize * lineHeight
    }

    private inner class Layout(day: LocalDate, hijri: Hijri, sel: Selection, scale: Float) {
        val u = min(w / 1080f, h / 2000f) * scale
        val gap = 30 * u
        val alone = sel.what != "both"  // one text gets bigger letters
        val bn = sel.words
        // Bangla letters are larger than Latin ones at the same size, need more room between lines, and are never spaced out
        private fun small(bold: Boolean, size: Float, colour: Int, line: Float, tracking: Float) =
            if (bn == null) Style(if (bold) "Inter-SemiBold.ttf" else "Inter-Regular.ttf", size, colour, line, tracking)
            else Style("TiroBangla-Regular.ttf", size * 1.2f, colour, line)
        private fun read(name: String, size: Float, colour: Int, line: Float) =
            if (bn == null) Style(name, size, colour, line) else Style("TiroBangla-Regular.ttf", size * .8f, colour, line + .36f)
        private val arabicText = if (sel.what == "hadith" && sel.hadithArabic) sel.hadith.arabic else ""
        val label = small(true, 28 * u, gold, 1.8f, .15f)
        val date = small(false, 26 * u, muted, 1.6f, .10f)
        // The translation is what most people read, so it is the largest and brightest. The Arabic stays above it, smaller.
        val arabic = Style("AmiriQuran.ttf", (if (alone) 54 else 46) * u, soft, 2.05f).apply { paint.textLocale = Locale.forLanguageTag("ar") }
        val meaning = read("CormorantGaramond-Medium.ttf", (if (alone) 74 else 52) * u, white, 1.24f)
        val hadith = read("CormorantGaramond-Medium.ttf", (if (alone) 74 else 50) * u, white, 1.24f)
        val ref = small(false, 25 * u, muted, 1.5f, .06f)
        val grade = small(false, 25 * u, gold, 1.5f, .06f)
        val hadithArabic = Style("Amiri-Regular.ttf", 46 * u, soft, 1.7f).apply { paint.textLocale = Locale.forLanguageTag("ar") }
        val sign = Style("Amiri-Regular.ttf", (if (alone) 74 else 50) * u, gold, 1f)

        val head = if (bn != null) "${bn.list("days", day.dayOfWeek.value - 1)}  ·  ${Bangla.digits(hijri.day)} ${bn.list("hijri", hijri.month - 1)} ${Bangla.digits(hijri.year)}"
            else "${DAY.format(day)}  ·  ${hijri.day} ${HIJRI_MONTHS[hijri.month - 1]} ${hijri.year}".uppercase(Locale.ENGLISH)
        // the occasion or mood goes on its own line: a phone is too narrow for both
        // and one text alone stays clean: only an occasion is named, as the mood is known
        val occasion = sel.label?.takeIf { if (bn == null) !it.startsWith("for when") else sel.mood == null || it != bn.name("labels", sel.mood) }
        private val date2 = if (bn == null) DATE.format(day) else "${Bangla.digits(day.dayOfMonth)} ${bn.list("months", day.monthValue - 1)} ${Bangla.digits(day.year)}"
        val under = (if (alone) listOfNotNull(occasion) else listOfNotNull(date2, sel.label)).map { it.uppercase(Locale.ENGLISH) }
        // U+065E in the source is an open dammatan, which Amiri Quran has at U+08F1. Display only.
        val ayah = wrap(sel.ayah.text.replace('\u065E', '\u08F1'), arabic)
        val english = wrap("“" + marks(sel.ayah.meaning) + "”", meaning)
        val words = wrap(marks(sel.hadith.text).let { if (alone && it.first() !in "'\"“‘") "“$it”" else it }, hadith)
        val ayahRef = wrap(marks(sel.ayah.ref).uppercase(Locale.ENGLISH), ref)
        val hadithRef = wrap(marks(sel.hadith.ref).uppercase(Locale.ENGLISH), ref)
        val gradeLines = if (!sel.hadithGrade || sel.hadith.grade.isEmpty()) emptyList() else wrap(sel.hadith.grade.uppercase(Locale.ENGLISH), grade)
        val arabicLines = if (arabicText.isEmpty()) emptyList() else wrap(arabicText, hadithArabic)
        val hadithHead = if (bn != null) bn.hadith + (if (sel.mood != null && sel.hadithReason == sel.mood) "  ·  ${bn.name("labels", sel.mood)}" else "")
            else "HADITH" + if (sel.mood != null && sel.hadithReason == sel.mood) "  ·  ${sel.mood.uppercase(Locale.ENGLISH)}" else ""

        val top = label.height + under.size * date.height
        val ayahPart = ayah.size * arabic.height + gap * 1.1f + english.size * meaning.height + gap * .6f + ayahRef.size * ref.height
        val hadithPart = (if (arabicLines.isEmpty()) 0f else arabicLines.size * hadithArabic.height + gap) + gradeLines.size * grade.height + words.size * hadith.height + gap * .6f + hadithRef.size * ref.height
        val total = top + when (sel.what) {
            "ayah" -> gap * 1.4f + ayahPart
            "hadith" -> gap * 2.2f + hadithPart
            else -> gap * 1.4f + ayahPart + gap * 1.2f + 14 * u + gap + label.height + hadithPart
        }
        val what = sel.what

        /** As few lines as possible, and those about equally long, so that no word is left alone at the end. */
        private fun wrap(text: String, s: Style): List<String> {
            val lines = wrap(text, s, column)
            var narrow = lines
            for (part in 19 downTo 11) narrow = wrap(text, s, column * part / 20).takeIf { it.size == lines.size } ?: break
            return narrow
        }

        private fun wrap(text: String, s: Style, column: Float): List<String> {
            val lines = ArrayList<String>()
            var cur = ""
            for (word in text.split(' ', '\n').filter { it.isNotEmpty() }) {
                val next = if (cur.isEmpty()) word else "$cur $word"
                if (cur.isEmpty() || width(next, s) <= column) cur = next
                else { lines += cur; cur = word }
            }
            return lines + cur
        }

        /** ﷺ isn't in the Latin fonts: it is drawn with Amiri. */
        fun width(line: String, s: Style) = line.split(SALAH).let { parts ->
            parts.sumOf { s.paint.measureText(it).toDouble() }.toFloat() + (parts.size - 1) * sign.paint.measureText(SALAH)
        }

        fun draw(c: Canvas, line: String, s: Style, y: Float) {
            val base = y + s.height / 2 - (s.paint.ascent() + s.paint.descent()) / 2
            var x = (w - width(line, s)) / 2
            line.split(SALAH).forEachIndexed { i, part ->
                if (i > 0) {
                    c.drawText(SALAH, x, base, sign.paint)
                    x += sign.paint.measureText(SALAH)
                }
                c.drawText(part, x, base, s.paint)
                x += s.paint.measureText(part)
            }
        }
    }

    private fun fit(day: LocalDate, hijri: Hijri, sel: Selection): Layout {
        for (scale in SCALES) Layout(day, hijri, sel, scale).let { if (it.total <= bottom - top) return it }
        return Layout(day, hijri, sel, SCALES.last())
    }

    /** Height of the text as a share of the room it has. For SelfTest: above 1 is a bug. */
    fun fill(day: LocalDate, hijri: Hijri, sel: Selection) = fit(day, hijri, sel).total / (bottom - top)

    private fun drawText(c: Canvas, l: Layout, from: Float) {
        var y = from
        fun lines(all: List<String>, s: Style) = all.forEach { l.draw(c, it, s, y); y += s.height }

        lines(listOf(l.head), l.label)
        lines(l.under, l.date)
        if (l.what != "hadith") {
            y += l.gap * 1.4f
            lines(l.ayah, l.arabic)
            y += l.gap * 1.1f
            lines(l.english, l.meaning)
            y += l.gap * .6f
            lines(l.ayahRef, l.ref)
        }
        if (l.what == "both") {
            y += l.gap * 1.2f
            ornament(c, w / 2f, y + 7 * l.u, column * .5f, 9 * l.u)
            y += 14 * l.u + l.gap
            lines(listOf(l.hadithHead), l.label)
        }
        if (l.what != "ayah") {
            if (l.what == "hadith") y += l.gap * 2.2f
            if (l.arabicLines.isNotEmpty()) {
                lines(l.arabicLines, l.hadithArabic)
                y += l.gap
            }
            lines(l.words, l.hadith)
            y += l.gap * .6f
            lines(l.hadithRef, l.ref)
            lines(l.gradeLines, l.grade)
        }
    }

    private fun ornament(c: Canvas, x: Float, y: Float, width: Float, s: Float) {
        val p = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = gold; alpha = 110; strokeWidth = max(1f, s / 6); style = Paint.Style.STROKE }
        c.drawLine(x - width / 2, y, x - s * 1.8f, y, p)
        c.drawLine(x + s * 1.8f, y, x + width / 2, y, p)
        p.alpha = 220
        for (turn in listOf(0, 45)) {
            val path = Path()
            for (k in 0..3) {
                val a = Math.toRadians(turn + 45.0 + 90 * k)
                val px = x + s * cos(a).toFloat()
                val py = y + s * sin(a).toFloat()
                if (k == 0) path.moveTo(px, py) else path.lineTo(px, py)
            }
            path.close()
            c.drawPath(path, p)
        }
    }

    companion object {
        const val TOP = .30f
        const val BOTTOM = .89f
        private const val COLUMN_MAX = 62f  // the shade covers most of a phone, so it is lighter than on a computer
        private const val COLUMN_MIN_SHADE = 100f
        private const val SALAH = "ﷺ"
        private val SCALES = floatArrayOf(1f, .92f, .85f, .78f, .72f, .66f, .6f, .54f)
        private val SMOOTH = Paint(Paint.FILTER_BITMAP_FLAG or Paint.DITHER_FLAG)
        private val DAY = DateTimeFormatter.ofPattern("EEEE", Locale.ENGLISH)
        private val DATE = DateTimeFormatter.ofPattern("d MMMM yyyy", Locale.ENGLISH)
        private val fonts = java.util.concurrent.ConcurrentHashMap<String, Typeface>()

        /** The Latin fonts have ā ī ū ḥ only as a letter and a separate mark. */
        private fun marks(s: String): String = if (s.any { it in '\u0980'..'\u09FF' }) s else Normalizer.normalize(s, Normalizer.Form.NFD)
    }
}
