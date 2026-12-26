package io.github.sadmansaq1b.noorwallpaper

import android.app.WallpaperManager
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Point
import android.hardware.display.DisplayManager
import android.util.Log
import android.view.Display
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.time.Instant
import java.time.LocalDate

/** Keeps the state, picks the day's texts and photo, and sets the wallpaper. As engine.py on computers. */
object Engine {
    const val TAG = "Noor"
    private const val HISTORY = 1500

    class State(private val o: JSONObject) {
        var mood by text("mood")
        var date by text("mood_date")
        var shuffle by number("shuffle")
        var photo by number("photo")
        var bg by text("bg")
        var bgFor by text("bg_for")
        var lastRendered by text("last_rendered")
        /** Added to the Umm al-Qura date. -1 matches moon sighting in Bangladesh. */
        var hijriOffset by number("hijri_offset", -1)
        /** Where the text goes: "lock" (and the photo alone on the home screen), "both", "lock_only" or "home_only". */
        private var place by text("where")
        var where: String
            get() = place ?: "lock"
            set(v) { place = v }
        /** What a day shows: "turns" (an ayah one day, a hadith the next), "ayah", "hadith" or "both". */
        private var showing by text("show")
        var show: String
            get() = showing ?: "turns"
            set(v) { showing = v }
        var long by flag("long_texts")
        /** "en" or "bn" */
        private var words by text("language")
        var language: String
            get() = if (words == "bn") "bn" else "en"
            set(v) { words = v }
        var hadithArabic by flag("hadith_arabic", true)
        /** How authentic a hadith is, below its reference. */
        var hadithGrade by flag("hadith_grade")
        /** The photo cooler at dawn, warmer at sunset and darker at night. */
        var light by flag("light_follows_day")
        /** Which photos to use: "both", "mine", "noor", "favourites" or one kind, such as "kind:sea". */
        private var source by text("photos")
        var photos: String
            get() = source ?: "both"
            set(v) { source = v }
        /** Photos with a heart, the newest last. */
        var favourites: List<String>
            get() = strings(list("favourites"))
            set(v) { put("favourites", JSONArray(v)) }
        /** Off until the first wallpaper is set, so opening the app changes nothing. */
        var daily by flag("daily")

        fun list(key: String): JSONArray = o.optJSONArray(key) ?: JSONArray()
        fun put(key: String, value: JSONArray) { o.put(key, value) }
        override fun toString(): String = o.toString()

        private fun text(key: String) = Prop({ if (o.isNull(key)) null else o.getString(key) }, { v: String? -> o.put(key, v ?: JSONObject.NULL) })
        private fun number(key: String, default: Int = 0) = Prop({ o.optInt(key, default) }, { v: Int -> o.put(key, v) })
        private fun flag(key: String, default: Boolean = false) = Prop({ o.optBoolean(key, default) }, { v: Boolean -> o.put(key, v) })
    }

    class Prop<T>(private val read: () -> T, private val write: (T) -> Unit) {
        operator fun getValue(self: Any?, p: kotlin.reflect.KProperty<*>): T = read()
        operator fun setValue(self: Any?, p: kotlin.reflect.KProperty<*>, v: T) = write(v)
    }

    private fun file(ctx: Context) = File(ctx.filesDir, "state.json")
    fun image(ctx: Context) = File(ctx.filesDir, "wallpaper.png")

    /** The saved state. On a new day the mood, shuffle and photo start afresh. */
    fun load(ctx: Context, today: LocalDate = LocalDate.now()): State {
        val st = State(try { JSONObject(file(ctx).readText()) } catch (e: Exception) { JSONObject() })
        if (st.date != today.toString()) {
            st.mood = null
            st.shuffle = 0
            st.photo = 0
            st.date = today.toString()
        }
        if (st.mood !in MOODS) st.mood = null
        return st
    }

    @Synchronized
    fun change(ctx: Context, edit: State.() -> Unit) = save(ctx, load(ctx).apply(edit))

