package com.mhsoy2.diagnose.data.remote

import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import android.location.LocationManager
import com.mhsoy2.diagnose.BuildConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.security.MessageDigest
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale
import java.util.zip.GZIPInputStream

class AgriIntelRepository(private val context: Context) {

    private val cacheDir: File by lazy {
        File(context.cacheDir, "agri_intel_cache").apply { mkdirs() }
    }

    companion object {
        private const val CONNECT_TIMEOUT_MS = 7_000
        private const val READ_TIMEOUT_MS = 9_000
        private const val USER_AGENT = "MHsoy2-FieldApp/2.3"

        private const val TTL_WEATHER_MS = 45L * 60_000L
        private const val TTL_MANDI_MS = 6L * 60L * 60_000L
        private const val TTL_NASA_MS = 7L * 24L * 60L * 60_000L
        private const val TTL_GBIF_MS = 30L * 24L * 60L * 60_000L

        private const val OGD_RESOURCE_ID = "9ef84268-d588-465a-a308-a864a43d0070"
        private val NASA_DATE_FMT = DateTimeFormatter.BASIC_ISO_DATE
    }

    @SuppressLint("MissingPermission")
    fun resolveLastKnownCoarseLocation(): FieldLocation? {
        return runCatching {
            val lm = context.getSystemService(Context.LOCATION_SERVICE) as? LocationManager ?: return null
            val providers = listOf(
                LocationManager.NETWORK_PROVIDER,
                LocationManager.PASSIVE_PROVIDER,
                LocationManager.GPS_PROVIDER,
            )
            var best: Location? = null
            for (provider in providers) {
                if (runCatching { lm.isProviderEnabled(provider) }.getOrDefault(false)) {
                    val loc = runCatching { lm.getLastKnownLocation(provider) }.getOrNull() ?: continue
                    if (best == null || loc.time > best.time) {
                        best = loc
                    }
                }
            }
            best?.let {
                val latRound = String.format(Locale.US, "%.2f", it.latitude)
                val lonRound = String.format(Locale.US, "%.2f", it.longitude)
                FieldLocation(
                    id = "gps_${latRound}_${lonRound}",
                    label = "Field GPS",
                    lat = it.latitude,
                    lon = it.longitude,
                    isGps = true,
                )
            }
        }.getOrNull()
    }

    suspend fun fetchWeather(
        location: FieldLocation,
        forceRefresh: Boolean = false,
    ): AgroWeatherSnapshot? = withContext(Dispatchers.IO) {
        val latKey = String.format(Locale.US, "%.3f", location.lat)
        val lonKey = String.format(Locale.US, "%.3f", location.lon)
        val cacheKey = "openmeteo_${latKey}_${lonKey}"
        val cached = readCache(cacheKey)

        if (!forceRefresh && cached != null && isFresh(cached.updatedAt, TTL_WEATHER_MS)) {
            return@withContext runCatching {
                parseOpenMeteo(cached.payload, location, isCached = true, updatedAt = cached.updatedAt)
            }.getOrNull()
        }

        val url = "https://api.open-meteo.com/v1/forecast" +
            "?latitude=${String.format(Locale.US, "%.4f", location.lat)}" +
            "&longitude=${String.format(Locale.US, "%.4f", location.lon)}" +
            "&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m" +
            "&hourly=precipitation_probability,relative_humidity_2m,wind_speed_10m,soil_moisture_0_to_7cm,soil_temperature_0cm" +
            "&forecast_days=2&timezone=auto"

        val body = httpGet(url)
        if (body != null) {
            val now = System.currentTimeMillis()
            val parsed = runCatching {
                parseOpenMeteo(body, location, isCached = false, updatedAt = now)
            }.getOrNull()
            if (parsed != null) {
                writeCache(cacheKey, body, now)
                return@withContext parsed
            }
        }

        // Offline / timeout fallback to expired disk cache
        if (cached != null) {
            return@withContext runCatching {
                parseOpenMeteo(cached.payload, location, isCached = true, updatedAt = cached.updatedAt)
            }.getOrNull()
        }
        null
    }

