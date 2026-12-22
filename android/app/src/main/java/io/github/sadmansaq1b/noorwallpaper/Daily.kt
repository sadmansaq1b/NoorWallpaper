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
import java.time.LocalDate
import java.time.ZoneId
import kotlin.concurrent.thread

/**
 * A new wallpaper each day, with nothing running in between.
 * An alarm just after midnight that doesn't wake the phone: it goes off when the phone is next used.
 * A check every three hours covers phones that drop alarms.
 */
object Daily {
    private const val NOW = 1
    private const val CHECK = 2

    fun schedule(ctx: Context) {
        val jobs = ctx.getSystemService(JobScheduler::class.java)
        val alarms = ctx.getSystemService(AlarmManager::class.java)
        val wake = PendingIntent.getBroadcast(ctx, 0, Intent(ctx, Wake::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        if (!Engine.load(ctx).daily) {
            jobs.cancelAll()
            alarms.cancel(wake)
            return
        }
        val midnight = LocalDate.now().plusDays(1).atStartOfDay(ZoneId.systemDefault())
        alarms.setWindow(AlarmManager.RTC, midnight.plusSeconds(20).toInstant().toEpochMilli(), 10 * 60 * 1000L, wake)
        if (jobs.getPendingJob(CHECK) == null) {
            jobs.schedule(job(ctx, CHECK).setPeriodic(3 * 60 * 60 * 1000L).setPersisted(true).build())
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
        if (!Engine.load(ctx).daily) return
        Daily.schedule(ctx)
        Daily.checkNow(ctx)
    }
}

class DailyJob : JobService() {
    override fun onStartJob(params: JobParameters): Boolean {
        thread {
            try {
                if (Engine.load(this).daily) Engine.apply(this)
                Daily.schedule(this)
            } catch (e: Throwable) {
                Log.e(Engine.TAG, "daily wallpaper failed", e)
            }
            jobFinished(params, false)
        }
        return true
    }

    override fun onStopJob(params: JobParameters) = true
}
