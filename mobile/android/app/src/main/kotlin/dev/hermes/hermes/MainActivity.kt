package dev.hermes.hermes

import android.content.Intent
import android.provider.OpenableColumns
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.io.ByteArrayOutputStream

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