    suspend fun fetchNasaPowerBaseline(
        location: FieldLocation,
        forceRefresh: Boolean = false,
    ): NasaPowerBaseline? = withContext(Dispatchers.IO) {
        val latKey = String.format(Locale.US, "%.2f", location.lat)
        val lonKey = String.format(Locale.US, "%.2f", location.lon)
        val cacheKey = "nasapower_${latKey}_${lonKey}"
        val cached = readCache(cacheKey)

        if (!forceRefresh && cached != null && isFresh(cached.updatedAt, TTL_NASA_MS)) {
            return@withContext runCatching {
                parseNasaPower(cached.payload, location, isCached = true, updatedAt = cached.updatedAt)
            }.getOrNull()
        }

        // 14-day window ending 4 days prior to account for NASA POWER satellite processing lag
        val endDate = LocalDate.now().minusDays(4)
        val startDate = endDate.minusDays(13)
        val url = "https://power.larc.nasa.gov/api/temporal/daily/point" +
            "?community=AG" +
            "&parameters=ALLSKY_SFC_SW_DWN,T2M,T2MDEW,PRECTOTCORR" +
            "&latitude=${String.format(Locale.US, "%.4f", location.lat)}" +
            "&longitude=${String.format(Locale.US, "%.4f", location.lon)}" +
            "&start=${startDate.format(NASA_DATE_FMT)}" +
            "&end=${endDate.format(NASA_DATE_FMT)}" +
            "&format=JSON"

        val body = httpGet(url)
        if (body != null) {
            val now = System.currentTimeMillis()
            val parsed = runCatching {
                parseNasaPower(body, location, isCached = false, updatedAt = now)
            }.getOrNull()
            if (parsed != null) {
                writeCache(cacheKey, body, now)
                return@withContext parsed
            }
        }

        if (cached != null) {
            return@withContext runCatching {
                parseNasaPower(cached.payload, location, isCached = true, updatedAt = cached.updatedAt)
            }.getOrNull()
        }
        null
    }

    suspend fun fetchMandiRates(
        forceRefresh: Boolean = false,
    ): MandiSnapshot = withContext(Dispatchers.IO) {
        val now = System.currentTimeMillis()
        val apiKey = BuildConfig.OGD_API_KEY.trim()
        val cacheKey = "ogd_mandi_soyabean"
        val cached = readCache(cacheKey)

        if (apiKey.isBlank()) {
            return@withContext AgriIntelLogic.referenceMandiSnapshot(now)
        }

        if (!forceRefresh && cached != null && isFresh(cached.updatedAt, TTL_MANDI_MS)) {
            val parsed = runCatching { parseOgdMandi(cached.payload, isCached = true, updatedAt = cached.updatedAt) }.getOrNull()
            if (parsed != null) return@withContext parsed
        }

        val encKey = URLEncoder.encode(apiKey, "UTF-8")
        val encCrop = URLEncoder.encode("Soyabean", "UTF-8")
        val url = "https://api.data.gov.in/resource/$OGD_RESOURCE_ID" +
            "?api-key=$encKey&format=json&limit=40&filters%5Bcommodity%5D=$encCrop"

        val body = httpGet(url)
        if (body != null) {
            val parsed = runCatching { parseOgdMandi(body, isCached = false, updatedAt = now) }.getOrNull()
            if (parsed != null) {
                writeCache(cacheKey, body, now)
                return@withContext parsed
            }
        }

        if (cached != null) {
            val stale = runCatching { parseOgdMandi(cached.payload, isCached = true, updatedAt = cached.updatedAt) }.getOrNull()
            if (stale != null) return@withContext stale
        }
        AgriIntelLogic.referenceMandiSnapshot(now).copy(
            note = "Live Agmarknet feed unreachable — displaying statutory MSP reference baseline.",
        )
    }

