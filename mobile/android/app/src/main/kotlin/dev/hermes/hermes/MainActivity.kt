package dev.hermes.hermes

import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.OpenableColumns
import android.provider.Settings
import androidx.core.content.FileProvider
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

import com.journeyapps.barcodescanner.CaptureActivity
import com.journeyapps.barcodescanner.ScanOptions

class QrActivity : CaptureActivity()

class MainActivity : FlutterActivity() {
    private var scanResult: MethodChannel.Result? = null
    private var pending: MethodChannel.Result? = null
    private var payload: ByteArray? = null

    override fun configureFlutterEngine(engine: FlutterEngine) {
        super.configureFlutterEngine(engine)
        MethodChannel(engine.dartExecutor.binaryMessenger, "hermes/qr").setMethodCallHandler { call, result ->
            when {
                call.method != "scan" -> result.notImplemented()
                scanResult != null -> result.error("busy", "Scanner is already open.", null)
                else -> {
                    scanResult = result
                    try {
                        val options = ScanOptions()
                            .setCaptureActivity(QrActivity::class.java)
                            .setDesiredBarcodeFormats(ScanOptions.QR_CODE)
                            .setBeepEnabled(false)
                            .setOrientationLocked(false)
                            .setPrompt("Hermes  ·  Scan the laptop QR code")
                        startActivityForResult(options.createScanIntent(this), 885)
                    } catch (e: Exception) {
                        scanResult = null
                        result.error("camera", "Camera unavailable. Enter the laptop address.", null)
                    }
                }
            }
        }
        MethodChannel(engine.dartExecutor.binaryMessenger, "hermes/files").setMethodCallHandler { call, result ->
            if (pending != null) {
                result.error("busy", "Finish the open file dialog first.", null)
                return@setMethodCallHandler
            }
            val save = call.method == "save"
            val intent = Intent(if (save) Intent.ACTION_CREATE_DOCUMENT else Intent.ACTION_OPEN_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.type = if (save) "application/octet-stream" else "*/*"
            intent.putExtra(Intent.EXTRA_LOCAL_ONLY, true)
            if (save) {
                payload = call.argument<ByteArray>("bytes")
                intent.putExtra(Intent.EXTRA_TITLE, call.argument<String>("name"))
            }
            pending = result
            try {
                startService(Intent(this, PickerSession::class.java))
                startActivityForResult(intent, 884)
            } catch (e: Exception) {
                stopService(Intent(this, PickerSession::class.java))
                pending = null
                payload = null
                result.error("picker", "No document picker available.", null)
            }
        }
        MethodChannel(engine.dartExecutor.binaryMessenger, "hermes/update").setMethodCallHandler { call, result ->
            when (call.method) {
                "version" -> {
                    try {
                        val pkg = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                            packageManager.getPackageInfo(packageName, PackageManager.PackageInfoFlags.of(0))
                        } else {
                            @Suppress("DEPRECATION")
                            packageManager.getPackageInfo(packageName, 0)
                        }
                        val code = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                            pkg.longVersionCode.toInt()
                        } else {
                            @Suppress("DEPRECATION")
                            pkg.versionCode
                        }
                        result.success(mapOf("versionCode" to code, "versionName" to (pkg.versionName ?: "")))
                    } catch (e: Exception) {
                        result.error("version", e.message ?: "Unable to read version", null)
                    }
                }
                "install" -> {
                    val url = call.argument<String>("url") ?: ""
                    val expectedSha = (call.argument<String>("sha256") ?: "").lowercase()
                    if (!isAllowedUpdateUrl(url) || !Regex("^[0-9a-f]{64}$").matches(expectedSha)) {
                        result.error("invalid", "Invalid update metadata.", null)
                        return@setMethodCallHandler
                    }
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !packageManager.canRequestPackageInstalls()) {
                        try {
                            val permIntent = Intent(
                                Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                                Uri.parse("package:$packageName")
                            )
                            startActivity(permIntent)
                        } catch (_: Exception) {
                        }
                        result.success("permission_needed")
                        return@setMethodCallHandler
                    }
                    Thread {
                        val updatesDir = File(cacheDir, "updates")
                        val outFile = File(updatesDir, "Hermes.apk")
                        try {
                            updatesDir.mkdirs()
                            val conn = (URL(url).openConnection() as HttpURLConnection).apply {
                                connectTimeout = 8000
                                readTimeout = 60000
                                instanceFollowRedirects = false
                            }
                            try {
                                if (conn.responseCode != HttpURLConnection.HTTP_OK) {
                                    throw IllegalStateException("Server returned HTTP ${conn.responseCode}.")
                                }
                                val digest = MessageDigest.getInstance("SHA-256")
                                val maxBytes = 150L * 1024L * 1024L
                                var total = 0L
                                conn.inputStream.use { input ->
                                    FileOutputStream(outFile).use { output ->
                                        val buf = ByteArray(65536)
                                        while (true) {
                                            val n = input.read(buf)
                                            if (n < 0) break
                                            total += n
                                            require(total <= maxBytes) { "Update file is too large." }
                                            digest.update(buf, 0, n)
                                            output.write(buf, 0, n)
                                        }
                                    }
                                }
                                val actualSha = digest.digest().joinToString("") { "%02x".format(it) }
                                if (actualSha != expectedSha) {
                                    outFile.delete()
                                    throw SecurityException("Checksum verification failed.")
                                }
                            } finally {
                                conn.disconnect()
                            }
                            val apkUri = FileProvider.getUriForFile(this, "$packageName.fileprovider", outFile)
                            val installIntent = Intent(Intent.ACTION_VIEW).apply {
                                setDataAndType(apkUri, "application/vnd.android.package-archive")
                                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
                            }
                            runOnUiThread {
                                try {
                                    startActivity(installIntent)
                                    result.success("launched")
                                } catch (e: Exception) {
                                    result.error("install", e.message ?: "Unable to launch installer.", null)
                                }
                            }
                        } catch (e: Exception) {
                            outFile.delete()
                            runOnUiThread { result.error("download", e.message ?: "Update download failed.", null) }
                        }
                    }.start()
                }
                else -> result.notImplemented()
            }
        }
    }

    private fun isAllowedUpdateUrl(url: String): Boolean {
        val m = Regex(
            "^http://([0-9]{1,3})\\.([0-9]{1,3})\\.([0-9]{1,3})\\.([0-9]{1,3}):8890/update/Hermes\\.apk$"
        ).matchEntire(url) ?: return false
        val octets = (1..4).map { m.groupValues[it].toIntOrNull() ?: return false }
        if (octets.any { it < 0 || it > 255 }) return false
        val (a, b) = octets
        return a == 10 || (a == 172 && b in 16..31) || (a == 192 && b == 168)
    }

    @Deprecated("Android activity result callback")
    override fun onActivityResult(code: Int, status: Int, data: Intent?) {
        if (code == 885) {
            val reply = scanResult
            scanResult = null
            if (status == RESULT_OK) reply?.success(data?.getStringExtra("SCAN_RESULT"))
            else if (checkSelfPermission(android.Manifest.permission.CAMERA) != android.content.pm.PackageManager.PERMISSION_GRANTED)
                reply?.error("camera", "Allow camera access to scan, or type the laptop address.", null)
            else reply?.success(null)
            return
        }
        if (code != 884) {
            super.onActivityResult(code, status, data)
            return
        }
        stopService(Intent(this, PickerSession::class.java))
        val result = pending ?: return
        val bytes = payload
        pending = null
        payload = null
        val uri = data?.data
        if (status != RESULT_OK || uri == null) {
            result.success(null)
            return
        }
        Thread {
            try {
                if (bytes != null) {
                    requireNotNull(contentResolver.openOutputStream(uri, "wt")).use { it.write(bytes) }
                    runOnUiThread { result.success(true) }
                } else {
                    val name = contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
                        if (it.moveToFirst()) it.getString(0) else null
                    } ?: "attachment"
                    val out = ByteArrayOutputStream()
                    requireNotNull(contentResolver.openInputStream(uri)).use {
                        val buf = ByteArray(65536)
                        while (true) {
                            val n = it.read(buf)
                            if (n < 0) break
                            require(out.size() + n <= 10485760) { "File exceeds 10 MiB." }
                            out.write(buf, 0, n)
                        }
                    }
                    val file = mapOf("name" to name, "bytes" to out.toByteArray())
                    runOnUiThread { result.success(file) }
                }
            } catch (e: Exception) {
                runOnUiThread { result.error("file", e.message ?: "File unavailable", null) }
            }
        }.start()
    }
}
