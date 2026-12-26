package com.mhsoy2.diagnose.data.remote

import androidx.compose.runtime.Immutable
import java.util.Locale

enum class SprayRiskLevel(val label: String) {
    SAFE("SAFE"),
    CAUTION("CAUTION"),
    UNSAFE("UNSAFE"),
}

enum class FungalPressureLevel(val label: String) {
    LOW("LOW"),
    MODERATE("MODERATE"),
    HIGH("HIGH"),
}

@Immutable
data class FieldLocation(
    val id: String,
    val label: String,
    val lat: Double,
    val lon: Double,
    val isGps: Boolean = false,
)

@Immutable
data class AgroWeatherSnapshot(
    val locationId: String,
    val locationLabel: String,
    val lat: Double,
    val lon: Double,
    val tempC: Double,
    val humidityPct: Int,
    val precipitationMm: Double,
    val windKmh: Double,
    val maxRainProb6hPct: Int,
    val maxWind6hKmh: Double,
    val meanHumidity24hPct: Int,
    val meanTemp24hC: Double,
    val soilMoisture0to7: Double?,
    val soilTemp0cmC: Double?,
    val sprayRisk: SprayRiskLevel,
    val sprayAdvice: String,
    val fungalPressure: FungalPressureLevel,
    val fungalAdvice: String,
    val isCached: Boolean,
    val updatedAtEpochMs: Long,
)

@Immutable
data class NasaPowerBaseline(
    val locationId: String,
    val locationLabel: String,
    val startDate: String,
    val endDate: String,
    val meanIrradiance: Double,
    val irradianceUnit: String,
    val meanTempC: Double,
    val meanDewPointC: Double,
    val dewPointDepressionC: Double,
    val meanRainMmDay: Double,
    val validDays: Int,
    val isCached: Boolean,
    val updatedAtEpochMs: Long,
)

@Immutable
data class MandiRateRow(
    val commodity: String,
    val variety: String,
    val market: String,
    val district: String,
    val state: String,
    val minPrice: Int,
    val maxPrice: Int,
    val modalPrice: Int,
    val arrivalDate: String,
    val isReference: Boolean,
)

@Immutable
data class MandiSnapshot(
    val rows: List<MandiRateRow>,
    val isLiveFeed: Boolean,
    val isCached: Boolean,
    val updatedAtEpochMs: Long,
    val note: String,
)

@Immutable
data class GbifPathogenIntel(
    val diseaseKey: String,
    val queryName: String,
    val usageKey: Int?,
    val scientificName: String,
    val canonicalName: String,
    val family: String,
    val kingdom: String,
    val taxonomicStatus: String,
    val indiaOccurrences: Int?,
    val globalOccurrences: Int?,
    val isHostPlant: Boolean,
    val contextNote: String?,
    val isCached: Boolean,
    val updatedAtEpochMs: Long,
)

data class PathogenQuerySpec(
    val scientificName: String,
    val isHostPlant: Boolean,
    val contextNote: String? = null,
)

object AgriIntelLogic {
    val DEFAULT_FIELD_LOCATION = FieldLocation(
        id = "ganjam_hq",
        label = "Ganjam HQ",
        lat = 19.3150,
        lon = 84.7941,
        isGps = false,
    )

    const val OGD_KEY_HINT = "MSP / Reference Baseline — Add OGD_API_KEY in local.properties for live Agmarknet feed."

    fun computeSprayRisk(
        maxRainProb6hPct: Int,
        maxWind6hKmh: Double,
        currentTempC: Double,
    ): Pair<SprayRiskLevel, String> = when {
        maxRainProb6hPct >= 50 || maxWind6hKmh >= 18.0 -> {
            val reasons = buildList {
                if (maxRainProb6hPct >= 50) add("rain risk $maxRainProb6hPct%")
                if (maxWind6hKmh >= 18.0) add("wind ${String.format(Locale.US, "%.0f", maxWind6hKmh)} km/h")
            }.joinToString(" & ")
            SprayRiskLevel.UNSAFE to "Delay foliar spray — high wash-off or drift ($reasons)."
        }
        maxRainProb6hPct >= 25 || maxWind6hKmh >= 12.0 || currentTempC > 34.0 -> {
            val reasons = buildList {
                if (maxRainProb6hPct >= 25) add("rain $maxRainProb6hPct%")
                if (maxWind6hKmh >= 12.0) add("wind ${String.format(Locale.US, "%.0f", maxWind6hKmh)} km/h")
                if (currentTempC > 34.0) add("heat ${String.format(Locale.US, "%.1f", currentTempC)} °C")
            }.joinToString(", ")
            SprayRiskLevel.CAUTION to "Borderline spray window ($reasons). Favor early morning."
        }
        else -> {
            SprayRiskLevel.SAFE to "Optimal calm window for foliar application."
        }
    }