    suspend fun fetchGbifIntel(
        diseaseKey: String,
        forceRefresh: Boolean = false,
    ): GbifPathogenIntel? = withContext(Dispatchers.IO) {
        val spec = AgriIntelLogic.pathogenSpecForClass(diseaseKey)
        val cacheKey = "gbif_${diseaseKey}"
        val cached = readCache(cacheKey)

        if (!forceRefresh && cached != null && isFresh(cached.updatedAt, TTL_GBIF_MS)) {
            return@withContext runCatching {
                parseGbifCachedEnvelope(cached.payload, diseaseKey, spec, isCached = true, updatedAt = cached.updatedAt)
            }.getOrNull()
        }

        val encodedName = URLEncoder.encode(spec.scientificName, "UTF-8")
        val matchBody = httpGet("https://api.gbif.org/v1/species/match?name=$encodedName")
        if (matchBody != null) {
            val now = System.currentTimeMillis()
            val matchObj = runCatching { JSONObject(matchBody) }.getOrNull()
            if (matchObj != null) {
                val usageKey = if (matchObj.has("usageKey") && !matchObj.isNull("usageKey")) {
                    matchObj.optInt("usageKey", -1).takeIf { it > 0 }
                } else {
                    null
                }
                val indiaCount = usageKey?.let { key ->
                    httpGet("https://api.gbif.org/v1/occurrence/search?taxonKey=$key&country=IN&limit=0")
                        ?.let { json -> runCatching { JSONObject(json).optInt("count", -1).takeIf { it >= 0 } }.getOrNull() }
                }
                val globalCount = usageKey?.let { key ->
                    httpGet("https://api.gbif.org/v1/occurrence/search?taxonKey=$key&limit=0")
                        ?.let { json -> runCatching { JSONObject(json).optInt("count", -1).takeIf { it >= 0 } }.getOrNull() }
                }

                val combined = JSONObject().apply {
                    put("match", matchObj)
                    if (indiaCount != null) put("indiaCount", indiaCount)
                    if (globalCount != null) put("globalCount", globalCount)
                }.toString()

                val parsed = runCatching {
                    parseGbifCachedEnvelope(combined, diseaseKey, spec, isCached = false, updatedAt = now)
                }.getOrNull()
                if (parsed != null) {
                    writeCache(cacheKey, combined, now)
                    return@withContext parsed
                }
            }
        }

        if (cached != null) {
            return@withContext runCatching {
                parseGbifCachedEnvelope(cached.payload, diseaseKey, spec, isCached = true, updatedAt = cached.updatedAt)
            }.getOrNull()
        }
        null
    }

