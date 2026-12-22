package io.github.sadmansaq1b.noorwallpaper

import android.content.Context
import android.util.Log
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.util.Locale

/**
 * Weather from Open-Meteo.com: free for apps without ads or payment, no key or account, and it must be
 * credited (CC BY 4.0). This is the only code that uses the internet. It sends the name being searched
 * for, or the position of the chosen city, and nothing else. The phone's own location is never read.
 */
object Weather {
    const val SITE = "https://open-meteo.com/"
    private const val TOO_OLD = 6 * 60 * 60 * 1000L

    class City(val name: String, val place: String, val lat: Double, val lon: Double)
    class Now(val celsius: Double, val code: Int, val day: Boolean, val at: Long) {
        val fresh get() = System.currentTimeMillis() - at in -60_000..TOO_OLD
    }

    fun search(name: String) = cities(get("https://geocoding-api.open-meteo.com/v1/search?count=8&language=en&name=" + URLEncoder.encode(name.trim(), "UTF-8")))

    internal fun cities(json: String): List<City> {
        val found = JSONObject(json).optJSONArray("results") ?: return emptyList()
        return List(found.length()) { found.getJSONObject(it) }.map { c ->
            val place = listOf(c.optString("name"), c.optString("admin1"), c.optString("country")).filter { it.isNotEmpty() }.distinct()
            City(c.getString("name"), place.joinToString(", "), c.getDouble("latitude"), c.getDouble("longitude"))
        }
    }

    internal fun now(json: String, at: Long): Now {
        val c = JSONObject(json).getJSONObject("current")
        return Now(c.getDouble("temperature_2m"), c.getInt("weather_code"), c.getInt("is_day") == 1, at)
    }

    /** Fetch the weather if it is on. False if it couldn't be reached: the last one stays until it is too old. */
    fun refresh(ctx: Context): Boolean {
        val look = Look(ctx)
        val city = look.city
        if (!look.showsWeather || city == null) return true
        return try {
            val at = String.format(Locale.US, "latitude=%.2f&longitude=%.2f", city.lat, city.lon)
            look.now = now(get("https://api.open-meteo.com/v1/forecast?$at&current=temperature_2m,weather_code,is_day"), System.currentTimeMillis())
            true
        } catch (e: Exception) {
            Log.w(Engine.TAG, "no weather: $e")
            false
        }
    }

    private fun get(url: String): String {
        val c = URL(url).openConnection() as HttpURLConnection
        try {
            c.connectTimeout = 10_000
            c.readTimeout = 10_000
            c.setRequestProperty("User-Agent", "Android")  // the usual one names the phone's model
            check(c.responseCode == 200) { "Open-Meteo answered ${c.responseCode}" }
            return c.inputStream.bufferedReader().use { it.readText() }
        } finally {
            c.disconnect()
        }
    }

    /** Words and icon for a WMO weather code. */
    fun sky(code: Int, day: Boolean): Pair<String, Int> = when (code) {
        0 -> "Clear" to if (day) R.drawable.wx_sun else R.drawable.wx_moon
        1 -> "Mostly clear" to if (day) R.drawable.wx_sun else R.drawable.wx_moon
        2 -> "Partly cloudy" to if (day) R.drawable.wx_cloud_sun else R.drawable.wx_cloud_moon
        3 -> "Cloudy" to R.drawable.wx_cloud
        45, 48 -> "Fog" to R.drawable.wx_fog
        in 51..57 -> "Drizzle" to R.drawable.wx_rain
        in 61..67 -> "Rain" to R.drawable.wx_rain
        in 71..77, 85, 86 -> "Snow" to R.drawable.wx_snow
        in 80..82 -> "Showers" to R.drawable.wx_rain
        in 95..99 -> "Thunderstorm" to R.drawable.wx_storm
        else -> "Weather" to R.drawable.wx_cloud
    }
}
