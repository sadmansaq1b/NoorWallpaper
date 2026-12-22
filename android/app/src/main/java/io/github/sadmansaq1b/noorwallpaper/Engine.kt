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
        /** Which photos to use: "both", "mine" or "noor". */
        private var source by text("photos")
        var photos: String
            get() = source ?: "both"
            set(v) { source = v }
        /** Off until the first wallpaper is set, so opening the app changes nothing. */
        var daily by flag("daily")

        fun list(key: String): JSONArray = o.optJSONArray(key) ?: JSONArray()
        fun put(key: String, value: JSONArray) { o.put(key, value) }
        override fun toString(): String = o.toString()

        private fun text(key: String) = Prop({ if (o.isNull(key)) null else o.getString(key) }, { v: String? -> o.put(key, v ?: JSONObject.NULL) })
        private fun number(key: String, default: Int = 0) = Prop({ o.optInt(key, default) }, { v: Int -> o.put(key, v) })
        private fun flag(key: String) = Prop({ o.optBoolean(key) }, { v: Boolean -> o.put(key, v) })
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
        fun inFolder(dir: String) = ctx.assets.list(if (dir.isEmpty()) "backgrounds" else "backgrounds/$dir")!!
            .filter { it.endsWith(".jpg") }.sorted().map { if (dir.isEmpty()) it else "$dir/$it" }
        val want = turn(st)
        st.bg?.let { if (st.bgFor == want && Photos.exists(ctx, it)) return it }
        val noor = st.mood?.let(::inFolder)?.ifEmpty { null } ?: inFolder("")
        val mine = Photos.forMood(ctx, st.mood)
        val files = when (st.photos) { "noor" -> noor; "mine" -> mine.ifEmpty { noor }; else -> noor + mine }
        val recent = strings(st.list("recent_bg"))
        val used = recent.filter { it in files }.takeLast(files.size * 2 / 3)
        val pick = PyRandom("bg|$want").choice(files.filter { it !in used })
        st.bg = pick
        st.bgFor = want
        st.put("recent_bg", JSONArray((recent.filter { it != pick } + pick).takeLast(200)))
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
        val key = "$today|${st.mood ?: "-"}|${st.shuffle}|$photo|${size.x}x${size.y}|${st.hijriOffset}|${st.where}"
        if (!force && st.lastRendered == key) {
            save(ctx, st)
            return false
        }
        val start = System.currentTimeMillis()
        val picks = "$today|${st.mood ?: "-"}|${st.shuffle}"
        val history = st.list("history").let { a -> List(a.length()) { a.getJSONArray(it) } }
        val before = history.takeWhile { it.getString(0) != picks }  // so the same key gives the same texts
        val seen = before.flatMap { listOf(it.getString(1), it.getString(2)) }

        val hijri = toHijri(today, st.hijriOffset)
        val sel = Content.get(ctx).select(today, hijri, st.mood, st.shuffle, seen)
        val painter = Painter(ctx, size.x, size.y)
        val bitmap = painter.paint(today, hijri, sel, photo)

        val home = WallpaperManager.FLAG_SYSTEM
        val lock = WallpaperManager.FLAG_LOCK
        // One call for each: with both flags at once some phones only change the home screen.
        fun set(b: Bitmap, screen: Int) = check(wm.setBitmap(b, null, true, screen) != 0) { "the phone refused the wallpaper" }
        // The home screen first: on some phones setting it changes the lock screen too.
        when (st.where) {
            "both", "home_only" -> set(bitmap, home)
            "lock" -> painter.paint(today, hijri, sel, photo, text = false).let { set(it, home); it.recycle() }
        }
        if (st.where != "home_only") set(bitmap, lock)
        val tmp = File(ctx.filesDir, "wallpaper.tmp")
        tmp.outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        tmp.renameTo(image(ctx))
        bitmap.recycle()

        if (before.size == history.size) {
            val entry = JSONArray(listOf(picks, sel.ayah.id, sel.hadith.id))
            st.put("history", JSONArray((history + entry).takeLast(HISTORY)))
        }
        st.put("current", JSONArray(listOf(sel.ayah.id, sel.hadith.id)))
        if (st.lastRendered == null) st.daily = true
        st.lastRendered = key
        save(ctx, st)
        Log.i(TAG, "set $key ayah=${sel.ayah.ref} (${sel.ayahReason}) hadith=${sel.hadith.ref} (${sel.hadithReason}) " +
            "${System.currentTimeMillis() - start} ms")
        return true
    }

    /** The ayah and hadith on the wallpaper now, or null before the first one. */
    fun current(ctx: Context): Pair<Entry, Entry>? {
        val ids = strings(load(ctx).list("current"))
        val content = Content.get(ctx)
        return if (ids.size == 2) (content[ids[0]] ?: return null) to (content[ids[1]] ?: return null) else null
    }

    fun shareText(ayah: Entry, hadith: Entry): String {
        val by = if (ayah.by.isEmpty()) "" else ", ${ayah.by}"
        return "${ayah.text}\n\n“${ayah.meaning}”\n(${ayah.ref}$by)\n\n${hadith.text}\n(${hadith.ref})\n"
    }

    private val sunnah = mapOf(
        "Sahih al-Bukhari" to "bukhari", "Sahih Muslim" to "muslim", "Jami' at-Tirmidhi" to "tirmidhi",
        "Sunan Abi Dawud" to "abudawud", "Sunan Ibn Majah" to "ibnmajah", "Sunan an-Nasa'i" to "nasai",
    )

    fun ayahUrl(ayah: Entry): String {
        val (s, a) = Regex("(\\d+):(\\d+)").find(ayah.ref)!!.destructured
        val key = if (ayah.by == "Saheeh International") "english_saheeh" else "english_rwwad"
        return "https://quranenc.com/en/browse/$key/$s/$a"
    }

    fun hadithUrl(hadith: Entry): String? {
        if (hadith.id.startsWith("he")) return "https://hadeethenc.com/en/browse/hadith/${hadith.id.drop(2)}"
        val m = Regex("^(.+?) (\\d+)").find(hadith.ref) ?: return null
        return sunnah[m.groupValues[1]]?.let { "https://sunnah.com/$it:${m.groupValues[2]}" }
    }
}