    private fun parseOpenMeteo(
        rawJson: String,
        location: FieldLocation,
        isCached: Boolean,
        updatedAt: Long,
    ): AgroWeatherSnapshot {
        val root = JSONObject(rawJson)
        val current = root.getJSONObject("current")
        val tempC = current.optDouble("temperature_2m", Double.NaN)
        val humidityPct = current.optDouble("relative_humidity_2m", 0.0).toInt()
        val precipitationMm = current.optDouble("precipitation", 0.0)
        val windKmh = current.optDouble("wind_speed_10m", 0.0)
        val currentTimeStr = current.optString("time", "")

        val hourly = root.optJSONObject("hourly")
        val times = hourly?.optJSONArray("time")
        val rainProbs = hourly?.optJSONArray("precipitation_probability")
        val humArr = hourly?.optJSONArray("relative_humidity_2m")
        val windArr = hourly?.optJSONArray("wind_speed_10m")
        val soilMoistArr = hourly?.optJSONArray("soil_moisture_0_to_7cm")
        val soilTempArr = hourly?.optJSONArray("soil_temperature_0cm")

        val startIdx = findClosestHourIndex(times, currentTimeStr)
        val end6 = (startIdx + 6).coerceAtMost(times?.length() ?: 0)
        val end24 = (startIdx + 24).coerceAtMost(times?.length() ?: 0)

        var maxRain6h = 0
        var maxWind6h = windKmh
        for (i in startIdx until end6) {
            val rp = rainProbs.optValidInt(i)
            if (rp != null && rp > maxRain6h) maxRain6h = rp
            val w = windArr.optValidDouble(i)
            if (w != null && w > maxWind6h) maxWind6h = w
        }

        var humSum = 0.0
        var humCnt = 0
        for (i in startIdx until end24) {
            val h = humArr.optValidDouble(i)
            if (h != null) {
                humSum += h
                humCnt++
            }
        }
        val meanHum24 = if (humCnt > 0) (humSum / humCnt).toInt() else humidityPct

        val soilMoist = soilMoistArr.optValidDouble(startIdx)
        val soilTemp = soilTempArr.optValidDouble(startIdx)
        val safeTemp = if (tempC.isNaN()) 25.0 else tempC

        val (sprayRisk, sprayAdvice) = AgriIntelLogic.computeSprayRisk(maxRain6h, maxWind6h, safeTemp)
        val (fungalPressure, fungalAdvice) = AgriIntelLogic.computeFungalPressure(meanHum24, safeTemp)

        return AgroWeatherSnapshot(
            locationId = location.id,
            locationLabel = location.label,
            lat = location.lat,
            lon = location.lon,
            tempC = safeTemp,
            humidityPct = humidityPct,
            precipitationMm = precipitationMm,
            windKmh = windKmh,
            maxRainProb6hPct = maxRain6h,
            maxWind6hKmh = maxWind6h,
            meanHumidity24hPct = meanHum24,
            meanTemp24hC = safeTemp,
            soilMoisture0to7 = soilMoist,
            soilTemp0cmC = soilTemp,
            sprayRisk = sprayRisk,
            sprayAdvice = sprayAdvice,
            fungalPressure = fungalPressure,
            fungalAdvice = fungalAdvice,
            isCached = isCached,
            updatedAtEpochMs = updatedAt,
        )
    }

    private fun parseNasaPower(
        rawJson: String,
        location: FieldLocation,
        isCached: Boolean,
        updatedAt: Long,
    ): NasaPowerBaseline {
        val root = JSONObject(rawJson)
        val header = root.optJSONObject("header")
        val paramsMeta = root.optJSONObject("parameters")
        val irrUnit = paramsMeta?.optJSONObject("ALLSKY_SFC_SW_DWN")?.optString("units", "MJ/m²/day")
            ?.replace("^2", "²")
            ?.ifBlank { "MJ/m²/day" }
            ?: "MJ/m²/day"

        val startStr = header?.optString("start", "") ?: ""
        val endStr = header?.optString("end", "") ?: ""
        val paramObj = root.getJSONObject("properties").getJSONObject("parameter")

        val irrVals = extractValidSeries(paramObj.optJSONObject("ALLSKY_SFC_SW_DWN"))
        val t2mVals = extractValidSeries(paramObj.optJSONObject("T2M"))
        val dewVals = extractValidSeries(paramObj.optJSONObject("T2MDEW"))
        val rainVals = extractValidSeries(paramObj.optJSONObject("PRECTOTCORR"))

        val meanIrr = irrVals.average().takeIf { !it.isNaN() } ?: 0.0
        val meanT2m = t2mVals.average().takeIf { !it.isNaN() } ?: 0.0
        val meanDew = dewVals.average().takeIf { !it.isNaN() } ?: 0.0
        val meanRain = rainVals.average().takeIf { !it.isNaN() } ?: 0.0
        val validDays = listOf(irrVals.size, t2mVals.size, dewVals.size, rainVals.size).maxOrNull() ?: 0

        return NasaPowerBaseline(
            locationId = location.id,
            locationLabel = location.label,
            startDate = formatCompactDate(startStr),
            endDate = formatCompactDate(endStr),
            meanIrradiance = meanIrr,
            irradianceUnit = irrUnit,
            meanTempC = meanT2m,
            meanDewPointC = meanDew,
            dewPointDepressionC = (meanT2m - meanDew).coerceAtLeast(0.0),
            meanRainMmDay = meanRain,
            validDays = validDays,
            isCached = isCached,
            updatedAtEpochMs = updatedAt,
        )
    }

