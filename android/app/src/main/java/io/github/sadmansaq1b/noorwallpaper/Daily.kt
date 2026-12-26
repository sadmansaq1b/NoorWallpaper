package io.github.sadmansaq1b.noorwallpaper

import android.app.AlarmManager
import android.app.PendingIntent
import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.BroadcastReceiver
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.util.Log
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import kotlin.concurrent.thread

/**
 * A new wallpaper each day, with nothing running in between.
 * An alarm just after midnight, or when the next prayer, the next fast or the light on the photo changes, that doesn't wake the phone: it goes off when the phone is next used.
 * A check every three hours covers phones that drop alarms.
 */
object Daily {
    private const val NOW = 1
    private const val CHECK = 2
    const val WEATHER = 3

    fun schedule(ctx: Context) {
        val widget = Widget.active(ctx)
        val on = widget || Engine.load(ctx).daily
        every(ctx, CHECK, 3, on)
        every(ctx, WEATHER, 1, widget && Look(ctx).showsWeather)
        val alarms = ctx.getSystemService(AlarmManager::class.java)
        val wake = PendingIntent.getBroadcast(ctx, 0, Intent(ctx, Wake::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        if (!on) return alarms.cancel(wake)
        val midnight = LocalDate.now().plusDays(1).atStartOfDay(ZoneId.systemDefault())
        // sooner if the next prayer or the photo's light changes before that
        val sooner = listOfNotNull(if (widget) Look(ctx).nextPrayer()?.second else null,
            if (widget) Look(ctx).nextFast(Engine.load(ctx).hijriOffset)?.second else null,
            Engine.load(ctx).takeIf { it.daily && it.light }?.let { Prayer.light(Instant.now(), Look(ctx).city).second })
        val at = (sooner + midnight.toInstant()).min().plusSeconds(20)
        alarms.setWindow(AlarmManager.RTC, at.toEpochMilli(), 10 * 60 * 1000L, wake)
    }

    private fun every(ctx: Context, id: Int, hours: Int, on: Boolean) {
        val jobs = ctx.getSystemService(JobScheduler::class.java)
        if (!on) jobs.cancel(id)
        else if (jobs.getPendingJob(id) == null) {
            jobs.schedule(job(ctx, id).setPeriodic(hours * 60 * 60 * 1000L).setPersisted(true).build())
        }
    }

    fun checkNow(ctx: Context) {
        ctx.getSystemService(JobScheduler::class.java).schedule(job(ctx, NOW).setOverrideDeadline(0).build())
    }

    private fun job(ctx: Context, id: Int) = JobInfo.Builder(id, ComponentName(ctx, DailyJob::class.java))
}

/** After midnight, a restart, an update, or a change of the clock. */
class Wake : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        Daily.schedule(ctx)
        Widget.update(ctx)
        if (Engine.load(ctx).daily) Daily.checkNow(ctx)
    }
}

class DailyJob : JobService() {
    override fun onStartJob(params: JobParameters): Boolean {
        thread {
            try {
                if (params.jobId == Daily.WEATHER) Weather.refresh(this)
                else if (Engine.load(this).daily) Engine.apply(this)
                Widget.update(this)
                Daily.schedule(this)
            } catch (e: Throwable) {
                Log.e(Engine.TAG, "the daily check failed", e)
            }
            jobFinished(params, false)
        }
        return true
    }

    override fun onStopJob(params: JobParameters) = true
}
