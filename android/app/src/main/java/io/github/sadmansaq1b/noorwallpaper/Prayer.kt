package io.github.sadmansaq1b.noorwallpaper

import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZoneOffset
import java.time.temporal.ChronoUnit
import kotlin.math.abs
import kotlin.math.acos
import kotlin.math.asin
import kotlin.math.atan
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.tan

/**
 * Prayer times, worked out on the phone from the position of the chosen city. Nothing is sent or looked up.
 * The same as prayer.py on computers: change both together. SelfTest compares them.
 */
object Prayer {
    /** The angle of the sun below the horizon at Fajr and at Isha, or minutes after Maghrib for Isha. */
    private class Method(val fajr: Double, val isha: Double, val after: Int = 0)
    private val methods = mapOf("karachi" to Method(18.0, 18.0), "mwl" to Method(18.0, 17.0), "makkah" to Method(18.5, 0.0, 90),
        "isna" to Method(15.0, 15.0), "egypt" to Method(19.5, 17.5))
    val METHODS = linkedMapOf("karachi" to "Karachi (Bangladesh, India, Pakistan)", "mwl" to "Muslim World League",
        "makkah" to "Umm al-Qura, Makkah", "isna" to "North America (ISNA)", "egypt" to "Egypt")

    private fun rad(d: Double) = Math.toRadians(d)
    private fun deg(r: Double) = Math.toDegrees(r)

    /** Declination in degrees and equation of time in hours, so many days after noon UTC on 1 January 2000. */
    private fun sun(days: Double): Pair<Double, Double> {
        val g = rad(357.529 + 0.98560028 * days)
        val q = 280.459 + 0.98564736 * days
        val long = rad(q + 1.915 * sin(g) + 0.020 * sin(2 * g))
        val tilt = rad(23.439 - 0.00000036 * days)
        val rise = deg(atan2(cos(tilt) * sin(long), cos(long))) / 15
        val late = q / 15 - rise
        return deg(asin(sin(tilt) * sin(long))) to late - 24 * floor(late / 24 + 0.5)
    }

    /** Fajr, Sunrise, Dhuhr, Asr, Maghrib and Isha of this day, to the minute. Null where the sun doesn't rise or set. */
    fun times(day: LocalDate, lat: Double, lon: Double, method: String = "karachi", hanafi: Boolean = true): Map<String, Instant>? {
        val m = methods[method] ?: methods.getValue("karachi")
        val start = ChronoUnit.DAYS.between(LocalDate.of(2000, 1, 1), day) - 0.5
        fun noon(guess: Double) = 12 - lon / 15 - sun(start + guess / 24).second
        fun at(side: Int, from: Double, angle: (Double) -> Double): Double? {
            var guess = from
            repeat(3) {
                val s = sun(start + guess / 24).first
                val c = (-sin(rad(angle(s))) - sin(rad(lat)) * sin(rad(s))) / (cos(rad(lat)) * cos(rad(s)))
                if (c !in -1.0..1.0) return null
                guess = noon(guess) + side * deg(acos(c)) / 15
            }
            return guess
        }
        val middle = noon(12 - lon / 15)
        val rise = at(-1, middle - 6) { 0.833 } ?: return null
        val fall = at(1, middle + 6) { 0.833 } ?: return null
        val shadow = if (hanafi) 2 else 1
        val asr = at(1, middle + 4) { s -> -deg(atan(1 / (shadow + tan(rad(abs(lat - s)))))) } ?: return null
        // Far north and south, twilight can last all night: then a part of the night by the angle is used
        val night = 24 - (fall - rise)
        val dawn = max(at(-1, middle - 7) { m.fajr } ?: -99.0, rise - night * m.fajr / 60)
        val dusk = if (m.after > 0) fall + (m.after + if (toHijri(day, 0).month == 9) 30 else 0) / 60.0  // two hours in Ramadan
            else min(at(1, middle + 7) { m.isha } ?: 99.0, fall + night * m.isha / 60)
        val midnight = day.atStartOfDay(ZoneOffset.UTC).toInstant()
        return linkedMapOf("Fajr" to dawn, "Sunrise" to rise, "Dhuhr" to middle, "Asr" to asr, "Maghrib" to fall, "Isha" to dusk)
            .mapValues { midnight.plusSeconds(60 * floor(it.value * 60 + 0.5).toLong()) }
    }

    /** The next of the five prayers after this moment. */
    fun next(now: Instant, lat: Double, lon: Double, method: String, hanafi: Boolean): Pair<String, Instant>? {
        val today = now.atZone(ZoneOffset.UTC).toLocalDate()
        for (n in -1L..2L) for ((name, t) in times(today.plusDays(n), lat, lon, method, hanafi).orEmpty()) {
            if (name != "Sunrise" && t > now) return name to t
        }
        return null
    }

    /** Minutes kept at both ends of a fast, for hills, tall buildings and the far side of a city. */
    private const val CARE = 3L

    /** When sehri ends and when iftar is, for the fast that is on or comes next. With a Hijri offset, only if that day is in Ramadan. */
    fun fasting(now: Instant, lat: Double, lon: Double, method: String, offset: Int?): Pair<Instant, Instant>? {
        val today = now.atZone(ZoneOffset.UTC).toLocalDate()
        for (n in -1L..2L) {
            val day = today.plusDays(n)
            val t = times(day, lat, lon, method) ?: continue
            val iftar = t.getValue("Maghrib").plusSeconds(60 * CARE)
            if (iftar > now) return if (offset == null || toHijri(day, offset).month == 9) t.getValue("Fajr").minusSeconds(60 * CARE) to iftar else null
        }
        return null
    }

    /** "dawn", "day", "dusk" or "night", and until when. Without a city it goes by the clock. */
    fun light(now: Instant, city: Weather.City?, zone: ZoneId = ZoneId.systemDefault()): Pair<String, Instant> {
        val parts = ArrayList<Pair<Instant, String>>()
        for (n in -1L..1L) {
            val day = now.atZone(zone).toLocalDate().plusDays(n)
            val t = city?.let { times(day, it.lat, it.lon) }
            if (t != null) {
                parts += t.getValue("Fajr") to "dawn"
                parts += t.getValue("Sunrise").plusSeconds(3600) to "day"
                parts += t.getValue("Maghrib").minusSeconds(3600) to "dusk"
                parts += t.getValue("Isha") to "night"
            } else for ((hour, name) in listOf(5 to "dawn", 7 to "day", 17 to "dusk", 19 to "night")) {
                parts += day.atTime(hour, 0).atZone(zone).toInstant() to name
            }
        }
        parts.sortBy { it.first }
        val i = parts.indexOfLast { it.first <= now }.coerceAtLeast(0)
        return parts[i].second to parts[min(i + 1, parts.size - 1)].first
    }

    fun ramadan(day: LocalDate, offset: Int): String {
        val h = toHijri(day, offset)
        if (h.month == 9) return "Ramadan, day ${h.day}"
        var n = 1
        while (toHijri(day.plusDays(n.toLong()), offset).month != 9) n++
        return if (n == 1) "Ramadan starts tomorrow" else "$n days to Ramadan"
    }
}