    private fun parseOgdMandi(
        rawJson: String,
        isCached: Boolean,
        updatedAt: Long,
    ): MandiSnapshot? {
        val root = JSONObject(rawJson)
        val records = root.optJSONArray("records") ?: return null
        if (records.length() == 0) return null

        val all = mutableListOf<MandiRateRow>()
        for (i in 0 until records.length()) {
            val rec = records.optJSONObject(i) ?: continue
            val modal = rec.optString("modal_price", "0").toDoubleOrNull()?.toInt() ?: 0
            if (modal <= 0) continue
            all += MandiRateRow(
                commodity = rec.optString("commodity", "Soyabean").ifBlank { "Soyabean" },
                variety = rec.optString("variety", "Other").ifBlank { "Other" },
                market = rec.optString("market", "Unknown").ifBlank { "Unknown" },
                district = rec.optString("district", "").trim(),
                state = rec.optString("state", "").trim(),
                minPrice = rec.optString("min_price", modal.toString()).toDoubleOrNull()?.toInt() ?: modal,
                maxPrice = rec.optString("max_price", modal.toString()).toDoubleOrNull()?.toInt() ?: modal,
                modalPrice = modal,
                arrivalDate = rec.optString("arrival_date", "").trim(),
                isReference = false,
            )
        }
        if (all.isEmpty()) return null

        // Prioritize Odisha, then major soybean states (Madhya Pradesh, Maharashtra)
        val ranked = all.sortedBy { row ->
            when {
                row.state.equals("Odisha", ignoreCase = true) -> 0
                row.state.equals("Madhya Pradesh", ignoreCase = true) -> 1
                row.state.equals("Maharashtra", ignoreCase = true) -> 2
                else -> 3
            }
        }.take(8)

        return MandiSnapshot(
            rows = ranked,
            isLiveFeed = true,
            isCached = isCached,
            updatedAtEpochMs = updatedAt,
            note = "Daily Agmarknet arrivals via Open Government Data Platform India (data.gov.in).",
        )
    }

    private fun parseGbifCachedEnvelope(
        rawJson: String,
        diseaseKey: String,
        spec: PathogenQuerySpec,
        isCached: Boolean,
        updatedAt: Long,
    ): GbifPathogenIntel {
        val env = JSONObject(rawJson)
        val match = env.getJSONObject("match")
        val usageKey = if (match.has("usageKey") && !match.isNull("usageKey")) {
            match.optInt("usageKey", -1).takeIf { it > 0 }
        } else {
            null
        }
        val sciName = match.optString("scientificName", spec.scientificName).ifBlank { spec.scientificName }
        val canonical = match.optString("canonicalName", spec.scientificName).ifBlank { spec.scientificName }
        val family = match.optString("family", "Unassigned").ifBlank { "Unassigned" }
        val kingdom = match.optString("kingdom", "Unknown").ifBlank { "Unknown" }
        val status = match.optString("status", match.optString("matchType", "NONE"))
            .lowercase(Locale.US)
            .replace('_', ' ')
            .replaceFirstChar { it.uppercase(Locale.US) }

        val indiaCount = if (env.has("indiaCount") && !env.isNull("indiaCount")) env.optInt("indiaCount") else null
        val globalCount = if (env.has("globalCount") && !env.isNull("globalCount")) env.optInt("globalCount") else null

        return GbifPathogenIntel(
            diseaseKey = diseaseKey,
            queryName = spec.scientificName,
            usageKey = usageKey,
            scientificName = sciName,
            canonicalName = canonical,
            family = family,
            kingdom = kingdom,
            taxonomicStatus = status,
            indiaOccurrences = indiaCount,
            globalOccurrences = globalCount,
            isHostPlant = spec.isHostPlant,
            contextNote = spec.contextNote,
            isCached = isCached,
            updatedAtEpochMs = updatedAt,
        )
    }

