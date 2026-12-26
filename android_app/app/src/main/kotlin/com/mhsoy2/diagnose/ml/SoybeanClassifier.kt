package com.mhsoy2.diagnose.ml

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.ImageDecoder
import android.graphics.Matrix
import android.net.Uri
import android.os.Build
import android.os.SystemClock
import androidx.exifinterface.media.ExifInterface
import com.mhsoy2.diagnose.model.DiagnosticModel
import com.mhsoy2.diagnose.model.DiseaseCatalog
import com.mhsoy2.diagnose.model.DiseaseInfo
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileOutputStream
import java.io.InputStream
import java.nio.FloatBuffer
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

data class ClassProbability(
    val classKey: String,
    val label: String,
    val probability: Float,
)

data class DiagnosisResult(
    val model: DiagnosticModel,
    val predictedClass: String,
    val basePredictedClass: String,
    val diseaseInfo: DiseaseInfo,
    val confidence: Float,
    val probabilities: List<ClassProbability>,
    val rawProbabilities: List<ClassProbability>,
    val calibratedProbabilities: List<ClassProbability>,
    val latencyMs: Long,
    val hnsrApplied: Boolean,
    val hnsrLatencyMs: Long,
    val hnsrNecroticMass: Float,
    val hnsrChangedPrediction: Boolean,
    val sourceBitmap: Bitmap,
    val heatmapBitmap: Bitmap,
    val isUserPhoto: Boolean,
)

class SoybeanClassifier(private val context: Context) {

    private val appContext = context.applicationContext
    private val ortEnv: OrtEnvironment = OrtEnvironment.getEnvironment()
    private val sessionMutex = Mutex()

    // Keep only ONE ONNX session resident at a time for low-RAM devices.
    private var activeAssetPath: String? = null
    private var activeSession: OrtSession? = null

    suspend fun preload(model: DiagnosticModel) = withContext(Dispatchers.IO) {
        sessionMutex.withLock {
            ensureSessionLocked(model.assetPath)
        }
    }

