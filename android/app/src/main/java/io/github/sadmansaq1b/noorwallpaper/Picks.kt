package io.github.sadmansaq1b.noorwallpaper

import android.content.Context
import org.json.JSONObject
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.chrono.HijrahDate
import java.time.temporal.ChronoField

/**
 * Which ayah and hadith to show. The same rules as select() in wallpaper_core.py: change both together.
 * SelfTest compares the two over a few thousand days and moods.
 */
class Entry(val id: String, val text: String, val meaning: String, val ref: String, val by: String, val tags: List<String>,
            /** A hadith in Arabic and how authentic it is, where the source gives them. */
            val arabic: String = "", val grade: String = "",
            /** The reference in English, for finding its page. */
            val page: String = ref, val bangla: Boolean = false) {
    /** Letters without the marks above and below them. */
    val letters = text.count { Character.getType(it) != Character.NON_SPACING_MARK.toInt() }
    /** How long it is to read: 1 is the longest that still looks good alone on a phone. */
    val length = if (meaning.isEmpty()) read(text) else maxOf(letters / 80f, read(meaning))

    /** Bangla vowel signs take little or no room of their own. */
    private fun read(s: String) = if (!bangla) s.length / 110f else s.count {
        Character.getType(it) != Character.NON_SPACING_MARK.toInt() && Character.getType(it) != Character.COMBINING_SPACING_MARK.toInt() } / 90f
}

/** Days, months, occasions, surahs and books in Bangla: words_bn.json, shared with the computer version. */
class Bangla(private val o: JSONObject) {
    fun list(key: String, i: Int): String = o.getJSONArray(key).getString(i)
    fun name(key: String, of: String): String = o.getJSONObject(key).getString(of)
    val hadith: String = o.getString("hadith")

    fun surah(ref: String): String {
        val (s, a) = Regex("([0-9]+):([0-9–]+)").find(ref)!!.destructured
        return "${o.getString("surah")} ${list("surahs", s.toInt() - 1)} ${digits("$s:$a")}"
    }

    fun books(ref: String): String {
        val (books, number) = ref.split("  ·  ")
        return books.split("; ").joinToString("; ") { name("books", it) } + "  ·  " + number
    }

    companion object {
        fun digits(s: Any) = s.toString().map { if (it in '0'..'9') '০' + (it - '0') else it }.joinToString("")
    }
}

class Hijri(val year: Int, val month: Int, val day: Int)

class Selection(
    val ayah: Entry, val hadith: Entry, val mood: String?,
    val ayahReason: String, val hadithReason: String, val label: String?,
    /** What to show of the two: "ayah", "hadith" or "both". */
    val what: String = "both",
    /** Null for English. */
    val words: Bangla? = null,
    /** The Arabic above a hadith that is alone. */
    val hadithArabic: Boolean = true,
    val hadithGrade: Boolean = false,
) {
    fun only(what: String, arabic: Boolean = true, grade: Boolean = false) = Selection(ayah, hadith, mood, ayahReason, hadithReason, label, what, words, arabic, grade)
    val shown get() = listOfNotNull(ayah.takeIf { what != "hadith" }, hadith.takeIf { what != "ayah" })
}

val MOODS = linkedMapOf(
    "anxious" to "Anxious", "sad" to "Sad", "angry" to "Angry", "lonely" to "Lonely",
    "unmotivated" to "Unmotivated", "overwhelmed" to "Overwhelmed", "rizq" to "Worried about rizq",
    "grateful" to "Grateful", "hopeful" to "Hopeful", "driven" to "Driven",
)

val HIJRI_MONTHS = listOf(
    "Muharram", "Safar", "Rabi' al-Awwal", "Rabi' al-Akhir", "Jumada al-Ula", "Jumada al-Akhirah",
    "Rajab", "Sha'ban", "Ramadan", "Shawwal", "Dhul Qa'dah", "Dhul Hijjah",
)