    private fun findClosestHourIndex(times: JSONArray?, currentTimeStr: String): Int {
        if (times == null || times.length() == 0 || currentTimeStr.length < 13) return 0
        val targetHourPrefix = currentTimeStr.substring(0, 13) // YYYY-MM-DDTHH
        for (i in 0 until times.length()) {
            val t = times.optString(i, "")
            if (t.startsWith(targetHourPrefix)) return i
        }
        return 0
    }

    private fun JSONArray?.optValidDouble(index: Int): Double? {
        if (this == null || index < 0 || index >= length() || isNull(index)) return null
        val v = optDouble(index, Double.NaN)
        return if (v.isNaN()) null else v
    }

    private fun JSONArray?.optValidInt(index: Int): Int? {
        if (this == null || index < 0 || index >= length() || isNull(index)) return null
        val v = optDouble(index, Double.NaN)
        return if (v.isNaN()) null else v.toInt()
    }

    private fun extractValidSeries(series: JSONObject?): List<Double> {
        if (series == null) return emptyList()
        val values = mutableListOf<Double>()
        val keys = series.keys()
        while (keys.hasNext()) {
            val k = keys.next()
            val v = series.optDouble(k, Double.NaN)
            if (!v.isNaN() && v > -900.0) { // NASA POWER uses -999 for missing fill values
                values += v
            }
        }
        return values
    }

    private fun formatCompactDate(raw: String): String {
        return if (raw.length == 8 && raw.all { it.isDigit() }) {
            "${raw.substring(0, 4)}-${raw.substring(4, 6)}-${raw.substring(6, 8)}"
        } else {
            raw
        }
    }

    private fun httpGet(urlStr: String): String? {
        var conn: HttpURLConnection? = null
        return try {
            conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = CONNECT_TIMEOUT_MS
                readTimeout = READ_TIMEOUT_MS
                setRequestProperty("User-Agent", USER_AGENT)
                setRequestProperty("Accept", "application/json")
                setRequestProperty("Accept-Encoding", "gzip")
            }
            val code = conn.responseCode
            if (code !in 200..299) return null
            val rawStream = conn.inputStream
            val encoding = conn.contentEncoding ?: ""
            val stream = if (encoding.contains("gzip", ignoreCase = true)) {
                GZIPInputStream(rawStream)
            } else {
                rawStream
            }
            stream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        } catch (_: Throwable) {
            null
        } finally {
            conn?.disconnect()
        }
    }

    private data class CacheEntry(val updatedAt: Long, val payload: String)

    private fun cacheFile(key: String): File {
        val digest = MessageDigest.getInstance("SHA-256").digest(key.toByteArray(Charsets.UTF_8))
        val hex = digest.joinToString("") { "%02x".format(it) }.take(32)
        return File(cacheDir, "$hex.json")
    }

    private fun readCache(key: String): CacheEntry? = runCatching {
        val file = cacheFile(key)
        if (!file.isFile) return null
        val env = JSONObject(file.readText(Charsets.UTF_8))
        val updatedAt = env.optLong("updatedAt", 0L)
        val payload = env.optString("payload", "")
        if (updatedAt <= 0L || payload.isBlank()) null else CacheEntry(updatedAt, payload)
    }.getOrNull()

    private fun writeCache(key: String, payload: String, updatedAt: Long) {
        runCatching {
            val env = JSONObject().apply {
                put("updatedAt", updatedAt)
                put("payload", payload)
            }
            cacheFile(key).writeText(env.toString(), Charsets.UTF_8)
        }
    }

    private fun isFresh(updatedAtEpochMs: Long, ttlMs: Long): Boolean {
        return (System.currentTimeMillis() - updatedAtEpochMs) in 0..ttlMs
    }
}
