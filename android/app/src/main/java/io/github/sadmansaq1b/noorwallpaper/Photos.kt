package io.github.sadmansaq1b.noorwallpaper

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageDecoder
import android.graphics.Matrix
import android.media.ExifInterface
import android.net.Uri
import android.os.Build
import java.io.File
import java.io.InputStream
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt

/**
 * The user's own photos. The app keeps a copy no bigger than the screen needs, so it needs no
 * permission and still works if the original is moved. They are in files/photos/any, or in a folder
 * named after a mood, and are called "my:any/123.jpg". Any other name is one of the app's photos.
 */
object Photos {
    const val ANY = "any"
    const val MOST = 200
    private const val MINE = "my:"

    val KINDS = linkedMapOf("mosques" to "Mosques", "sky" to "Sky", "sea" to "Sea", "lakes" to "Lakes", "mountains" to "Mountains",
        "forest" to "Forest", "desert" to "Desert", "fields" to "Fields", "flowers" to "Flowers", "paths" to "Paths", "mist" to "Mist",
        "night" to "Night")

    /** kind, photographer and page of one of the app's photos. */
    class About(val kind: String, val by: String, val title: String)

    private var known: Map<String, About>? = null

    /** The app's own photos, such as "sad/dawn.jpg", from the list that tools/build_android_assets.py writes. */
    @Synchronized
    fun noor(ctx: Context): Map<String, About> = known ?: org.json.JSONObject(ctx.assets.open("photos.json").bufferedReader().use { it.readText() })
        .let { o -> o.keys().asSequence().sorted().associateWith { k -> o.getJSONArray(k).let { About(it.getString(0), it.getString(1), it.getString(2)) } } }
        .also { known = it }

    /** What the app lists: "both" for all of them, "mine", "noor", "favourites" or one kind, such as "kind:sea". */
    fun shown(ctx: Context, which: String, favourites: List<String>): List<String> = when {
        which == "favourites" -> favourites.reversed().filter { exists(ctx, it) }
        which == "mine" -> list(ctx)
        which == "noor" -> noor(ctx).keys.toList()
        which.startsWith("kind:") -> noor(ctx).filter { "kind:${it.value.kind}" == which }.keys.toList()
        else -> list(ctx) + noor(ctx).keys
    }

    private fun folder(ctx: Context) = File(ctx.filesDir, "photos")
    private fun file(ctx: Context, name: String) = File(folder(ctx), name.removePrefix(MINE))

    /** Newest first. */
    fun list(ctx: Context): List<String> = (listOf(ANY) + MOODS.keys)
        .flatMap { dir -> File(folder(ctx), dir).list().orEmpty().filter { it.endsWith(".jpg") }.map { "$MINE$dir/$it" } }
        .sortedByDescending { it.substringAfter('/') }

    fun isMine(name: String) = name.startsWith(MINE)

    fun moodOf(name: String) = name.removePrefix(MINE).substringBefore('/', ANY).takeIf { it != ANY }

    fun forMood(ctx: Context, mood: String?) = list(ctx).filter { moodOf(it) == null || moodOf(it) == mood }.sorted()

    fun exists(ctx: Context, name: String) = if (isMine(name)) file(ctx, name).exists() else name in noor(ctx)

    fun open(ctx: Context, name: String): InputStream =
        if (name.startsWith(MINE)) file(ctx, name).inputStream() else ctx.assets.open("backgrounds/$name")

    fun remove(ctx: Context, name: String) = file(ctx, name).delete()

    /** Show it only for this mood, or for any with null. Returns its new name. */
    fun move(ctx: Context, name: String, mood: String?): String {
        val to = "$MINE${mood ?: ANY}/${name.substringAfter('/')}"
        file(ctx, to).parentFile!!.mkdirs()
        check(file(ctx, name).renameTo(file(ctx, to))) { "the photo couldn't be moved" }
        return to
    }

    fun add(ctx: Context, from: Uri): String {
        val screen = Engine.screen(ctx)
        // big enough to cover the screen, and never more than 12 megapixels
        fun scale(w: Int, h: Int) = min(1f, min(max(screen.x / w.toFloat(), screen.y / h.toFloat()), sqrt(12e6f / w / h)))
        val photo = if (Build.VERSION.SDK_INT >= 28) {
            ImageDecoder.decodeBitmap(ImageDecoder.createSource(ctx.contentResolver, from)) { d, info, _ ->
                val s = scale(info.size.width, info.size.height)
                d.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
                d.setTargetSize(max(1, (info.size.width * s).toInt()), max(1, (info.size.height * s).toInt()))
            }
        } else old(ctx, from, ::scale)
        var id = System.currentTimeMillis()
        val dir = File(folder(ctx), ANY).apply { mkdirs() }
        while (File(dir, "$id.jpg").exists()) id++
        val tmp = File(dir, "$id.tmp")
        tmp.outputStream().use { photo.compress(Bitmap.CompressFormat.JPEG, 92, it) }
        photo.recycle()
        check(tmp.renameTo(File(dir, "$id.jpg"))) { "there is no room for it" }
        return "$MINE$ANY/$id.jpg"
    }

    /** Android 8 has no ImageDecoder, and doesn't turn photos the right way up by itself. */
    private fun old(ctx: Context, from: Uri, scale: (Int, Int) -> Float): Bitmap {
        fun input() = checkNotNull(ctx.contentResolver.openInputStream(from)) { "the photo can't be opened" }
        val degrees = try {
            when (input().use { ExifInterface(it).getAttributeInt(ExifInterface.TAG_ORIENTATION, 1) }) { 3 -> 180; 6 -> 90; 8 -> 270; else -> 0 }
        } catch (e: java.io.IOException) { 0 }
        val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        input().use { BitmapFactory.decodeStream(it, null, o) }
        check(o.outWidth > 0) { "it isn't a photo this phone can read" }
        val s = if (degrees % 180 == 0) scale(o.outWidth, o.outHeight) else scale(o.outHeight, o.outWidth)
        o.inJustDecodeBounds = false
        o.inSampleSize = max(1, Integer.highestOneBit((1 / s).toInt()))
        val b = checkNotNull(input().use { BitmapFactory.decodeStream(it, null, o) }) { "it isn't a photo this phone can read" }
        val rest = min(1f, s * o.inSampleSize)
        return Bitmap.createBitmap(b, 0, 0, b.width, b.height, Matrix().apply { setScale(rest, rest); postRotate(degrees.toFloat()) }, true)
    }

    /** A small copy for the app's own screens, at least this many pixels wide. */
    fun small(width: Int, open: () -> InputStream): Bitmap? {
        val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        open().use { BitmapFactory.decodeStream(it, null, o) }
        o.inJustDecodeBounds = false
        o.inPreferredConfig = Bitmap.Config.RGB_565
        o.inSampleSize = max(1, Integer.highestOneBit(max(1, o.outWidth / width)))
        return open().use { BitmapFactory.decodeStream(it, null, o) }
    }
}
