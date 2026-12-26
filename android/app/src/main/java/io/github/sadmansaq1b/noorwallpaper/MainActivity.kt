package io.github.sadmansaq1b.noorwallpaper

import android.app.AlertDialog
import android.app.Dialog
import android.appwidget.AppWidgetManager
import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.ComponentName
import android.content.Intent
import android.graphics.BitmapFactory
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.MediaStore
import android.text.InputType
import android.util.Log
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.WindowManager
import android.view.inputmethod.EditorInfo
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlin.concurrent.thread

/** The app's four screens: Today, Photos, Widget and Settings. */
class MainActivity : Ui() {
    private lateinit var scroll: ScrollView
    private lateinit var pill: TextView
    private val pageWidth by lazy { minOf(resources.displayMetrics.widthPixels, dp(520)) - dp(40) }

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        val root = column().apply {
            fitsSystemWindows = true
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, intArrayOf(TOP, NIGHT))
        }
        scroll = ScrollView(this).apply { id = android.R.id.list; isFillViewport = true; isVerticalScrollBarEnabled = false }
        pill = text("", 14f, TEXT).apply {
            background = shape(RAISED, 22)
            elevation = dp(6).toFloat()
            setPadding(dp(20), dp(12), dp(20), dp(12))
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        root.addView(FrameLayout(this).apply {
            addView(scroll, MATCH_PARENT, MATCH_PARENT)
            addView(pill, FrameLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT, Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL)
                .apply { setMargins(dp(20), 0, dp(20), dp(12)) })
        }, size(MATCH_PARENT, 0, 0, 1f))
        root.addView(tabs(), wide())
        setContentView(root)
        go(tab)
    }

    private val tabViews = ArrayList<Pair<ImageView, TextView>>()

    private fun tabs() = LinearLayout(this).apply {
        setPadding(dp(8), dp(4), dp(8), dp(4))
        listOf("Today" to R.drawable.ic_today, "Photos" to R.drawable.ic_photos, "Widget" to R.drawable.ic_widget,
            "Settings" to R.drawable.ic_settings).forEachIndexed { i, (name, image) ->
            val pic = icon(image)
            val word = text(name, 11f, MUTED)
            tabViews += pic to word
            addView(asButton(column().apply {
                gravity = Gravity.CENTER
                minimumHeight = dp(56)
                background = pressable(NIGHT, 18)
                addView(pic, size(dp(25), dp(25)))
                addView(word, size(WRAP_CONTENT, WRAP_CONTENT, 4))
            }) { if (tab != i) go(i) }, size(0, WRAP_CONTENT, 0, 1f))
        }
    }

    private fun go(which: Int) {
        tab = which
        tabViews.forEachIndexed { i, (pic, word) ->
            pic.alpha = if (i == which) 1f else .5f
            word.setTextColor(if (i == which) TEXT else MUTED)
            word.typeface = if (i == which) bold else sans
            (word.parent as View).isSelected = i == which
        }
        updates.clear()
        scroll.setOnScrollChangeListener(null)
        val page = column().apply { setPadding(dp(20), dp(20), dp(20), dp(72)) }
        when (which) { 0 -> today(page); 1 -> photos(page); 2 -> widget(page); else -> settings(page) }
        // a phone-width column, centred on tablets
        val frame = LinearLayout(this).apply { gravity = Gravity.CENTER_HORIZONTAL }
        frame.addView(page, LinearLayout.LayoutParams(pageWidth + dp(40), WRAP_CONTENT))
        scroll.removeAllViews()
        scroll.addView(frame)
        scroll.scrollTo(0, 0)
        refresh()
    }

    override fun onStart() {
        super.onStart()
        // Setting a wallpaper makes Android rebuild this screen (its colours may follow the wallpaper),
        // so what is going on is kept outside it.
        listener = ::refresh
        refresh()
        val look = Look(this)
        if (look.showsWeather && System.currentTimeMillis() - (look.now?.at ?: 0) > 30 * 60_000) fetchWeather()
    }

    override fun onStop() {
        listener = null
        super.onStop()
    }

    private fun refresh() {
        for (u in updates) u()
        pill.text = message
        pill.setTextColor(if (failed) RED else TEXT)
        pill.visibility = if (message.isEmpty()) View.GONE else View.VISIBLE
    }

    private fun title(page: LinearLayout, name: String, about: String) {
        page.addView(text(name, 34f, TEXT, serif))
        page.addView(text(about, 14f, MUTED).apply { setLineSpacing(0f, 1.2f) }, wide(2))
        page.gap(20)
    }

    // ── Today ──
    private fun today(page: LinearLayout) {
        val hero = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        val preview = picture(22).apply { contentDescription = "Today's wallpaper" }
        val pw = minOf(dp(140), pageWidth * 2 / 5)
        hero.addView(asButton(preview) { wholeScreen() }, size(pw, pw * 2))
        live {
            val f = Engine.image(this)
            if (f.exists()) show(preview, "today ${f.lastModified()}") { Photos.small(pw) { f.inputStream() } }
            else show(preview, "first") { Photos.small(pw) { Photos.open(this, FIRST) } }
        }
        val date = text("", 13f, MUTED).apply { setLineSpacing(0f, 1.25f) }
        live {
            val now = LocalDate.now()
            val h = toHijri(now, Engine.load(this).hijriOffset)
            date.text = "${DAY.format(now)}\n${h.day} ${HIJRI_MONTHS[h.month - 1]} ${h.year}"
        }
        hero.addView(column().apply {
            addView(text("How is your heart today?", 30f, TEXT, serif).apply { setLineSpacing(0f, .95f) })
            addView(date, wide(8))
            addView(button("Shuffle", R.drawable.ic_shuffle, strong = true) { run("Shuffling today's picks…") { shuffle += 1 } }, wide(18))
            addView(button("New photo", R.drawable.ic_photos) { run("Choosing another photo…") { photo += 1; bgFor = null } }, wide(8))
        }, size(0, WRAP_CONTENT, 0, 1f).apply { marginStart = dp(20) })
        page.addView(hero, wide())

        page.gap(22)
        for (pair in MOODS.entries.map { it.key to it.value }.chunked(2)) page.addView(row(pair.map { mood(it.first, it.second) }), wide(8))
        page.addView(mood(null, "No mood"), wide(8))
        page.gap(16)
        page.addView(row(listOf(
            tile("Copy text", R.drawable.ic_copy) { copyText() },
            tile("Save image", R.drawable.ic_save) { saveImage() },
            tile("Read more", R.drawable.ic_read) { readMore() },
        )), wide())
    }

    private fun mood(key: String?, name: String): View {
        val v = text(name, 15f, TEXT).apply { gravity = Gravity.CENTER; minHeight = dp(50); setPadding(dp(6), dp(6), dp(6), dp(6)) }
        live {
            val st = Engine.load(this)
            val on = key == st.mood && st.lastRendered != null
            v.isSelected = on
            v.background = pressable(if (on) GOLD else CARD)
            v.setTextColor(if (on) NIGHT else TEXT)
            v.typeface = if (on) bold else sans
        }
        return asButton(v) { run(if (key == null) "Setting a wallpaper…" else "Setting a wallpaper for “$name”…") { mood = key } }
    }

    private fun wholeScreen() {
        val f = Engine.image(this)
        if (!f.exists()) return say("Pick a mood first")
        val d = Dialog(this, android.R.style.Theme_Black_NoTitleBar_Fullscreen)
        d.setContentView(ImageView(this).apply {
            contentDescription = "Today's wallpaper. Tap to close."
            setImageBitmap(BitmapFactory.decodeFile(f.path))
            setOnClickListener { d.dismiss() }
        })
        d.show()
    }

    // ── Photos ──
    private fun photos(page: LinearLayout) {
        title(page, "Photos", "${Photos.noor(this).size} come with Noor. Add your own too: they stay on this phone, and your gallery isn't changed.")
        page.addView(button("Add photos", R.drawable.ic_add, strong = true) { pickPhotos() }, wide())
        page.gap(18)
        val names = linkedMapOf("both" to "All", "favourites" to "Favourites", "mine" to "My photos", "noor" to "Noor's")
        for ((k, v) in Photos.KINDS) names["kind:$k"] = v
        val bar = LinearLayout(this)
        for ((key, name) in names) {
            val chip = text(name, 13f, TEXT).apply { gravity = Gravity.CENTER; minHeight = dp(40); setPadding(dp(16), 0, dp(16), 0) }
            live {
                val on = view == key
                chip.isSelected = on
                chip.background = pressable(if (on) GOLD else CARD, 20)
                chip.setTextColor(if (on) NIGHT else TEXT)
                chip.typeface = if (on) bold else sans
            }
            bar.addView(asButton(chip) { view = key; refresh() }, size(WRAP_CONTENT, WRAP_CONTENT).apply { marginEnd = dp(8) })
        }
        page.addView(HorizontalScrollView(this).apply { isHorizontalScrollBarEnabled = false; addView(bar) }, wide())
        val use = button("Use these every day", R.drawable.ic_today) { change(redraw = true) { photos = view; bgFor = null } }
        val used = text("Your daily wallpaper comes from these", 13f, GOLD).apply { gravity = Gravity.CENTER; minHeight = dp(48) }
        page.addView(use, wide(14))
        page.addView(used, wide(14))
        val grid = column()
        page.addView(grid, wide(6))
        val hint = text("", 13f, MUTED).apply { gravity = Gravity.CENTER }
        page.addView(hint, wide(14))
        live {
            val st = Engine.load(this)
            val all = Photos.shown(this, view, st.favourites)
            use.visibility = if (st.photos != view && all.isNotEmpty()) View.VISIBLE else View.GONE
            used.visibility = if (st.photos == view) View.VISIBLE else View.GONE
            hint.text = if (all.isNotEmpty()) "Tap a photo to use it, or its heart to keep it in your favourites."
                else if (view == "favourites") "Tap the heart on a photo to keep it here."
                else if (view == "mine") "You haven't added any photos yet." else "No photos here yet."
            if (grid.tag != all) {
                grid.tag = all
                grid.removeAllViews()
                val w = (pageWidth - dp(16)) / 3
                for (three in all.chunked(3)) {
                    val line = LinearLayout(this)
                    three.forEachIndexed { i, name -> line.addView(thumb(name, w), size(w, w * 3 / 2).apply { if (i > 0) marginStart = dp(8) }) }
                    grid.addView(line, wide(8))
                }
            }
            for (i in 0 until grid.childCount) for (j in 0 until (grid.getChildAt(i) as LinearLayout).childCount) {
                val cell = (grid.getChildAt(i) as LinearLayout).getChildAt(j) as FrameLayout
                val on = cell.getChildAt(0).getTag(R.id.photo) in st.favourites
                (cell.getChildAt(cell.childCount - 1) as ImageView).apply {
                    setImageResource(if (on) R.drawable.ic_heart_full else R.drawable.ic_heart)
                    contentDescription = if (on) "Take out of favourites" else "Add to favourites"
                }
            }
            grid.post { inSight(grid) }
        }
        scroll.setOnScrollChangeListener { _, _, _, _, _ -> inSight(grid) }
    }

    /** Read the photos on the screen and the ones next to them, and let go of the rest. */
    private fun inSight(grid: LinearLayout) {
        if (!grid.isAttachedToWindow || scroll.height == 0) return
        val top = IntArray(2).also(scroll::getLocationInWindow)[1]
        val at = IntArray(2)
        for (i in 0 until grid.childCount) {
            val line = grid.getChildAt(i) as LinearLayout
            line.getLocationInWindow(at)
            val near = at[1] + line.height > top - scroll.height && at[1] < top + 2 * scroll.height
            for (j in 0 until line.childCount) {
                val pic = (line.getChildAt(j) as FrameLayout).getChildAt(0) as ImageView
                val name = pic.getTag(R.id.photo) as String
                if (near) show(pic, "thumb " + name.removePrefix("my:").let { if (Photos.isMine(name)) it.substringAfter('/') else it }) {
                    Photos.small(line.getChildAt(j).width * 2 / 3) { Photos.open(this, name) }
                } else if (pic.tag != null) {
                    pic.tag = null
                    pic.setImageDrawable(null)
                }
            }
        }
    }

    private fun thumb(name: String, w: Int): View {
        val pic = picture(16).apply { setTag(R.id.photo, name) }
        val mine = Photos.isMine(name)
        val about = Photos.noor(this)[name]
        val mood = if (mine) Photos.moodOf(name)?.let { MOODS[it] } else null
        val heart = ImageView(this).apply { setPadding(dp(8), dp(8), dp(8), dp(8)); background = shape(0x800A1220.toInt(), 20); scaleType = ImageView.ScaleType.FIT_CENTER }
        val cell = FrameLayout(this).apply {
            contentDescription = if (mine) "Your photo" + if (mood != null) ", for $mood" else "" else "Photo, ${Photos.KINDS[about?.kind].orEmpty()}"
            addView(pic, MATCH_PARENT, MATCH_PARENT)
            if (mood != null) addView(text(mood, 11f, TEXT, bold).apply {
                background = shape(0xB30A1220.toInt(), 12)
                setPadding(dp(8), dp(4), dp(8), dp(4))
            }, FrameLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT, Gravity.BOTTOM or Gravity.START).apply { setMargins(dp(6), 0, dp(6), dp(6)) })
            addView(asButton(heart) { like(name) }, FrameLayout.LayoutParams(dp(36), dp(36), Gravity.TOP or Gravity.END).apply { setMargins(0, dp(4), dp(4), 0) })
        }
        return asButton(cell) {
            val does = ArrayList<Pair<String, () -> Unit>>()
            does += "Use it now" to { run("Setting your photo…") { Engine.usePhoto(this, name) } }
            if (mine) {
                does += "Show it for…" to { chooseMood(name) }
                does += "Remove" to {
                    Photos.remove(this, name)
                    Engine.change(this) {
                        favourites = favourites - name
                        if (Photos.list(this@MainActivity).isEmpty() && photos == "mine") photos = "both"
                    }
                    say("Removed. The one in your gallery is still there.")
                }
            } else if (about != null && about.title.isNotEmpty()) {
                does += (if (about.by == "Unknown") "Where it is from" else "Photo by ${about.by}") to
                    { web("https://commons.wikimedia.org/wiki/File:" + Uri.encode(about.title)) }
            }
            AlertDialog.Builder(this).setItems(does.map { it.first }.toTypedArray()) { _, i -> does[i].second() }.show()
        }
    }

    private fun like(name: String) {
        val on = name !in Engine.load(this).favourites
        Engine.change(this) { favourites = if (on) favourites + name else favourites - name }
        say(if (on) "Added to your favourites" else "Taken out of your favourites")
    }

    private fun chooseMood(name: String) {
        val keys = listOf(null) + MOODS.keys
        choose("Show it for", listOf("Any day and mood") + MOODS.values, keys.indexOf(Photos.moodOf(name))) {
            val to = Photos.move(this, name, keys[it])
            Engine.change(this) { if (bg == name) bg = to; favourites = favourites.map { if (it == name) to else it } }
            say(if (keys[it] == null) "It can come up on any day" else "It will come up when you pick ${MOODS[keys[it]]}")
        }
    }

    private fun pickPhotos() {
        val gallery = if (Build.VERSION.SDK_INT >= 33) {
            Intent(MediaStore.ACTION_PICK_IMAGES).setType("image/*").putExtra(MediaStore.EXTRA_PICK_IMAGES_MAX, minOf(50, MediaStore.getPickImagesMaxLimit()))
        } else null
        val files = Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
        if (gallery != null) try {
            @Suppress("DEPRECATION") return startActivityForResult(gallery, PHOTOS)
        } catch (e: ActivityNotFoundException) { Log.i(Engine.TAG, "no photo picker") }
        launch(files, PHOTOS)
    }

    private fun addPhotos(from: List<Uri>) {
        if (from.isEmpty() || busy) return
        busy = true
        say(if (from.size == 1) "Adding your photo…" else "Adding ${from.size} photos…")
        val app = applicationContext
        thread {
            var added = 0
            var room = Photos.MOST - Photos.list(app).size
            var error: Throwable? = null
            for (uri in from) {
                if (room-- <= 0) { error = IllegalStateException("there is room for ${Photos.MOST} photos"); break }
                try { Photos.add(app, uri); added++ } catch (e: Throwable) { Log.e(Engine.TAG, "could not add a photo", e); error = e }
            }
            MAIN.post {
                busy = false
                val done = if (added == 1) "Added. Tap it to use it now." else "Added $added photos. Tap one to use it now."
                if (error == null) say(done)
                else say((if (added > 0) "Added $added, but not all: " else "Couldn't add it: ") + (error.message ?: error.javaClass.simpleName), bad = true)
            }
        }
    }

    // ── Widget ──
    private fun widget(page: LinearLayout) {
        title(page, "Time and prayer", "A widget for your home screen. This is how it will look.")
        val stage = FrameLayout(this).apply { round(this, 24) }
        val behind = picture(24)
        stage.addView(behind, MATCH_PARENT, MATCH_PARENT)
        val holder = FrameLayout(this)
        stage.addView(holder, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT).apply { setMargins(dp(18), dp(18), dp(18), dp(18)) })
        page.addView(stage, size(MATCH_PARENT, dp(196)))
        live {
            val photo = Engine.load(this).bg?.takeIf { Photos.exists(this, it) } ?: FIRST
            show(behind, "behind $photo") { Photos.small(pageWidth / 2) { Photos.open(this, photo) } }
            val now = "${Look(this)} ${LocalDate.now()} ${Engine.load(this).hijriOffset}"
            if (holder.tag != now) {
                holder.tag = now
                holder.removeAllViews()
                val w = (pageWidth / resources.displayMetrics.density).toInt() - 36
                holder.addView(Widget.views(this, w, 160).apply(this, holder))
            }
        }
        page.addView(button("Add to home screen", R.drawable.ic_add, strong = true) { addWidget() }, wide(14))
        page.addView(text("To take it off again, hold it on the home screen and drag it to Remove.", 12f, MUTED).apply { gravity = Gravity.CENTER }, wide(10))

        page.gap(22)
        page.addView(section("Show"))
        fun part(name: String, on: Look.() -> Boolean, flip: Look.() -> Unit) = switch(name, null, { Look(this).on() }) {
            val l = Look(this)
            if (l.on() && listOf(l.time, l.date, l.hijri, l.showsWeather, l.showsPrayer, l.fasting == "always" && l.showsFasting, l.ramadan).count { it } == 1) say("Keep at least one of these on")
            else look(flip)
        }
        page.addView(card(
            part("Time", { time }) { time = !time },
            part("Date", { date }) { date = !date },
            part("Hijri date", { hijri }) { hijri = !hijri },
            part("Weather", { showsWeather }) {
                if (weather) { weather = false; now = null }
                else if (city == null) askCity { weather = true }
                else { weather = true; fetchWeather() }
            },
            part("Next prayer", { showsPrayer }) { if (city == null) { askCity { prayer = true } } else { prayer = !prayer } },
            choice("Sehri and iftar", { FASTS[if (Look(this).showsFasting) Look(this).fasting else "off"].orEmpty() }) {
                val keys = FASTS.keys.toList()
                choose("Show sehri and iftar", FASTS.values.toList(), if (Look(this).showsFasting) keys.indexOf(Look(this).fasting) else 0) {
                    if (keys[it] != "off" && Look(this).city == null) askCity { fasting = keys[it] } else look { fasting = keys[it] }
                    if (keys[it] == "ramadan" && Look(this).run { city != null && nextFast(Engine.load(this@MainActivity).hijriOffset) == null }) say("They will show from the night before Ramadan")
                }
            },
            part("Days to Ramadan", { ramadan }) { ramadan = !ramadan },
        ))
        val more = card(
            choice("City", { Look(this).city?.name.orEmpty() }) { askCity() },
            segmentRow("Degrees", linkedMapOf("c" to "°C", "f" to "°F"), { if (Look(this).fahrenheit) "f" else "c" }) { look { fahrenheit = it == "f" } },
        )
        page.addView(more, wide(10))
        live { more.visibility = if (Look(this).run { showsWeather || showsPrayer || showsFasting }) View.VISIBLE else View.GONE }
        val prayers = card(
            segmentRow("Asr", linkedMapOf("h" to "Hanafi", "s" to "Standard"), { if (Look(this).hanafi) "h" else "s" }) { look { hanafi = it == "h" } },
            choice("Fajr and Isha", { Prayer.METHODS[Look(this).method].orEmpty().substringBefore(" (") }) {
                val keys = Prayer.METHODS.keys.toList()
                choose("Fajr and Isha as in", Prayer.METHODS.values.toList(), keys.indexOf(Look(this).method)) { look { method = keys[it] } }
            },
        )
        page.addView(prayers, wide(10))
        live { prayers.visibility = if (Look(this).run { showsPrayer || showsFasting }) View.VISIBLE else View.GONE }
        page.addView(asButton(text("Prayer times are worked out on your phone and can differ from your mosque's by a few minutes. Sehri ends 3 minutes before Fajr and iftar is 3 minutes after sunset, for safety. If they differ, follow your local timetable. The internet is only used to find your city and, with Weather on, for its weather about once an hour, from Open-Meteo.com.", 12f, MUTED)
            .apply { setLineSpacing(0f, 1.25f); setPadding(dp(4), dp(10), dp(4), dp(10)) }) { web(Weather.SITE) }, wide())

        page.gap(14)
        page.addView(section("Style"))
        page.addView(card(
            segmentRow("Back", linkedMapOf("clear" to "Clear", "glass" to "Glass", "solid" to "Solid"), { Look(this).back }) { look { back = it } },
            segmentRow("Text", linkedMapOf("cream" to "Cream", "gold" to "Gold", "white" to "White"), { Look(this).colour }) { look { colour = it } },
            segmentRow("Size", linkedMapOf("s" to "Small", "m" to "Medium", "l" to "Large"), { Look(this).size }) { look { size = it } },
        ).apply { setPadding(0, dp(6), 0, dp(6)) })
    }

    private fun look(edit: Look.() -> Unit) {
        Look(this).edit()
        Widget.update(this)
        Daily.schedule(this)
        refresh()
    }

    private fun addWidget() {
        val all = getSystemService(AppWidgetManager::class.java)
        if (all.isRequestPinAppWidgetSupported && all.requestPinAppWidget(ComponentName(this, ClockWidget::class.java), null, null)) return
        AlertDialog.Builder(this).setTitle("Add it by hand")
            .setMessage("Hold an empty place on your home screen, choose Widgets, and look for Noor al-Qalb.")
            .setPositiveButton("OK", null).show()
    }

    private fun askCity(then: Look.() -> Unit = {}) {
        val name = EditText(this).apply {
            hint = "For example Dhaka"
            isSingleLine = true
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_WORDS
            imeOptions = EditorInfo.IME_ACTION_SEARCH
        }
        val box = FrameLayout(this).apply { setPadding(dp(20), dp(8), dp(20), 0); addView(name) }
        val d = AlertDialog.Builder(this).setTitle("Which city?").setView(box)
            .setPositiveButton("Search") { _, _ -> findCity(name.text.toString(), then) }
            .setNegativeButton("Cancel", null).create()
        name.setOnEditorActionListener { _, _, _ -> d.dismiss(); findCity(name.text.toString(), then); true }
        @Suppress("DEPRECATION")
        d.window!!.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_VISIBLE or WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
        d.show()
        name.requestFocus()
    }

    private fun findCity(name: String, then: Look.() -> Unit) {
        if (name.isBlank()) return
        say("Looking for ${name.trim()}…", stay = true)
        thread {
            val found = try { Weather.search(name) } catch (e: Exception) { Log.w(Engine.TAG, "city search failed: $e"); null }
            MAIN.post {
                if (found == null) say("Couldn't reach the city search. Are you online?", bad = true)
                else if (found.isEmpty()) say("No city called ${name.trim()}. Try its English name.", bad = true)
                else {
                    say("")
                    if (!isFinishing && !isDestroyed) choose("Which one?", found.map { it.place }, -1) {
                        look { city = found[it]; then() }
                        if (Look(this).showsWeather) fetchWeather()
                    }
                }
            }
        }
    }

    private fun fetchWeather() {
        val app = applicationContext
        thread {
            val ok = Weather.refresh(app)
            Widget.update(app)
            MAIN.post { if (ok) listener?.invoke() else say("Couldn't get the weather. It will try again.", bad = true) }
        }
    }

    // ── Settings ──
    private fun settings(page: LinearLayout) {
        title(page, "Settings", "Noor al-Qalb ${packageManager.getPackageInfo(packageName, 0).versionName}")
        page.addView(section("Wallpaper"))
        page.addView(card(
            switch("New wallpaper every day", "Soon after midnight", { Engine.load(this).daily }) { change { daily = !daily } },
            choice("Each day", { SHOWS[Engine.load(this).show].orEmpty() }) {
                val keys = SHOWS.keys.toList()
                choose("Each day", SHOWS.values.toList(), keys.indexOf(Engine.load(this).show)) { change(redraw = true) { show = keys[it] } }
            },
            choice("Language", { LANGUAGES[Engine.load(this).language].orEmpty() }) {
                val keys = LANGUAGES.keys.toList()
                choose("Language of the texts", LANGUAGES.values.toList(), keys.indexOf(Engine.load(this).language)) { change(redraw = true) { language = keys[it] } }
            },
            switch("Short texts only", "Easier to read at a glance", { !Engine.load(this).long }) { change(redraw = true) { long = !long } },
            choice("Show it on", { when (Engine.load(this).where) { "both" -> "Lock and home screen"; "home_only" -> "Home screen only"; else -> "Lock screen" } }) { chooseWhere() },
            choice("Hijri date", {
                when (val o = Engine.load(this).hijriOffset) {
                    0 -> "Umm al-Qura (Saudi)"
                    else -> "${if (o > 0) "+" else "−"}${kotlin.math.abs(o)} day" + if (o == -1) " (Bangladesh)" else ""
                }
            }) { chooseHijri() },
            switch("Arabic for hadith", "When a hadith is alone", { Engine.load(this).hadithArabic }) { change(redraw = true) { hadithArabic = !hadithArabic } },
            switch("Hadith grade", "How authentic it is, such as sahih", { Engine.load(this).hadithGrade }) { change(redraw = true) { hadithGrade = !hadithGrade } },
            switch("Light follows the day", "Cool at dawn, warm at sunset, dark at night", { Engine.load(this).light }) { change(redraw = true) { light = !light } },
        ))
        page.gap(22)
        page.addView(section("About"))
        page.addView(card(
            choice("Made by", { "SiF8 Labs" }) { web("https://sif8.com") },
            choice("Source code", { "GitHub" }) { web("https://github.com/sadmansaq1b/noor-al-qalb") },
            choice("Qur'an translations", { "QuranEnc.com" }) { web("https://quranenc.com") },
            choice("Hadith", { "HadeethEnc.com" }) { web("https://hadeethenc.com") },
            choice("Weather", { "Open-Meteo.com" }) { web(Weather.SITE) },
        ))
        page.addView(text("Free and open source. No ads, no accounts, no tracking.\nAn open-source project by SiF8 Labs.\n© 2026 Sadman Saqib Sifat. GPL-3.0.", 12f, MUTED)
            .apply { gravity = Gravity.CENTER }, wide(16))
    }

    private fun chooseWhere() {
        val keys = listOf("lock", "both", "lock_only", "home_only")
        choose("Show it on", listOf("Lock screen, and the photo alone on the home screen", "Lock and home screen",
            "Lock screen only (keep my home wallpaper)", "Home screen only (keep my lock wallpaper)"),
            keys.indexOf(Engine.load(this).where)) { change(redraw = true) { where = keys[it] } }
    }

    private fun chooseHijri() {
        val offsets = listOf(-2, -1, 0, 1)
        val today = LocalDate.now()
        val names = offsets.map { o -> toHijri(today, o).let { "${it.day} ${HIJRI_MONTHS[it.month - 1]}" } + if (o == -1) "  (Bangladesh)" else if (o == 0) "  (Saudi)" else "" }
        choose("What is today's date?", names, offsets.indexOf(Engine.load(this).hijriOffset)) {
            change(redraw = true) { hijriOffset = offsets[it] }
        }
    }

    // ── actions ──
    private fun run(doing: String, edit: Engine.State.() -> Unit) {
        if (busy) return
        busy = true
        say(doing)
        val app = applicationContext
        thread {
            var error: Throwable? = null
            try {
                Engine.change(app, edit)
                Engine.apply(app, force = true)
                Daily.schedule(app)
                Widget.update(app)
            } catch (e: Throwable) {
                Log.e(Engine.TAG, "could not set the wallpaper", e)
                error = e
            }
            MAIN.post {
                busy = false
                if (error == null) say("Done. Your wallpaper is set.")
                else say("Couldn't set the wallpaper: ${error.message ?: error.javaClass.simpleName}", bad = true)
            }
        }
    }

    /** Change a setting, and redraw if there is a wallpaper to redraw. */
    private fun change(redraw: Boolean = false, edit: Engine.State.() -> Unit) {
        if (busy) return
        val started = Engine.load(this).lastRendered != null
        if (redraw && started) return run("Updating your wallpaper…", edit)
        if (!started && !redraw) return say("Pick a mood first")
        Engine.change(this, edit)
        Daily.schedule(this)
        Widget.update(this)
        if (Engine.load(this).daily) Daily.checkNow(this)
        say("")
    }

    private fun choose(title: String, names: List<String>, now: Int, done: (Int) -> Unit) {
        AlertDialog.Builder(this).setTitle(title)
            .setSingleChoiceItems(names.toTypedArray(), now) { d, i -> d.dismiss(); if (i != now) done(i) }
            .setNegativeButton("Cancel", null).show()
    }

    private fun picks() = Engine.current(this).ifEmpty { say("Pick a mood first"); null }

    private fun copyText() {
        val texts = picks() ?: return
        getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("Noor", Engine.shareText(texts, Engine.load(this).hadithGrade)))
        say("Copied")
    }

    private fun readMore() {
        val pages = (picks() ?: return).mapNotNull { t -> Engine.url(t)?.let { t.ref to it } }
        if (pages.isEmpty()) return say("There is no page about this one")
        if (pages.size == 1) return web(pages[0].second)
        AlertDialog.Builder(this).setTitle("Read with explanation")
            .setItems(pages.map { it.first }.toTypedArray()) { _, i -> web(pages[i].second) }
            .show()
    }

    private fun saveImage() {
        if (picks() == null) return
        launch(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/png")
            .putExtra(Intent.EXTRA_TITLE, "noor_${LocalDate.now()}.png"), SAVE)
    }

    private fun web(page: String) = launch(Intent(Intent.ACTION_VIEW, Uri.parse(page)), null)

    private fun launch(intent: Intent, request: Int?) = try {
        if (request == null) startActivity(intent) else @Suppress("DEPRECATION") startActivityForResult(intent, request)
    } catch (e: ActivityNotFoundException) {
        say("No app on this phone can do that", bad = true)
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(request: Int, result: Int, data: Intent?) {
        if (result != RESULT_OK || data == null) return
        if (request == PHOTOS) {
            val clip = data.clipData
            return addPhotos(if (clip != null) List(clip.itemCount) { clip.getItemAt(it).uri } else listOfNotNull(data.data))
        }
        val to = data.data ?: return
        try {
            contentResolver.openOutputStream(to)!!.use { out -> Engine.image(this).inputStream().use { it.copyTo(out) } }
            say("Image saved")
        } catch (e: Exception) {
            say("Couldn't save the image: ${e.message}", bad = true)
        }
    }

    private companion object {
        const val FIRST = "still-courtyard.jpg"  // shown before there is a wallpaper
        val TOP = 0xFF13203A.toInt()
        val DAY: DateTimeFormatter = DateTimeFormatter.ofPattern("EEEE", Locale.ENGLISH)
        val FASTS = linkedMapOf("off" to "Off", "ramadan" to "In Ramadan", "always" to "Every day")
        val SHOWS = linkedMapOf("turns" to "Ayah one day, hadith the next", "ayah" to "One ayah", "hadith" to "One hadith", "both" to "An ayah and a hadith")
        val LANGUAGES = linkedMapOf("en" to "English", "bn" to "বাংলা")
        const val SAVE = 1
        const val PHOTOS = 2
        val MAIN = Handler(Looper.getMainLooper())

        // main thread only
        var tab = 0
        var view = "both"  // which photos are listed
        var busy = false
        var message = ""
        var failed = false
        var listener: (() -> Unit)? = null
        private val hide = Runnable { message = ""; listener?.invoke() }

        /** Show a line at the bottom: for a few seconds, or while something is going on. */
        fun say(text: String, bad: Boolean = false, stay: Boolean = busy) {
            message = text
            failed = bad
            MAIN.removeCallbacks(hide)
            if (!stay) MAIN.postDelayed(hide, if (bad) 8000 else 4000)
            listener?.invoke()
        }
    }
}
