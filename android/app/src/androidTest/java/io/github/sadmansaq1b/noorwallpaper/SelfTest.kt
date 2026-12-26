package io.github.sadmansaq1b.noorwallpaper

import android.app.Activity
import android.app.Instrumentation
import android.graphics.Bitmap
import android.os.Bundle
import android.util.Log
import org.json.JSONArray
import org.json.JSONObject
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
        step("same prayer times as the computer version") { prayers() }
        step("your own photos") { ownPhotos() }
        step("weather") { weather() }
        step("the widget fits") { widget() }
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
        var n = 0
        // one case a line: all of them at once are too much for a phone's memory
        context.assets.open("golden.jsonl").bufferedReader().forEachLine { line ->
            val c = JSONObject(line)
            n++
            val day = LocalDate.parse(c.getString("day"))
            val h = toHijri(day, c.getInt("offset"))
            val seen = c.getJSONArray("seen").let { a -> List(a.length()) { a.getString(it) } }
            val s = Content.get(targetContext, c.getString("language")).select(day, h, c.optString("mood").ifEmpty { null }, c.getInt("shuffle"), seen)
            val got = listOf("${h.year}-${h.month}-${h.day}", s.ayah.id, s.ayahReason, s.hadith.id, s.hadithReason, s.label ?: "").joinToString("|")
            check(got == c.getString("want")) { "$day ${c.optString("mood")}: got $got, want ${c.getString("want")}" }
        }
        check(n > 4000) { "only $n cases" }
        return "$n cases"
    }

    private fun prayers(): String {
        val cases = JSONArray(context.assets.open("prayers.json").bufferedReader().use { it.readText() })
        for (i in 0 until cases.length()) {
            val c = cases.getJSONObject(i)
            val day = LocalDate.parse(c.getString("day"))
            val city = Weather.City("", "", c.getDouble("lat"), c.getDouble("lon"))
            val now = java.time.Instant.parse(c.getString("now"))
            val method = c.getString("method")
            val hanafi = c.getBoolean("hanafi")
            val got = listOf(Prayer.times(day, city.lat, city.lon, method, hanafi)?.values?.joinToString(",") ?: "none",
                Prayer.next(now, city.lat, city.lon, method, hanafi)?.let { "${it.first} ${it.second}" } ?: "none",
                Prayer.fasting(now, city.lat, city.lon, method, null)?.let { "${it.first} ${it.second}" } ?: "none",
                Prayer.fasting(now, city.lat, city.lon, method, -1)?.let { "${it.first} ${it.second}" } ?: "none",
                Prayer.light(now, city, java.time.ZoneOffset.UTC).let { "${it.first} ${it.second}" },
                Prayer.light(now, null, java.time.ZoneOffset.UTC).let { "${it.first} ${it.second}" },
                Prayer.ramadan(day, -1)).joinToString("|")
            check(got == c.getString("want")) { "$c: got $got" }
        }
        return "${cases.length()} cases"
    }

    private fun everythingFits(): String = listOf("en", "bn").joinToString("; ") { "$it: ${everythingFits(it)}" }

    private fun everythingFits(language: String): String {
        val content = Content.get(targetContext, language)
        val words = if (language == "bn") content.select(LocalDate.of(2026, 5, 1), toHijri(LocalDate.of(2026, 5, 1), -1), null, 0, emptyList()).words!! else null
        val day = LocalDate.of(2026, 5, 1)
        val hijri = toHijri(day, -1)
        val longAyat = content.ayat.sortedByDescending { it.text.length + it.meaning.length }
        val longHadith = content.hadith.sortedByDescending { it.text.length }
        var worst = 0f
        // phones from 16:9 to 21:9, a small old one, and a tablet
        for ((w, h) in listOf(1080 to 2400, 1080 to 1920, 720 to 1280, 1080 to 2520, 1600 to 2560)) {
            val p = Painter(targetContext, w, h)
            fun test(a: Entry, b: Entry) {
                val fill = p.fill(day, hijri, Selection(a, b, "overwhelmed", "x", "overwhelmed", "for when you feel overwhelmed", words = words, hadithGrade = true))
                check(fill <= 1) { "${a.id} with ${b.id} at ${w}x$h fills $fill" }
                worst = maxOf(worst, fill)
            }
            content.ayat.forEach { test(it, longHadith[0]) }
            content.hadith.forEach { test(longAyat[0], it) }
            for ((a, b) in longAyat.take(80).zip(content.hadith.sortedByDescending { it.text.length + it.arabic.length }.take(80))) for (what in listOf("ayah", "hadith")) {
                val fill = p.fill(day, hijri, Selection(a, b, null, "x", "x", "Jumu'ah · read Surah al-Kahf", what, words, hadithGrade = true))
                check(fill <= 1) { "$what alone, ${a.id} or ${b.id}, at ${w}x$h fills $fill" }
            }
        }
        for (mood in MOODS.keys) for (kind in listOf(content.short.ayat, content.short.hadith)) {
            val n = kind.count { mood in it.tags }
            check(n >= if (language == "bn") 5 else 8) { "only $n short texts for $mood" }
        }
        val paint = android.graphics.Paint()
        fun letters(font: String, texts: List<String>) {
            paint.typeface = android.graphics.Typeface.createFromAsset(targetContext.assets, "fonts/$font")
            val lost = texts.flatMap { it.asIterable() }.toSet().filter { !it.isWhitespace() && Character.getType(it) != Character.FORMAT.toInt() && it != 'ﷺ' && !paint.hasGlyph(it.toString()) }
            // Joining marks (FORMAT) are invisible. hasGlyph also accepts the phone's own fonts, so this only finds what would be an empty box
            check(lost.isEmpty()) { "$font lacks ${lost.map { "U+%04X".format(it.code) }}" }
        }
        letters("AmiriQuran.ttf", content.ayat.map { it.text.replace('\u065E', '\u08F1') })
        letters("Amiri-Regular.ttf", content.hadith.map { it.arabic })
        letters(if (language == "bn") "TiroBangla-Regular.ttf" else "CormorantGaramond-Medium.ttf", content.ayat.map { it.meaning } + content.hadith.map { it.text })
        return "${content.ayat.size + content.hadith.size} texts, fullest ${(worst * 100).toInt()}%"
    }

    private fun ownPhotos(): String {
        val ctx = targetContext
        check(Photos.list(ctx).isEmpty()) { "there are photos already" }
        // a sideways photo from a camera: red on the left, and a note that says to turn it right
        val file = File(ctx.cacheDir, "camera.jpg")
        val b = Bitmap.createBitmap(4000, 3000, Bitmap.Config.ARGB_8888)
        android.graphics.Canvas(b).apply {
            drawColor(android.graphics.Color.BLUE)
            drawRect(0f, 0f, 2000f, 3000f, android.graphics.Paint().apply { color = android.graphics.Color.RED })
        }
        file.outputStream().use { b.compress(Bitmap.CompressFormat.JPEG, 90, it) }
        android.media.ExifInterface(file.path).apply { setAttribute(android.media.ExifInterface.TAG_ORIENTATION, "6"); saveAttributes() }
        val names = ArrayList<String>()
        try {
            repeat(2) { names += Photos.add(ctx, android.net.Uri.fromFile(file)) }
            val got = Photos.open(ctx, names[0]).use { android.graphics.BitmapFactory.decodeStream(it) }
            val screen = Engine.screen(ctx)
            check(got.width < got.height) { "it lies on its side: ${got.width}x${got.height}" }
            check(got.width >= screen.x - 1 && got.height >= screen.y - 1) { "too small: ${got.width}x${got.height}" }
            val top = got.getPixel(got.width / 2, got.height / 10)
            check(android.graphics.Color.red(top) > 200 && android.graphics.Color.blue(top) < 60) { "it is upside down" }

            fun pick(photos: String, mood: String?, day: Int, edit: Engine.State.() -> Unit = {}) = Engine.choosePhoto(ctx,
                Engine.State(org.json.JSONObject()).apply { this.photos = photos; this.mood = mood; date = "2026-05-%02d".format(day); edit() })
            val days = 1..28
            check(days.all { pick("mine", null, it) in names }) { "only mine" }
            check(days.none { pick("noor", null, it) in names }) { "only Noor's" }
            check(days.map { pick("both", null, it) in names }.toSet().size == 2 || days.none { pick("both", null, it) in names }) { "both" }
            names[1] = Photos.move(ctx, names[1], "sad")
            check(Photos.moodOf(names[1]) == "sad" && Photos.exists(ctx, names[1]))
            check(days.all { pick("mine", null, it) == names[0] }) { "a photo for sad days came up without a mood" }
            check(days.map { pick("mine", "sad", it) }.toSet() == names.toSet()) { "sad" }
            check(pick("noor", "angry", 1) { Engine.usePhoto(this, names[1]) } == names[1]) { "use it now" }
            check("angry/" in pick("noor", "angry", 1))
            // Noor's photos: a kind and a file for each, and favourites
            val noor = Photos.noor(ctx)
            check(noor.size >= 150 && noor.keys.all { n -> Photos.open(ctx, n).use { it.read() } > 0 }) { "${noor.size} photos" }
            check(noor.values.all { it.kind in Photos.KINDS }) { "kinds" }
            for (kind in Photos.KINDS.keys) check(noor[pick("kind:$kind", null, 3)]!!.kind == kind) { kind }
            val liked = listOf(noor.keys.first(), names[0])
            check(days.map { pick("favourites", null, it) { favourites = liked } }.toSet() == liked.toSet()) { "favourites" }
            check(pick("favourites", null, 3).isNotEmpty()) { "no favourites yet" }
            Painter(ctx, 1080, 2400).paint(LocalDate.of(2026, 5, 1), toHijri(LocalDate.of(2026, 5, 1), -1),
                Content.get(ctx).select(LocalDate.of(2026, 5, 1), toHijri(LocalDate.of(2026, 5, 1), -1), null, 0, emptyList()), names[0]).recycle()
            check(!runCatching { Photos.add(ctx, android.net.Uri.fromFile(File(ctx.filesDir, "nothing.jpg"))) }.isSuccess)
            names.forEach { Photos.remove(ctx, it) }
            check(days.none { pick("mine", null, it) in names }) { "a removed photo came up" }
            return "${got.width}x${got.height}"
        } finally {
            File(ctx.filesDir, "photos").deleteRecursively()
            file.delete()
        }
    }

    private fun weather(): String {
        val now = Weather.now("""{"current":{"time":"2026-12-22T13:30","temperature_2m":-3.4,"weather_code":80,"is_day":0}}""", System.currentTimeMillis())
        check(now.celsius == -3.4 && now.code == 80 && !now.day && now.fresh)
        check(!Weather.Now(1.0, 0, true, System.currentTimeMillis() - 7 * 3_600_000).fresh)
        val c = Weather.cities("""{"results":[{"name":"Dhaka","latitude":23.7104,"longitude":90.40744,"country":"Bangladesh","admin1":"Dhaka Division"},{"name":"X","latitude":1,"longitude":2}]}""")
        check(c.map { it.place } == listOf("Dhaka, Dhaka Division, Bangladesh", "X")) { c.map { it.place } }
        check(Weather.cities("{}").isEmpty())
        val codes = listOf(0, 1, 2, 3, 45, 48, 51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 71, 73, 75, 77, 80, 81, 82, 85, 86, 95, 96, 99)
        for (code in codes) check(Weather.sky(code, true).first != "Weather") { "code $code" }
        return "${codes.size} kinds"
    }

    /** Every size and mix of parts, in small and large places: nothing may stick out. */
    private fun widget(): String {
        val ctx = targetContext
        val look = Look(ctx)
        val d = ctx.resources.displayMetrics.density
        var n = 0
        try {
            look.city = Weather.City("Thiruvananthapuram", "", 1.0, 2.0)
            look.now = Weather.Now(-23.0, 99, true, System.currentTimeMillis())
            for (size in listOf("s", "m", "l")) for (parts in 1..127) for ((w, h) in listOf(320 to 180, 250 to 110, 160 to 160, 110 to 50)) {
                look.size = size
                look.time = parts and 1 > 0; look.date = parts and 2 > 0; look.hijri = parts and 4 > 0; look.weather = parts and 8 > 0
                look.prayer = parts and 16 > 0; look.ramadan = parts and 32 > 0; look.fasting = if (parts and 64 > 0) "always" else "off"
                var wrong = ""
                runOnMainSync {
                    val v = Widget.views(ctx, w, h).apply(ctx, android.widget.FrameLayout(ctx)) as android.view.ViewGroup
                    fun exact(dp: Int) = android.view.View.MeasureSpec.makeMeasureSpec((dp * d).toInt(), android.view.View.MeasureSpec.EXACTLY)
                    v.measure(exact(w), exact(h))
                    v.layout(0, 0, v.measuredWidth, v.measuredHeight)
                    val shown = (0 until v.childCount).map { v.getChildAt(it) }.filter { it.visibility == android.view.View.VISIBLE }
                    for (c in shown) if (c.top < 0 || c.bottom > v.height || c.left < 0 || c.right > v.width || c.height == 0) {
                        wrong = "$size $parts in ${w}x$h: ${c.left},${c.top},${c.right},${c.bottom} of ${v.width}x${v.height}"
                    }
                    if (shown.isEmpty()) wrong = "$size $parts is empty"
                }
                check(wrong.isEmpty()) { wrong }
                n++
            }
        } finally {
            ctx.getSharedPreferences("widget", 0).edit().clear().commit()
        }
        return "$n ways"
    }

    /** For looking at: the fullest texts, ā ī ḥ and ﷺ, and every mood. */
    private fun samples(): String {
        val out = File(targetContext.getExternalFilesDir(null), "samples").apply { deleteRecursively(); mkdirs() }
        val content = Content.get(targetContext)
        val day = LocalDate.of(2026, 12, 22)
        val hijri = toHijri(day, -1)
        val p = Painter(targetContext, 1080, 2400)
        var n = 0
        val short = content.short
        fun draw(name: String, s: Selection, photo: String, text: Boolean = true, light: String = "day") {
            val b = p.paint(day, hijri, s, photo, text, light)
            File(out, "$name.jpg").outputStream().use { b.compress(Bitmap.CompressFormat.JPEG, 90, it) }
            b.recycle()
            n++
        }
        fun photos(dir: String) = Photos.noor(targetContext).keys.filter { it.substringBeforeLast('/', "") == dir }.map { it.substringAfterLast('/') }
        for (mood in MOODS.keys) {
            val files = photos(mood)
            draw(mood, short.select(day, hijri, mood, 0, emptyList()).only(if (n % 2 == 0) "ayah" else "hadith"), "$mood/${files[files.size / 2]}")
        }
        for (own in listOf("still-courtyard", "dawn-sea", "night-of-stars", "rizq/after-rain-terraces", "grateful/white-blossom",
            "lonely/lit-windows", "angry/forest-pool", "sad/last-light")) {
            draw("own-${own.substringAfter('/')}", short.select(day, hijri, own.substringBefore('/', "").ifEmpty { null }, 0, emptyList()).only("ayah"), "$own.jpg")
        }
        val general = photos("")
        val bangla = Content.get(targetContext, "bn")
        draw("bangla-ayah", bangla.short.select(day, hijri, null, 0, emptyList()).only("ayah"), general[2])
        draw("bangla-hadith-night", bangla.short.select(day, hijri, "sad", 0, emptyList()).only("hadith"), general[3], light = "night")
        draw("bangla-both-dusk", bangla.select(day, hijri, "hopeful", 0, emptyList()), general[4], light = "dusk")
        draw("home", content.select(day, hijri, null, 0, emptyList()), general[0], text = false)
        draw("longest-alone", Selection(short.ayat.maxBy { it.length }, short.hadith[0], null, "x", "x", "Jumu'ah · read Surah al-Kahf", "ayah"), general[1])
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