/** In order of priority. */
private val OCCASIONS = linkedMapOf(
    "eid_fitr" to "Eid al-Fitr · Eid Mubarak",
    "eid_adha" to "Eid al-Adha · Eid Mubarak",
    "arafah" to "Day of Arafah",
    "last_ten" to "The last ten nights",
    "ramadan" to "Ramadan",
    "dhul_hijjah_10" to "The ten days of Dhul Hijjah",
    "ashura" to "Ashura",
    "friday" to "Jumu'ah · read Surah al-Kahf",
    "ayyam_bid" to "Ayyam al-Bid · the white days",
    "mon_thu" to "A sunnah fasting day",
    "shawwal" to "Shawwal · the six fasts",
    "muharram" to "Muharram · the month of Allah",
    "rajab" to "Rajab · a sacred month",
    "shaban" to "Sha'ban",
    "sacred_month" to "A sacred month",
)

/** Whole-month labels and the like: they never override a mood. */
private val WEAK = setOf("sacred_month", "muharram", "rajab", "shaban", "shawwal", "mon_thu")

fun toHijri(day: LocalDate, offset: Int): Hijri {
    val h = HijrahDate.from(day.plusDays(offset.toLong()))
    return Hijri(h.get(ChronoField.YEAR), h.get(ChronoField.MONTH_OF_YEAR), h.get(ChronoField.DAY_OF_MONTH))
}

fun occasionsFor(day: LocalDate, hijri: Hijri): List<String> {
    val m = hijri.month
    val d = hijri.day
    val occ = HashSet<String>()
    if (m == 10 && d <= 3) occ += "eid_fitr"
    if (m == 12 && d in 10..13) occ += "eid_adha"
    if (m == 12 && d == 9) occ += "arafah"
    if (m == 9) occ += "ramadan"
    if (m == 9 && d >= 21) occ += "last_ten"
    if (m == 12 && d <= 8) occ += "dhul_hijjah_10"
    if (m == 1 && d in 9..10) occ += "ashura"
    if (day.dayOfWeek == DayOfWeek.FRIDAY) occ += "friday"
    val eid = "eid_fitr" in occ || "eid_adha" in occ
    // no white-days label on 13 Dhul Hijjah (a day of Tashriq, fasting not allowed)
    if (d in 13..15 && m != 9 && !(m == 12 && d == 13)) occ += "ayyam_bid"
    if ((day.dayOfWeek == DayOfWeek.MONDAY || day.dayOfWeek == DayOfWeek.THURSDAY) && m != 9 && !eid) occ += "mon_thu"
    if (m == 10 && d > 3) occ += "shawwal"
    if (m == 1) occ += "muharram"
    if (m == 7) occ += "rajab"
    if (m == 8) occ += "shaban"
    if (m == 11 || m == 12 || m == 1 || m == 7) occ += "sacred_month"
    return OCCASIONS.keys.filter { it in occ }
}

class Content(val ayat: List<Entry>, val hadith: List<Entry>, private val words: Bangla? = null) {
    private val byId = (ayat + hadith).associateBy { it.id }

    operator fun get(id: String): Entry? = byId[id]

    /** Only the short texts, whole as they are. A mood with few of them also gets its next shortest.
     *  Shorter than on a computer, as a phone is narrow. */
    val short: Content by lazy {
        fun few(all: List<Entry>): List<Entry> {
            val keep = all.filter { it.length <= .75f }.toHashSet()
            for (mood in MOODS.keys) keep += all.filter { mood in it.tags }.sortedBy { it.length }.take(8).filter { it.length <= 1.5f }
            return all.filter { it in keep }
        }
        Content(few(ayat), few(hadith), words)
    }