    private fun save(ctx: Context, st: State) {
        val tmp = File(ctx.filesDir, "state.tmp")
        tmp.writeText(st.toString())
        tmp.renameTo(file(ctx))
    }

    private fun strings(a: JSONArray) = List(a.length()) { a.getString(it) }

    private fun turn(st: State) = "${st.date}|${st.mood ?: "-"}|${st.photo}"

    /** Use this photo until the day, the mood or the photo is changed. */
    fun usePhoto(st: State, name: String) {
        st.bg = name
        st.bgFor = turn(st)
    }

    internal fun choosePhoto(ctx: Context, st: State): String {
        val want = turn(st)
        st.bg?.let { if (st.bgFor == want && Photos.exists(ctx, it)) return it }
        fun forMood(all: List<String>) = all.filter { st.mood != null && Photos.moodOf(it) == st.mood }.ifEmpty { all }
        val noor = forMood(Photos.shown(ctx, "noor", emptyList()))
        val mine = Photos.forMood(ctx, st.mood)
        val files = when (st.photos) {
            "noor" -> noor
            "mine" -> mine.ifEmpty { noor }
            "both" -> noor + mine
            else -> forMood(Photos.shown(ctx, st.photos, st.favourites)).ifEmpty { noor + mine }  // favourites, or one kind
        }
        val recent = strings(st.list("recent_bg"))
        val used = recent.filter { it in files }.takeLast(files.size * 2 / 3)
        val pick = PyRandom("bg|$want").choice(files.filter { it !in used })
        st.bg = pick
        st.bgFor = want
        st.put("recent_bg", JSONArray((recent.filter { it != pick } + pick).takeLast(400)))
        return pick
    }

    fun screen(ctx: Context): Point {
        val size = Point()
        @Suppress("DEPRECATION")  // the replacement needs Android 11 and an activity
        ctx.getSystemService(DisplayManager::class.java).getDisplay(Display.DEFAULT_DISPLAY).getRealSize(size)
        return Point(minOf(size.x, size.y), maxOf(size.x, size.y))  // upright, even if the phone is held sideways
    }

    /** Draw and set today's wallpaper if anything changed, or always with force. True if it did. */
    @Synchronized
    fun apply(ctx: Context, force: Boolean = false, today: LocalDate = LocalDate.now()): Boolean {
        val wm = WallpaperManager.getInstance(ctx)
        check(wm.isWallpaperSupported && wm.isSetWallpaperAllowed) { "this phone doesn't let apps change the wallpaper" }
        val st = load(ctx, today)
        val photo = choosePhoto(ctx, st)
        val size = screen(ctx)
        val light = if (st.light) Prayer.light(Instant.now(), Look(ctx).city).first else "day"
        val key = "$today|${st.mood ?: "-"}|${st.shuffle}|$photo|${size.x}x${size.y}|${st.hijriOffset}|${st.language}|${st.hadithArabic}|${st.hadithGrade}|$light|${st.show}|${if (st.long) "long" else "short"}|${st.where}"
        if (!force && st.lastRendered == key) {
            save(ctx, st)
            return false
        }
        val start = System.currentTimeMillis()
        // with turns, a shuffle also swaps between ayah and hadith
        val what = if (st.show == "turns") (if ((today.toEpochDay() + st.shuffle) % 2 == 0L) "ayah" else "hadith") else st.show
        val picks = "$today|${st.mood ?: "-"}|${st.shuffle}|$what|${st.long}" + if (st.language == "bn") "|bn" else ""
        val history = st.list("history").let { a -> List(a.length()) { a.getJSONArray(it) } }
        val before = history.takeWhile { it.getString(0) != picks }  // so the same key gives the same texts
        val seen = before.flatMap { (1 until it.length()).map { i -> it.getString(i) } }

        val hijri = toHijri(today, st.hijriOffset)
        val content = Content.get(ctx, st.language).let { if (st.long) it else it.short }
        val sel = content.select(today, hijri, st.mood, st.shuffle, seen).only(what, st.hadithArabic, st.hadithGrade)
        val shown = sel.shown.map { it.id }
        val painter = Painter(ctx, size.x, size.y)
        val bitmap = painter.paint(today, hijri, sel, photo, light = light)

        val home = WallpaperManager.FLAG_SYSTEM
        val lock = WallpaperManager.FLAG_LOCK
        // One call for each: with both flags at once some phones only change the home screen.
        fun set(b: Bitmap, screen: Int) = check(wm.setBitmap(b, null, true, screen) != 0) { "the phone refused the wallpaper" }
        // The home screen first: on some phones setting it changes the lock screen too.
        when (st.where) {
            "both", "home_only" -> set(bitmap, home)
            "lock" -> painter.paint(today, hijri, sel, photo, text = false, light = light).let { set(it, home); it.recycle() }
        }
        if (st.where != "home_only") set(bitmap, lock)
        val tmp = File(ctx.filesDir, "wallpaper.tmp")
        tmp.outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        tmp.renameTo(image(ctx))
        bitmap.recycle()

        if (before.size == history.size) {
            val entry = JSONArray(listOf(picks) + shown)
            st.put("history", JSONArray((history + entry).takeLast(HISTORY)))
        }
        st.put("current", JSONArray(shown))
        if (st.lastRendered == null) st.daily = true
        st.lastRendered = key
        save(ctx, st)
        Log.i(TAG, "set $key $what=${sel.shown.joinToString { it.ref }} (${sel.ayahReason}, ${sel.hadithReason}) " +
            "${System.currentTimeMillis() - start} ms")
        return true
    }

