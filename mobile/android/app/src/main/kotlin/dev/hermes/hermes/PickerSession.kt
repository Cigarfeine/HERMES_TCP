package dev.hermes.hermes

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.os.Build
import android.os.Handler
import android.os.Looper

/** Keep the established TCP connection alive only during a user-directed document choice. */
class PickerSession : Service() {
    private val timer = Handler(Looper.getMainLooper())
    override fun onBind(intent: Intent?) = null

    override fun onCreate() {
        super.onCreate()
        val channel = "hermes.attachments"
        val builder = if (Build.VERSION.SDK_INT >= 26) {
            getSystemService(NotificationManager::class.java).createNotificationChannel(
                NotificationChannel(channel, "Attachments", NotificationManager.IMPORTANCE_LOW)
            )
            Notification.Builder(this, channel)
        } else {
            Notification.Builder(this)
        }
        startForeground(17, builder.setSmallIcon(android.R.drawable.stat_sys_upload)
            .setContentTitle("Hermes")
            .setContentText("Keeping chat connected while you choose a file")
            .setOngoing(true).build())
        timer.postDelayed({ stopSelf() }, 150000)
    }
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int) = START_NOT_STICKY
    override fun onTimeout(startId: Int) { stopSelf() }
    override fun onDestroy() {
        timer.removeCallbacksAndMessages(null)
        super.onDestroy()
    }
}
