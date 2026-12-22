package io.github.sadmansaq1b.noorwallpaper

import android.app.Activity
import android.app.Instrumentation
import android.graphics.Bitmap
import android.os.Bundle
import android.util.Log
import org.json.JSONArray
import java.io.File
import java.time.LocalDate

/**
 * Runs on a phone or emulator, without a test framework:
 * adb shell am instrument -w io.github.sadmansaq1b.noorwallpaper.test/io.github.sadmansaq1b.noorwallpaper.SelfTest
 */
class SelfTest : Instrumentation() {
    private val report = StringBuilder()
    private var bad = 0

    override fun onCreate(args: Bundle?) { super.onCreate(args); start() }

    override fun onStart() {
        step("same picks as the computer version") { samePicks() }
        step("every text fits and has its letters") { everythingFits() }
        step("sample wallpapers") { samples() }
        finish(if (bad == 0) Activity.RESULT_OK else Activity.RESULT_CANCELED, Bundle().apply {
            putString("stream", report.toString() + if (bad == 0) "ALL GOOD\n" else "$bad FAILED\n")
        })
    }

    private fun step(name: String, run: () -> String) {
        val line = try { "ok    $name: ${run()}" } catch (e: Throwable) {
            bad++
            Log.e("Noor", name, e)
            "FAIL  $name: $e"
        }
        report.append(line).append('\n')
    }

    private fun samePicks(): String {
        val content = Content.get(targetContext)
        val cases = JSONArray(context.assets.open("golden.json").bufferedReader().use { it.readText() })
        for (i in 0 until cases.length()) {
            val c = cases.getJSONObject(i)
            val day = LocalDate.parse(c.getString("day"))
            val h = toHijri(day, c.getInt("offset"))
            val seen = c.getJSONArray("seen").let { a -> List(a.length()) { a.getString(it) } }
            val s = content.select(day, h, c.optString("mood").ifEmpty { null }, c.getInt("shuffle"), seen)
            val got = listOf("${h.year}-${h.month}-${h.day}", s.ayah.id, s.ayahReason, s.hadith.id, s.hadithReason, s.label ?: "").joinToString("|")
            check(got == c.getString("want")) { "$day ${c.optString("mood")}: got $got, want ${c.getString("want")}" }
        }
        return "${cases.length()} cases"
    }

    private fun everythingFits(): String {
        val content = Content.get(targetContext)
        val day = LocalDate.of(2026, 5, 1)
        val hijri = toHijri(day, -1)
        val longAyat = content.ayat.sortedByDescending { it.text.length + it.meaning.length }
        val longHadith = content.hadith.sortedByDescending { it.text.length }
        var worst = 0f
        // phones from 16:9 to 21:9, a small old one, and a tablet
        for ((w, h) in listOf(1080 to 2400, 1080 to 1920, 720 to 1280, 1080 to 2520, 1600 to 2560)) {
            val p = Painter(targetContext, w, h)
            fun test(a: Entry, b: Entry) {
                val fill = p.fill(day, hijri, Selection(a, b, "overwhelmed", "x", "overwhelmed", "for when you feel overwhelmed"))
                check(fill <= 1) { "${a.id} with ${b.id} at ${w}x$h fills $fill" }
                worst = maxOf(worst, fill)
            }
            content.ayat.forEach { test(it, longHadith[0]) }
            content.hadith.forEach { test(longAyat[0], it) }
        }
        val paint = android.graphics.Paint()
        fun letters(font: String, texts: List<String>) {
            paint.typeface = android.graphics.Typeface.createFromAsset(targetContext.assets, "fonts/$font")
            val lost = texts.flatMap { it.asIterable() }.toSet().filter { !it.isWhitespace() && it != 'ﷺ' && !paint.hasGlyph(it.toString()) }
            // hasGlyph also accepts the phone's own fonts, so this only finds what would be an empty box
            check(lost.isEmpty()) { "$font lacks ${lost.map { "U+%04X".format(it.code) }}" }
        }
        letters("AmiriQuran.ttf", content.ayat.map { it.text.replace('\u065E', '\u08F1') })
        letters("CormorantGaramond-Medium.ttf", content.ayat.map { it.meaning } + content.hadith.map { it.text })
        return "${content.ayat.size + content.hadith.size} texts, fullest ${(worst * 100).toInt()}%"
    }

    /** For looking at: the fullest texts, ā ī ḥ and ﷺ, and every mood. */
    private fun samples(): String {
        val out = File(targetContext.getExternalFilesDir(null), "samples").apply { deleteRecursively(); mkdirs() }
        val content = Content.get(targetContext)
        val day = LocalDate.of(2026, 12, 22)
        val hijri = toHijri(day, -1)
        val p = Painter(targetContext, 1080, 2400)
        var n = 0
        fun draw(name: String, s: Selection, photo: String, text: Boolean = true) {
            val b = p.paint(day, hijri, s, photo, text)
            File(out, "$name.jpg").outputStream().use { b.compress(Bitmap.CompressFormat.JPEG, 90, it) }
            b.recycle()
            n++
        }
        fun photos(dir: String) = targetContext.assets.list("backgrounds/$dir".trimEnd('/'))!!.filter { it.endsWith(".jpg") }.sorted()
        for (mood in MOODS.keys) {
            val files = photos(mood)
            draw(mood, content.select(day, hijri, mood, 0, emptyList()), "$mood/${files[files.size / 2]}")
        }
        val general = photos("")
        draw("home", content.select(day, hijri, null, 0, emptyList()), general[0], text = false)
        draw("none", content.select(day, hijri, null, 0, emptyList()), general[0])
        val long = Selection(content.ayat.maxBy { it.text.length + it.meaning.length }, content.hadith.maxBy { it.text.length },
            null, "general", "general", null)
        draw("longest", long, general[general.size / 2])
        val marks = Selection(content.ayat.first { a -> a.meaning.any { it in "āīūḥṣ" } },
            content.hadith.first { "ﷺ" in it.text }, null, "general", "general", null)
        draw("marks", marks, general[general.size - 1])
        return "$n in $out"
    }
}