    /** What is on the wallpaper now: nothing before the first one. */
    fun current(ctx: Context): List<Entry> = load(ctx).let { st ->
        strings(st.list("current")).mapNotNull { Content.get(ctx, st.language)[it] ?: Content.get(ctx)[it] }
    }

    fun shareText(texts: List<Entry>, grades: Boolean) = texts.joinToString("\n") {
        if (it.meaning.isEmpty()) (if (it.arabic.isEmpty()) "" else "${it.arabic}\n\n") + "${it.text}\n(${it.ref}${if (!grades || it.grade.isEmpty()) "" else ", ${it.grade}"})\n"
        else "${it.text}\n\n“${it.meaning}”\n(${it.ref}${if (it.by.isEmpty()) "" else ", ${it.by}"})\n"
    }

    /** The page that explains it. */
    fun url(text: Entry) = if (text.meaning.isEmpty()) hadithUrl(text) else ayahUrl(text)

    private val sunnah = mapOf(
        "Sahih al-Bukhari" to "bukhari", "Sahih Muslim" to "muslim", "Jami' at-Tirmidhi" to "tirmidhi",
        "Sunan Abi Dawud" to "abudawud", "Sunan Ibn Majah" to "ibnmajah", "Sunan an-Nasa'i" to "nasai",
    )

    private fun ayahUrl(ayah: Entry): String {
        val (s, a) = Regex("(\\d+):(\\d+)").find(ayah.page)!!.destructured
        val key = if (ayah.bangla) "bengali_rwwad" else if (ayah.by == "Saheeh International") "english_saheeh" else "english_rwwad"
        return "https://quranenc.com/${if (ayah.bangla) "bn" else "en"}/browse/$key/$s/$a"
    }

    private fun hadithUrl(hadith: Entry): String? {
        if (hadith.id.startsWith("he")) return "https://hadeethenc.com/${if (hadith.bangla) "bn" else "en"}/browse/hadith/${hadith.id.drop(2)}"
        val m = Regex("^(.+?) (\\d+)").find(hadith.page) ?: return null
        return sunnah[m.groupValues[1]]?.let { "https://sunnah.com/$it:${m.groupValues[2]}" }
    }
}