    fun select(day: LocalDate, hijri: Hijri, mood: String?, shuffle: Int, seen: List<String>): Selection {
        val occ = occasionsFor(day, hijri)
        val strong = occ.filter { it !in WEAK }
        val base = "$day|$shuffle"
        // Occasions with only a few texts rest for about a month once shown.
        val resting = seen.takeLast(60).toSet()
        val moods = listOfNotNull(mood)

        fun first(items: List<Entry>, kind: String, tags: List<String>): Pair<Entry, String> {
            for (t in tags) {
                val pool = items.filter { t in it.tags && !(t in occ && it.id in resting) }
                if (pool.isNotEmpty()) return pick(pool, "$base|$kind|$t", seen) to t
            }
            error("no text for $tags")
        }

        // ayah: strong occasion > mood > weak occasion > general
        val (ayah, why) = first(ayat, "a", strong + moods + occ.filter { it !in strong } + "general")
        // hadith: mood > another strong occasion > the ayah's occasion > weak occasion > general
        val (had, hadWhy) = first(hadith, "h", moods + strong.filter { it != why } +
            listOf(why).filter { it in occ } + occ.filter { it !in strong && it != why } + "general")

        val shown = strong.ifEmpty { if (mood != null) emptyList() else occ }
        val label = when {
            words != null -> (shown.firstOrNull() ?: mood)?.let { words.name("labels", it) }
            shown.isNotEmpty() -> OCCASIONS[shown[0]]
            mood == "rizq" -> "for when you worry about rizq"
            mood != null -> "for when you feel $mood"
            else -> null
        }
        return Selection(ayah, had, mood, why, hadWhy, label, words = words)
    }

    /** Prefers what hasn't been seen, then the half shown longest ago. */
    private fun pick(pool: List<Entry>, seed: String, seen: List<String>): Entry {
        val last = HashMap<String, Int>()
        seen.forEachIndexed { n, id -> last[id] = n }
        val fresh = pool.filter { it.id !in last }
            .ifEmpty { pool.sortedBy { last[it.id] }.take(maxOf(1, pool.size / 2)) }
        return PyRandom(seed).choice(fresh)
    }

    companion object {
        private val loaded = HashMap<String, Content>()

        /** All texts, or in Bangla ("bn") only those with a published translation that needs no editing. */
        fun get(ctx: Context, language: String = "en"): Content = synchronized(loaded) {
            loaded.getOrPut(language) { if (language == "bn") bangla(ctx, get(ctx)) else load(ctx) }
        }

        private fun json(ctx: Context, name: String) = JSONObject(ctx.assets.open(name).bufferedReader().use { it.readText() })

        private fun bangla(ctx: Context, english: Content): Content {
            val words = Bangla(json(ctx, "words_bn.json"))
            val texts = json(ctx, "bangla.json")
            val ayat = texts.getJSONObject("ayat")
            val hadith = texts.getJSONObject("hadith")
            return Content(english.ayat.filter { ayat.has(it.id) }.map {
                Entry(it.id, it.text, ayat.getString(it.id), words.surah(it.ref), "Rowwad Translation Center", it.tags, page = it.ref, bangla = true)
            }, english.hadith.filter { hadith.has(it.id) }.map {
                val o = hadith.getJSONObject(it.id)
                Entry(it.id, o.getString("text"), "", words.books(it.ref), "", it.tags, it.arabic, o.getString("grade"), it.ref, true)
            }, words)
        }

        private fun load(ctx: Context): Content {
            val files = listOf("content.json", "library.json").map { json(ctx, it) }
            fun all(kind: String, text: String) = files.flatMap { f ->
                val list = f.getJSONArray(kind)
                List(list.length()) { i ->
                    val o = list.getJSONObject(i)
                    val tags = o.getJSONArray("tags")
                    Entry(o.getString("id"), o.getString(text), o.optString("meaning"), o.getString("ref"),
                        o.optString("by"), List(tags.length()) { tags.getString(it) }, o.optString("ar"), o.optString("grade"))
                }
            }
            return Content(all("ayat", "arabic"), all("hadith", "text"))
        }
    }
}