    fun computeFungalPressure(
        meanHumidity24hPct: Int,
        meanTemp24hC: Double,
    ): Pair<FungalPressureLevel, String> = when {
        meanHumidity24hPct >= 85 && meanTemp24hC in 22.0..30.0 -> {
            FungalPressureLevel.HIGH to "High leaf-wetness risk favoring rust, frog-eye & septoria."
        }
        meanHumidity24hPct >= 75 || (meanHumidity24hPct >= 68 && meanTemp24hC in 20.0..32.0) -> {
            FungalPressureLevel.MODERATE to "Moderate canopy moisture; inspect lower leaves after dew."
        }
        else -> {
            FungalPressureLevel.LOW to "Lower atmospheric humidity limits foliar spore germination."
        }
    }

    fun pathogenSpecForClass(classKey: String): PathogenQuerySpec = when (classKey) {
        "rust" -> PathogenQuerySpec("Phakopsora pachyrhizi", isHostPlant = false)
        "frog_eye_leaf_spot" -> PathogenQuerySpec("Cercospora sojina", isHostPlant = false)
        "septoria_brown_spot" -> PathogenQuerySpec("Septoria glycines", isHostPlant = false)
        "mosaic_virus" -> PathogenQuerySpec(
            scientificName = "Soybean mosaic virus",
            isHostPlant = false,
            contextNote = "Viral pathogens are sparsely logged in GBIF; confirm via aphid/whitefly vector scouting.",
        )
        "pest_attack" -> PathogenQuerySpec(
            scientificName = "Spodoptera litura",
            isHostPlant = false,
            contextNote = "Representative defoliator species (class also includes C. acuta, S. obliqua, and O. brevis).",
        )
        "healthy" -> PathogenQuerySpec(
            scientificName = "Glycine max",
            isHostPlant = true,
            contextNote = "Host crop taxon (soybean) reference record.",
        )
        else -> PathogenQuerySpec("Glycine max", isHostPlant = true)
    }

    fun referenceMandiSnapshot(nowMs: Long): MandiSnapshot = MandiSnapshot(
        rows = listOf(
            MandiRateRow(
                commodity = "Soyabean (Yellow)",
                variety = "Statutory MSP · KMS 2026–27",
                market = "CACP / GOI Floor",
                district = "National",
                state = "All India",
                minPrice = 5708,
                maxPrice = 5708,
                modalPrice = 5708,
                arrivalDate = "KMS 2026–27",
                isReference = true,
            ),
            MandiRateRow(
                commodity = "Soyabean (Yellow)",
                variety = "Statutory MSP · KMS 2025–26",
                market = "CACP / GOI Floor",
                district = "National",
                state = "All India",
                minPrice = 5328,
                maxPrice = 5328,
                modalPrice = 5328,
                arrivalDate = "KMS 2025–26",
                isReference = true,
            ),
            MandiRateRow(
                commodity = "Soyabean (Yellow)",
                variety = "Est. Cost of Production (A2+FL)",
                market = "CACP Benchmark",
                district = "National",
                state = "All India",
                minPrice = 3805,
                maxPrice = 3805,
                modalPrice = 3805,
                arrivalDate = "KMS 2026–27",
                isReference = true,
            ),
        ),
        isLiveFeed = false,
        isCached = false,
        updatedAtEpochMs = nowMs,
        note = OGD_KEY_HINT,
    )

    fun relativeTimeLabel(updatedAtEpochMs: Long, nowMs: Long = System.currentTimeMillis()): String {
        if (updatedAtEpochMs <= 0L) return "Unknown"
        val diffMin = ((nowMs - updatedAtEpochMs).coerceAtLeast(0L)) / 60_000L
        return when {
            diffMin < 1L -> "just now"
            diffMin < 60L -> "${diffMin}m ago"
            diffMin < 24L * 60L -> "${diffMin / 60L}h ago"
            else -> "${diffMin / (24L * 60L)}d ago"
        }
    }

    fun formatInr(amount: Int): String {
        val raw = amount.coerceAtLeast(0).toString()
        if (raw.length <= 3) return "₹$raw"
        val last3 = raw.takeLast(3)
        var rest = raw.dropLast(3)
        val parts = mutableListOf<String>()
        while (rest.length > 2) {
            parts.add(0, rest.takeLast(2))
            rest = rest.dropLast(2)
        }
        if (rest.isNotEmpty()) parts.add(0, rest)
        return "₹${parts.joinToString(",")},$last3"
    }
}