    suspend fun loadDisplayBitmapFromUri(uri: Uri, maxDim: Int = 1024): Bitmap = withContext(Dispatchers.IO) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            val decoded = runCatching {
                val source = ImageDecoder.createSource(appContext.contentResolver, uri)
                ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
                    decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
                    val w = info.size.width
                    val h = info.size.height
                    val longest = max(w, h)
                    if (longest > maxDim && longest > 0) {
                        val scale = maxDim.toFloat() / longest
                        decoder.setTargetSize(
                            max(1, (w * scale).roundToInt()),
                            max(1, (h * scale).roundToInt()),
                        )
                    }
                }
            }.getOrNull()
            if (decoded != null) {
                return@withContext ensureSoftwareArgb8888(decoded)
            }
        }

        val orientation = runCatching {
            appContext.contentResolver.openInputStream(uri)?.use { stream ->
                readExifOrientation(stream)
            }
        }.getOrNull() ?: ExifInterface.ORIENTATION_NORMAL

        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        val boundsStream = appContext.contentResolver.openInputStream(uri)
            ?: error("Unable to open image stream")
        boundsStream.use { stream ->
            BitmapFactory.decodeStream(stream, null, bounds)
        }
        if (bounds.outWidth <= 0 || bounds.outHeight <= 0) {
            error("Unable to decode image dimensions")
        }

        val sampleSize = computeInSampleSize(bounds.outWidth, bounds.outHeight, maxDim)
        val decodeOpts = BitmapFactory.Options().apply {
            inSampleSize = sampleSize
            inPreferredConfig = Bitmap.Config.ARGB_8888
        }
        val decodeStream = appContext.contentResolver.openInputStream(uri)
            ?: error("Unable to reopen image stream")
        val raw = decodeStream.use { stream ->
            BitmapFactory.decodeStream(stream, null, decodeOpts)
        } ?: error("Unable to decode image bitmap")

        finalizeDisplayBitmap(raw, orientation, maxDim)
    }

    suspend fun loadDisplayBitmapFromAsset(assetPath: String, maxDim: Int = 1024): Bitmap = withContext(Dispatchers.IO) {
        val raw = appContext.assets.open(assetPath).use { stream ->
            BitmapFactory.decodeStream(stream)
        } ?: error("Unable to decode sample asset: $assetPath")
        finalizeDisplayBitmap(raw, ExifInterface.ORIENTATION_NORMAL, maxDim)
    }

    suspend fun classify(
        displayBitmap: Bitmap,
        model: DiagnosticModel,
        useHnsrRefine: Boolean,
        useTemperatureScaling: Boolean,
        isUserPhoto: Boolean,
    ): DiagnosisResult = withContext(Dispatchers.Default) {
        val inputBuffer320 = preprocessToNchw(displayBitmap, RESIZE_SHORT_320, CROP_SIZE_320)
        val inputShape320 = longArrayOf(1L, 3L, CROP_SIZE_320.toLong(), CROP_SIZE_320.toLong())

        var baseLogits: FloatArray? = null
        var baseCams: Array<Array<FloatArray>>? = null
        var baseLatencyMs = 0L

        sessionMutex.withLock {
            val session = withContext(Dispatchers.IO) {
                ensureSessionLocked(model.assetPath)
            }
            val t0 = SystemClock.elapsedRealtime()
            OnnxTensor.createTensor(ortEnv, inputBuffer320, inputShape320).use { tensor ->
                session.run(mapOf("input" to tensor)).use { outputs ->
                    val rawLogits = outputs.get("logits").orElseThrow().value
                    val rawCams = outputs.get("cams").orElseThrow().value
                    @Suppress("UNCHECKED_CAST")
                    baseLogits = (rawLogits as Array<FloatArray>)[0]
                    @Suppress("UNCHECKED_CAST")
                    baseCams = (rawCams as Array<Array<Array<FloatArray>>>)[0]
                }
            }
            baseLatencyMs = max(1L, SystemClock.elapsedRealtime() - t0)
        }

        val logitsA = baseLogits ?: error("Empty logits output")
        val camsA = baseCams ?: error("Empty CAM output")
        val classes = model.classes

        val rawProbsArr = DiseaseCatalog.softmax(logitsA, temperature = 1.0f)
        val calProbsArr = DiseaseCatalog.softmax(logitsA, temperature = model.temperatureScale)
        val workingA = if (useTemperatureScaling) calProbsArr else rawProbsArr

        val baseTopIdx = argmax(workingA)
        val basePredKey = classes.getOrElse(baseTopIdx) { "healthy" }

        val necroticMass = DiseaseCatalog.HNSR_CLASSES.sumOf { key ->
            val idx = classes.indexOf(key)
            if (idx >= 0) workingA[idx].toDouble() else 0.0
        }.toFloat()

        var finalProbsArr = workingA
        var hnsrApplied = false
        var hnsrLatencyMs = 0L
        var specCams: Array<Array<FloatArray>>? = null

        if (useHnsrRefine && !model.isUav && necroticMass >= DiseaseCatalog.HNSR_MIN_MASS) {
            val inputBuffer448 = preprocessToNchw(
                displayBitmap,
                DiseaseCatalog.HNSR_RESIZE_SHORT,
                DiseaseCatalog.HNSR_INPUT_SIZE,
            )
            val inputShape448 = longArrayOf(
                1L, 3L,
                DiseaseCatalog.HNSR_INPUT_SIZE.toLong(),
                DiseaseCatalog.HNSR_INPUT_SIZE.toLong(),
            )
            var specLogits: FloatArray? = null
            val runHnsr = runCatching {
                sessionMutex.withLock {
                    val specSession = withContext(Dispatchers.IO) {
                        ensureSessionLocked(DiseaseCatalog.HNSR_ASSET_PATH)
                    }
                    val t1 = SystemClock.elapsedRealtime()
                    OnnxTensor.createTensor(ortEnv, inputBuffer448, inputShape448).use { tensor ->
                        specSession.run(mapOf("input" to tensor)).use { outputs ->
                            val rawLogits = outputs.get("logits").orElseThrow().value
                            val rawCams = outputs.get("cams").orElseThrow().value
                            @Suppress("UNCHECKED_CAST")
                            specLogits = (rawLogits as Array<FloatArray>)[0]
                            @Suppress("UNCHECKED_CAST")
                            specCams = (rawCams as Array<Array<Array<FloatArray>>>)[0]
                        }
                    }
                    hnsrLatencyMs = max(1L, SystemClock.elapsedRealtime() - t1)
                }
            }
            if (runHnsr.isSuccess && specLogits != null) {
                finalProbsArr = DiseaseCatalog.applyResidualHnsrFusion(
                    modelAProbs = workingA,
                    modelAClasses = classes,
                    specialistLogits = specLogits,
                    specialistClasses = DiseaseCatalog.HNSR_CLASSES,
                    alpha = model.hnsrAlpha,
                    tempB = model.hnsrTempB,
                )
                hnsrApplied = true
            }
        }

        val finalTopIdx = argmax(finalProbsArr)
        val predictedKey = classes.getOrElse(finalTopIdx) { "healthy" }

        val specIdx = DiseaseCatalog.HNSR_CLASSES.indexOf(predictedKey)
        val useSpecCam = hnsrApplied && specCams != null && specIdx in specCams.indices
        val camGrid = if (useSpecCam) specCams[specIdx] else camsA.getOrNull(finalTopIdx)
        val camResize = if (useSpecCam) DiseaseCatalog.HNSR_RESIZE_SHORT else RESIZE_SHORT_320
        val camCrop = if (useSpecCam) DiseaseCatalog.HNSR_INPUT_SIZE else CROP_SIZE_320
        val heatmapBitmap = buildCamOverlay(displayBitmap, camGrid, camResize, camCrop)

        DiagnosisResult(
            model = model,
            predictedClass = predictedKey,
            basePredictedClass = basePredKey,
            diseaseInfo = DiseaseCatalog.infoFor(predictedKey),
            confidence = finalProbsArr[finalTopIdx].coerceIn(0f, 1f),
            probabilities = toSortedList(classes, finalProbsArr),
            rawProbabilities = toSortedList(classes, rawProbsArr),
            calibratedProbabilities = toSortedList(classes, calProbsArr),
            latencyMs = baseLatencyMs,
            hnsrApplied = hnsrApplied,
            hnsrLatencyMs = hnsrLatencyMs,
            hnsrNecroticMass = necroticMass,
            hnsrChangedPrediction = hnsrApplied && (predictedKey != basePredKey),
            sourceBitmap = displayBitmap,
            heatmapBitmap = heatmapBitmap,
            isUserPhoto = isUserPhoto,
        )
    }

    fun close() {
        try {
            activeSession?.close()
        } catch (_: Throwable) {
        }
        activeSession = null
        activeAssetPath = null
    }

    private fun argmax(arr: FloatArray): Int {
        var bestIdx = 0
        var bestVal = Float.NEGATIVE_INFINITY
        for (i in arr.indices) {
            if (arr[i] > bestVal) {
                bestVal = arr[i]
                bestIdx = i
            }
        }
        return bestIdx
    }

    private fun toSortedList(classes: List<String>, probs: FloatArray): List<ClassProbability> {
        return classes.indices.map { idx ->
            val key = classes[idx]
            ClassProbability(
                classKey = key,
                label = DiseaseCatalog.infoFor(key).shortLabel,
                probability = probs[idx],
            )
        }.sortedByDescending { it.probability }
    }

    private fun ensureSessionLocked(assetPath: String): OrtSession {
        if (activeAssetPath == assetPath && activeSession != null) {
            return activeSession!!
        }
        try {
            activeSession?.close()
        } catch (_: Throwable) {
        }
        activeSession = null
        activeAssetPath = null

        val modelFile = extractAssetIfNeeded(assetPath)
        val opts = OrtSession.SessionOptions().apply {
            setOptimizationLevel(OrtSession.SessionOptions.OptLevel.ALL_OPT)
            setExecutionMode(OrtSession.SessionOptions.ExecutionMode.SEQUENTIAL)
            setIntraOpNumThreads(min(4, max(1, Runtime.getRuntime().availableProcessors())))
            setMemoryPatternOptimization(true)
        }
        val session = ortEnv.createSession(modelFile.absolutePath, opts)
        activeSession = session
        activeAssetPath = assetPath
        return session
    }

    private fun extractAssetIfNeeded(assetPath: String): File {
        val dst = File(appContext.filesDir, assetPath)
        dst.parentFile?.mkdirs()

        val expectedSize = try {
            appContext.assets.openFd(assetPath).use { it.length }
        } catch (_: Throwable) {
            -1L
        }

        if (dst.exists() && dst.length() > 0L && (expectedSize < 0L || dst.length() == expectedSize)) {
            return dst
        }

        val tmp = File(dst.parentFile, "${dst.name}.tmp")
        appContext.assets.open(assetPath).use { input ->
            FileOutputStream(tmp).use { output ->
                val buf = ByteArray(65536)
                while (true) {
                    val n = input.read(buf)
                    if (n <= 0) break
                    output.write(buf, 0, n)
                }
                output.flush()
            }
        }
        if (dst.exists()) dst.delete()
        if (!tmp.renameTo(dst)) {
            tmp.copyTo(dst, overwrite = true)
            tmp.delete()
        }
        return dst
    }

    private fun preprocessToNchw(source: Bitmap, resizeShort: Int, cropSize: Int): FloatBuffer {
        val sw = source.width
        val sh = source.height
        val rw: Int
        val rh: Int
        if (sw <= sh) {
            rw = resizeShort
            rh = max(cropSize, (resizeShort.toFloat() * sh / sw).roundToInt())
        } else {
            rh = resizeShort
            rw = max(cropSize, (resizeShort.toFloat() * sw / sh).roundToInt())
        }

        val resized = if (sw == rw && sh == rh) {
            source
        } else {
            Bitmap.createScaledBitmap(source, rw, rh, true)
        }

        val left = max(0, (rw - cropSize) / 2)
        val top = max(0, (rh - cropSize) / 2)
        val pixels = IntArray(cropSize * cropSize)
        resized.getPixels(pixels, 0, cropSize, left, top, cropSize, cropSize)
        if (resized !== source) {
            resized.recycle()
        }

        val planeSize = cropSize * cropSize
        val buffer = FloatBuffer.allocate(3 * planeSize)
        val inv255 = 1f / 255f
        for (i in 0 until planeSize) {
            val px = pixels[i]
            val r = ((px ushr 16) and 0xFF) * inv255
            val g = ((px ushr 8) and 0xFF) * inv255
            val b = (px and 0xFF) * inv255
            buffer.put(i, (r - MEAN_R) / STD_R)
            buffer.put(planeSize + i, (g - MEAN_G) / STD_G)
            buffer.put(2 * planeSize + i, (b - MEAN_B) / STD_B)
        }
        buffer.rewind()
        return buffer
    }

    private fun buildCamOverlay(
        dispBitmap: Bitmap,
        camGrid: Array<FloatArray>?,
        resizeShort: Int,
        cropSize: Int,
    ): Bitmap {
        val dw = dispBitmap.width
        val dh = dispBitmap.height
        val mask = FloatArray(dw * dh)

        val hasGrid = camGrid != null && camGrid.isNotEmpty() && camGrid[0].isNotEmpty()
        var camMin = Float.POSITIVE_INFINITY
        var camMax = Float.NEGATIVE_INFINITY
        if (hasGrid) {
            for (row in camGrid) {
                for (v in row) {
                    if (v < camMin) camMin = v
                    if (v > camMax) camMax = v
                }
            }
        }

        if (hasGrid && (camMax - camMin) >= 1e-6f) {
            val gh = camGrid.size
            val gw = camGrid[0].size
            val range = camMax - camMin
            val normGrid = FloatArray(gh * gw)
            for (y in 0 until gh) {
                for (x in 0 until gw) {
                    normGrid[y * gw + x] = ((camGrid[y][x] - camMin) / range).coerceIn(0f, 1f)
                }
            }

            val rw: Double
            val rh: Double
            if (dw <= dh) {
                rw = resizeShort.toDouble()
                rh = resizeShort.toDouble() * dh / dw
            } else {
                rw = resizeShort.toDouble() * dw / dh
                rh = resizeShort.toDouble()
            }
            val left = (rw - cropSize) / 2.0
            val top = (rh - cropSize) / 2.0
            val x0 = max(0, (left * dw / rw).roundToInt())
            val y0 = max(0, (top * dh / rh).roundToInt())
            val x1 = min(dw, ((left + cropSize) * dw / rw).roundToInt())
            val y1 = min(dh, ((top + cropSize) * dh / rh).roundToInt())
            val cropW = max(1, x1 - x0)
            val cropH = max(1, y1 - y0)

            for (py in 0 until cropH) {
                val fy = if (cropH <= 1) 0f else (py.toFloat() / (cropH - 1)) * (gh - 1)
                val iy0 = fy.toInt().coerceIn(0, gh - 1)
                val iy1 = min(gh - 1, iy0 + 1)
                val dy = fy - iy0
                val outRow = (y0 + py) * dw
                for (px in 0 until cropW) {
                    val fx = if (cropW <= 1) 0f else (px.toFloat() / (cropW - 1)) * (gw - 1)
                    val ix0 = fx.toInt().coerceIn(0, gw - 1)
                    val ix1 = min(gw - 1, ix0 + 1)
                    val dx = fx - ix0

                    val v00 = normGrid[iy0 * gw + ix0]
                    val v10 = normGrid[iy0 * gw + ix1]
                    val v01 = normGrid[iy1 * gw + ix0]
                    val v11 = normGrid[iy1 * gw + ix1]
                    val topInterp = v00 + (v10 - v00) * dx
                    val botInterp = v01 + (v11 - v01) * dx
                    mask[outRow + x0 + px] = topInterp + (botInterp - topInterp) * dy
                }
            }
        }

        val srcPixels = IntArray(dw * dh)
        dispBitmap.getPixels(srcPixels, 0, dw, 0, 0, dw, dh)
        val outPixels = IntArray(dw * dh)
        for (i in srcPixels.indices) {
            val p = srcPixels[i]
            val sr = (p ushr 16) and 0xFF
            val sg = (p ushr 8) and 0xFF
            val sb = p and 0xFF
            val t = mask[i].coerceIn(0f, 1f)

            // Warm scientific amber-to-crimson overlay (avoids garish rainbow jet slop)
            val hr = (255f * (0.15f + 0.85f * t)).coerceIn(0f, 255f)
            val hg = (255f * (0.85f * (1f - t * 0.82f))).coerceIn(0f, 255f)
            val hb = (255f * (0.18f * (1f - t))).coerceIn(0f, 255f)
            val alpha = (t * 0.58f).coerceIn(0f, 0.58f)

            val r = (sr * (1f - alpha) + hr * alpha).roundToInt().coerceIn(0, 255)
            val g = (sg * (1f - alpha) + hg * alpha).roundToInt().coerceIn(0, 255)
            val b = (sb * (1f - alpha) + hb * alpha).roundToInt().coerceIn(0, 255)
            outPixels[i] = Color.rgb(r, g, b)
        }

        return Bitmap.createBitmap(outPixels, dw, dh, Bitmap.Config.ARGB_8888)
    }

    private fun readExifOrientation(stream: InputStream): Int {
        return try {
            ExifInterface(stream).getAttributeInt(
                ExifInterface.TAG_ORIENTATION,
                ExifInterface.ORIENTATION_NORMAL,
            )
        } catch (_: Throwable) {
            ExifInterface.ORIENTATION_NORMAL
        }
    }

    private fun computeInSampleSize(width: Int, height: Int, maxDim: Int): Int {
        var inSampleSize = 1
        if (width > maxDim || height > maxDim) {
            val halfW = width / 2
            val halfH = height / 2
            while ((halfW / inSampleSize) >= maxDim && (halfH / inSampleSize) >= maxDim) {
                inSampleSize *= 2
            }
        }
        return inSampleSize
    }

    private fun finalizeDisplayBitmap(raw: Bitmap, orientation: Int, maxDim: Int): Bitmap {
        val matrix = Matrix()
        when (orientation) {
            ExifInterface.ORIENTATION_ROTATE_90 -> matrix.postRotate(90f)
            ExifInterface.ORIENTATION_ROTATE_180 -> matrix.postRotate(180f)
            ExifInterface.ORIENTATION_ROTATE_270 -> matrix.postRotate(270f)
            ExifInterface.ORIENTATION_FLIP_HORIZONTAL -> matrix.preScale(-1f, 1f)
            ExifInterface.ORIENTATION_FLIP_VERTICAL -> matrix.preScale(1f, -1f)
            ExifInterface.ORIENTATION_TRANSPOSE -> {
                matrix.postRotate(90f)
                matrix.preScale(-1f, 1f)
            }
            ExifInterface.ORIENTATION_TRANSVERSE -> {
                matrix.postRotate(270f)
                matrix.preScale(-1f, 1f)
            }
        }

        val oriented = if (!matrix.isIdentity) {
            val rotated = Bitmap.createBitmap(raw, 0, 0, raw.width, raw.height, matrix, true)
            if (rotated !== raw) raw.recycle()
            rotated
        } else {
            raw
        }

        val w = oriented.width
        val h = oriented.height
        val longest = max(w, h)
        if (longest <= maxDim) {
            return ensureSoftwareArgb8888(oriented)
        }
        val scale = maxDim.toFloat() / longest
        val scaled = Bitmap.createScaledBitmap(
            oriented,
            max(1, (w * scale).roundToInt()),
            max(1, (h * scale).roundToInt()),
            true,
        )
        if (scaled !== oriented) oriented.recycle()
        return ensureSoftwareArgb8888(scaled)
    }

    private fun ensureSoftwareArgb8888(bitmap: Bitmap): Bitmap {
        if (bitmap.config == Bitmap.Config.ARGB_8888) {
            return bitmap
        }
        val converted = bitmap.copy(Bitmap.Config.ARGB_8888, false)
            ?: error("Unable to convert image to ARGB_8888")
        bitmap.recycle()
        return converted
    }

    companion object {
        const val CROP_SIZE_320 = 320
        const val RESIZE_SHORT_320 = 364
        private const val MEAN_R = 0.485f
        private const val MEAN_G = 0.456f
        private const val MEAN_B = 0.406f
        private const val STD_R = 0.229f
        private const val STD_G = 0.224f
        private const val STD_B = 0.225f
    }
}
