package com.mhsoy2.diagnose.model

import kotlin.math.exp
import kotlin.math.ln
import kotlin.math.max

private val LEAF6_CLASS_KEYS = listOf(
    "frog_eye_leaf_spot",
    "healthy",
    "mosaic_virus",
    "pest_attack",
    "rust",
    "septoria_brown_spot",
)

private val UAV4_CLASS_KEYS = listOf(
    "healthy",
    "mosaic_virus",
    "pest_attack",
    "rust",
)

private val HNSR_NECROTIC_KEYS = listOf(
    "frog_eye_leaf_spot",
    "rust",
    "septoria_brown_spot",
)

enum class DiagnosticModel(
    val id: String,
    val shortLabel: String,
    val displayName: String,
    val taskBadge: String,
    val subtitle: String,
    val assetPath: String,
    val classes: List<String>,
    val isUav: Boolean,
    val paramsLabel: String,
    val temperatureScale: Float,
    val hnsrAlpha: Float,
    val hnsrTempB: Float,
    val cvDateBlocked5DisF1: String,
    val cvGroup5DisF1: String,
) {
    CONVNEXT_TINY(
        id = "convnext_tiny",
        shortLabel = "ConvNeXt-T",
        displayName = "ConvNeXt-Tiny",
        taskBadge = "6-class leaf · 27.8M",
        subtitle = "Date-blocked 5-diseased F1: 67.7% · Group: 70.1% · T = 1.08",
        assetPath = "models/leaf6_convnext_tiny.onnx",
        classes = LEAF6_CLASS_KEYS,
        isUav = false,
        paramsLabel = "27.82M params · 106.2 MiB FP32",
        temperatureScale = 1.0848f,
        hnsrAlpha = 0.1f,
        hnsrTempB = 1.0f,
        cvDateBlocked5DisF1 = "67.7 ± 3.3%",
        cvGroup5DisF1 = "70.1 ± 1.1%",
    ),
    MOBILEVIT_V2(
        id = "mobilevitv2_100",
        shortLabel = "MobileViT-v2",
        displayName = "MobileViT-v2",
        taskBadge = "6-class edge · 4.4M",
        subtitle = "Date-blocked 5-diseased F1: 66.5% · Group: 68.1% · T = 1.04",
        assetPath = "models/leaf6_mobilevitv2_100.onnx",
        classes = LEAF6_CLASS_KEYS,
        isUav = false,
        paramsLabel = "4.39M params · 16.9 MiB FP32",
        temperatureScale = 1.0368f,
        hnsrAlpha = 0.4f,
        hnsrTempB = 1.0f,
        cvDateBlocked5DisF1 = "66.5 ± 2.6%",
        cvGroup5DisF1 = "68.1 ± 1.3%",
    ),
    UAV_MOBILEVIT_V2(
        id = "uav4",
        shortLabel = "UAV Canopy",
        displayName = "UAV MobileViT-v2",
        taskBadge = "4-class aerial · 99.5%",
        subtitle = "Group-split canopy test: 99.47% Acc (3 errors / 567 frames)",
        assetPath = "models/uav4_mobilevitv2_100.onnx",
        classes = UAV4_CLASS_KEYS,
        isUav = true,
        paramsLabel = "4.39M params · 16.8 MiB FP32",
        temperatureScale = 1.0f,
        hnsrAlpha = 1.0f,
        hnsrTempB = 1.0f,
        cvDateBlocked5DisF1 = "—",
        cvGroup5DisF1 = "99.5% Acc",
    ),
}

enum class SeverityLevel {
    NONE,
    MODERATE,
    HIGH,
    CRITICAL,
}

data class ManagementOption(
    val formulation: String,
    val rate: String,
    val phi: String,
    val source: String,
    val role: String,
)

data class DiseaseInfo(
    val key: String,
    val shortLabel: String,
    val displayName: String,
    val causeGroup: String,
    val pathogen: String,
    val spread: String,
    val severityLabel: String,
    val severityLevel: SeverityLevel,
    val symptoms: String,
    val labelNote: String? = null,
    val options: List<ManagementOption>,
    val mitigationTips: List<String>,
    val uavActionTip: String,
)

data class SamplePreset(
    val id: String,
    val label: String,
    val assetPath: String,
    val suggestedModel: DiagnosticModel,
    val expectedClass: String,
)

data class CvMetricRow(
    val backbone: String,
    val group5Dis: String,
    val dateBlocked5Dis: String,
    val group6Cls: String,
    val dateBlocked6Cls: String,
    val delta5Dis: String,
)

data class ExternalBenchmarkRow(
    val dataset: String,
    val n: Int,
    val source: String,
    val convnextHRec: String,
    val mobilevitHRec: String,
    val note: String,
)

data class GanjamSite(
    val name: String,
    val block: String,
    val coords: String,
    val lat: Double,
    val lon: Double,
    val zone: String,
    val profile: String,
    val role: String,
)

data class OdishaVariety(
    val name: String,
    val durationDays: Int,
    val yieldTha: String,
)

object DiseaseCatalog {
    val LEAF6_CLASSES = LEAF6_CLASS_KEYS
    val UAV4_CLASSES = UAV4_CLASS_KEYS
    val HNSR_CLASSES = HNSR_NECROTIC_KEYS
    const val HNSR_ASSET_PATH = "models/hnsr_spec448_mobilevitv2_100.onnx"
    const val HNSR_INPUT_SIZE = 448
    const val HNSR_RESIZE_SHORT = 512
    const val HNSR_MIN_MASS = 0.05f

    const val STATUTORY_DISCLAIMER =
        "Verify current registration status, crop label, local KVK/state advisory, dosage, and pre-harvest interval (PHI) on the product label before applying any crop-protection chemical."

    val SAMPLES = listOf(
        SamplePreset(
            id = "sample_leaf_rust",
            label = "Rust",
            assetPath = "samples/sample_leaf_rust.jpg",
            suggestedModel = DiagnosticModel.CONVNEXT_TINY,
            expectedClass = "rust",
        ),
        SamplePreset(
            id = "sample_leaf_frogeye",
            label = "Frog-eye",
            assetPath = "samples/sample_leaf_frogeye.jpg",
            suggestedModel = DiagnosticModel.CONVNEXT_TINY,
            expectedClass = "frog_eye_leaf_spot",
        ),
        SamplePreset(
            id = "sample_leaf_septoria",
            label = "Septoria",
            assetPath = "samples/sample_leaf_septoria.jpg",
            suggestedModel = DiagnosticModel.CONVNEXT_TINY,
            expectedClass = "septoria_brown_spot",
        ),
        SamplePreset(
            id = "sample_leaf_mosaic",
            label = "Mosaic",
            assetPath = "samples/sample_leaf_mosaic.jpg",
            suggestedModel = DiagnosticModel.CONVNEXT_TINY,
            expectedClass = "mosaic_virus",
        ),
        SamplePreset(
            id = "sample_leaf_pest",
            label = "Pest",
            assetPath = "samples/sample_leaf_pest.jpg",
            suggestedModel = DiagnosticModel.CONVNEXT_TINY,
            expectedClass = "pest_attack",
        ),
        SamplePreset(
            id = "sample_leaf_healthy",
            label = "Healthy",
            assetPath = "samples/sample_leaf_healthy.jpg",
            suggestedModel = DiagnosticModel.MOBILEVIT_V2,
            expectedClass = "healthy",
        ),
        SamplePreset(
            id = "sample_uav_rust",
            label = "UAV Rust",
            assetPath = "samples/sample_uav_rust.jpg",
            suggestedModel = DiagnosticModel.UAV_MOBILEVIT_V2,
            expectedClass = "rust",
        ),
    )

    private val ENTRIES: Map<String, DiseaseInfo> = mapOf(
        "rust" to DiseaseInfo(
            key = "rust",
            shortLabel = "Rust",
            displayName = "Asian Soybean Rust",
            causeGroup = "Fungal",
            pathogen = "Phakopsora pachyrhizi",
            spread = "Wind-borne spores",
            severityLabel = "Critical · up to 80% loss",
            severityLevel = SeverityLevel.CRITICAL,
            symptoms = "Small tan to reddish-brown pustules, mostly on the leaf underside, causing yellowing and early leaf drop in severe epidemics.",
            options = listOf(
                ManagementOption(
                    formulation = "Hexaconazole 5% EC",
                    rate = "0.1% (1.0 mL/L; ~800 mL/ha in 500–800 L water)",
                    phi = "30 d",
                    source = "CIBRC & ICAR-IISR",
                    role = "Foliar fungicide",
                ),
                ManagementOption(
                    formulation = "Azoxystrobin + Difenoconazole",
                    rate = "500 mL/ha (148 g a.i./ha; 1 mL/L in 500 L water)",
                    phi = "23 d",
                    source = "CIBRC (2025)",
                    role = "Leaf spot & rust",
                ),
                ManagementOption(
                    formulation = "Trifloxystrobin 25% + Tebuconazole 50% (75 WG)",
                    rate = "0.7 g/L water (two sprays at disease onset)",
                    phi = "Check label",
                    source = "Jahagirdar (2018)",
                    role = "Field-evaluated spray",
                ),
            ),
            mitigationTips = listOf(
                "Scout the lower canopy closely starting at R1 bloom, especially above 80% RH.",
                "Verify spore pustules on the underside with a hand lens before spraying.",
                "Ensure underside droplet coverage; late upper-canopy sprays lose efficacy.",
                "Rotate FRAC modes of action to limit fungicide resistance.",
            ),
            uavActionTip = "Broad rust patches from UAV imagery warrant prompt ground confirmation and targeted spray.",
        ),
        "frog_eye_leaf_spot" to DiseaseInfo(
            key = "frog_eye_leaf_spot",
            shortLabel = "Frog-eye",
            displayName = "Frog-Eye Leaf Spot",
            causeGroup = "Fungal",
            pathogen = "Cercospora sojina",
            spread = "Seed and crop residue",
            severityLabel = "High",
            severityLevel = SeverityLevel.HIGH,
            symptoms = "Circular to angular spots with light grey centers and dark reddish-brown to purple margins.",
            options = listOf(
                ManagementOption(
                    formulation = "Mefentrifluconazole 200 g/L + Pyraclostrobin 200 g/L SC",
                    rate = "400–500 mL/ha in 500 L water",
                    phi = "24 d",
                    source = "CIBRC (2025)",
                    role = "Frog-eye & target spot",
                ),
                ManagementOption(
                    formulation = "Fluxapyroxad 167 g/L + Pyraclostrobin 333 g/L SC",
                    rate = "300 mL/ha in 500 L water",
                    phi = "45 d",
                    source = "CIBRC (2025)",
                    role = "Soybean frog-eye",
                ),
                ManagementOption(
                    formulation = "Picoxystrobin 7.05% + Propiconazole 11.71% SC / Propiconazole 25% EC",
                    rate = "Per local trial / label guidance",
                    phi = "Check label",
                    source = "Yadav et al. (2023)",
                    role = "Field-evaluated DMI/QoI",
                ),
            ),
            mitigationTips = listOf(
                "Rotate out of soybean with non-host cereals for 1–2 seasons.",
                "Use certified, disease-free seed of resistant cultivars.",
                "Incorporate heavily infected crop residue after harvest.",
                "Avoid repeating standalone QoI (strobilurin) sprays across seasons.",
            ),
            uavActionTip = "Check lower-to-mid canopy leaves manually when aerial views show scattered spotting.",
        ),
        "septoria_brown_spot" to DiseaseInfo(
            key = "septoria_brown_spot",
            shortLabel = "Septoria",
            displayName = "Septoria Brown Spot",
            causeGroup = "Fungal",
            pathogen = "Septoria glycines",
            spread = "Residue and rain splash",
            severityLabel = "Moderate",
            severityLevel = SeverityLevel.MODERATE,
            symptoms = "Small angular to irregular dark brown spots starting on lower leaves, often causing yellowing and early leaf drop.",
            labelNote = "No separate species-level CIBRC label for S. glycines exists on soybean. Broad-spectrum Indian soybean leaf-spot registrations apply below.",
            options = listOf(
                ManagementOption(
                    formulation = "Tebuconazole 10% + Sulphur 65% WG",
                    rate = "1,250 g/ha in 500 L water",
                    phi = "26 d",
                    source = "CIBRC (2025)",
                    role = "Leaf spot & pod blight",
                ),
                ManagementOption(
                    formulation = "Azoxystrobin + Difenoconazole",
                    rate = "500 mL/ha in 500 L water",
                    phi = "23 d",
                    source = "CIBRC (2025)",
                    role = "Leaf spot & rust",
                ),
                ManagementOption(
                    formulation = "Tebuconazole 38.39% SC or Hexaconazole 5% + Validamycin 2.5% SC",
                    rate = "Per registered soybean leaf-spot label",
                    phi = "Check label",
                    source = "CIBRC (2025)",
                    role = "Broad-spectrum leaf spot",
                ),
            ),
            mitigationTips = listOf(
                "Intervene mainly if lesions advance into the upper third of the canopy during pod fill.",
                "Note QoI resistance risk in yield-limiting lower-canopy epidemics (Cruz et al., 2010; Brown et al., 2024).",
                "Rotate away from soybean and manage surface residue.",
                "Preserve row airflow to shorten leaf wetness after rain splash.",
            ),
            uavActionTip = "Verify yellowing on lower leaves on foot, since nutrient senescence looks similar from above.",
        ),
        "mosaic_virus" to DiseaseInfo(
            key = "mosaic_virus",
            shortLabel = "Mosaic virus",
            displayName = "Soybean Mosaic / Yellow Mosaic",
            causeGroup = "Viral",
            pathogen = "SMV (aphids) / YMV (whiteflies)",
            spread = "Seed, aphids, or whiteflies",
            severityLabel = "High · no curative spray",
            severityLevel = SeverityLevel.HIGH,
            symptoms = "Mottled light and dark green or yellow patches, puckering, downward curling, and foliar distortion.",
            labelNote = "No curative chemical virucide exists. Chemical options strictly target sucking insect vectors (whitefly / aphids).",
            options = listOf(
                ManagementOption(
                    formulation = "Thiamethoxam 30% FS (seed treatment)",
                    rate = "6.0–10.0 mL/kg seed",
                    phi = "Seed stage",
                    source = "CIBRC (2025)",
                    role = "Preventive vector control",
                ),
                ManagementOption(
                    formulation = "Imidacloprid 48% FS (seed treatment)",
                    rate = "1.25 mL/kg seed",
                    phi = "Seed stage",
                    source = "ICAR-IISR (2023)",
                    role = "Preventive vector control",
                ),
                ManagementOption(
                    formulation = "Thiamethoxam 25% WG",
                    rate = "100 g/ha at 20–25 DAS",
                    phi = "Check label",
                    source = "ICAR-IISR (2023)",
                    role = "Foliar vector control",
                ),
                ManagementOption(
                    formulation = "Thiamethoxam 12.6% + Lambda-cyhalothrin 9.5% ZC",
                    rate = "125 mL/ha in 500 L water",
                    phi = "48 d",
                    source = "CIBRC (2025)",
                    role = "Foliar vector control",
                ),
                ManagementOption(
                    formulation = "Imidacloprid 17.8% SL / Beta-cyfluthrin 8.49% + Imidacloprid 19.81% OD",
                    rate = "500–650 mL/ha (SL) or 350 mL/ha (OD)",
                    phi = "Check label",
                    source = "ICAR-IISR (2023)",
                    role = "Foliar vector control",
                ),
            ),
            mitigationTips = listOf(
                "Rogue symptomatic seedlings within 2–3 weeks of emergence.",
                "Install yellow sticky traps (12\" × 10\") for vector monitoring.",
                "Sow virus-free certified seed and remove legume weed hosts on field bunds.",
            ),
            uavActionTip = "Flag mottled aerial patches and scout neighboring healthy rows for whiteflies and aphids.",
        ),
        "pest_attack" to DiseaseInfo(
            key = "pest_attack",
            shortLabel = "Pest attack",
            displayName = "Insect Defoliation",
            causeGroup = "Insect injury",
            pathogen = "S. litura, C. acuta, S. obliqua, O. brevis",
            spread = "Pest feeding (no pathogen)",
            severityLabel = "Moderate to High",
            severityLevel = SeverityLevel.HIGH,
            symptoms = "Holes, ragged margins, or skeletonized tissue from leaf-eating caterpillars and beetles; no fungal lesion border.",
            options = listOf(
                ManagementOption(
                    formulation = "Chlorantraniliprole 18.5% SC",
                    rate = "100–150 mL/ha",
                    phi = "Check label",
                    source = "CIBRC & ICAR-IISR",
                    role = "Defoliators",
                ),
                ManagementOption(
                    formulation = "Chlorantraniliprole 15% + Emamectin benzoate 7.5% SC",
                    rate = "200 mL/ha in 500 L water",
                    phi = "38 d",
                    source = "CIBRC (2025)",
                    role = "S. litura & semilooper",
                ),
                ManagementOption(
                    formulation = "Indoxacarb 15.8% EC",
                    rate = "300 mL/ha (48 h re-entry)",
                    phi = "Check label",
                    source = "CIBRC (2025)",
                    role = "Foliar insecticide",
                ),
                ManagementOption(
                    formulation = "Flubendiamide 39.35% SC / Spinetoram 11.7% SC",
                    rate = "150 mL/ha (SC) / 450 mL/ha (Spinetoram)",
                    phi = "Check label",
                    source = "CIBRC (2025)",
                    role = "Foliar insecticide",
                ),
                ManagementOption(
                    formulation = "Quinalphos 25% EC / Profenofos 50% EC",
                    rate = "1,500 mL/ha / 1,250 mL/ha",
                    phi = "Check label",
                    source = "CIBRC & ICAR-IISR",
                    role = "Broad-spectrum fallback",
                ),
            ),
            mitigationTips = listOf(
                "Start with bio-rational NSKE 5% or SlNPV early when populations stay below economic threshold.",
                "Use pheromone traps to track adult moth flights and scout leaf undersides for egg masses.",
                "Avoid blanket spraying; preserve spiders, ladybird beetles, and parasitoid wasps.",
            ),
            uavActionTip = "Direct ground scouting and spot treatment to defoliated canopy sectors.",
        ),
        "healthy" to DiseaseInfo(
            key = "healthy",
            shortLabel = "Healthy",
            displayName = "Healthy Foliage",
            causeGroup = "None",
            pathogen = "Not applicable",
            spread = "Not applicable",
            severityLabel = "No lesions detected",
            severityLevel = SeverityLevel.NONE,
            symptoms = "Uniform green pigmentation with no necrotic lesions, mottling, or insect feeding damage.",
            labelNote = "Dataset caveat: all 204 Healthy training photos came from a single Samsung SM-A135F (2023), while all 2,565 diseased photos came from a Galaxy F34 5G (2024). Confirm visually in the field.",
            options = listOf(
                ManagementOption(
                    formulation = "No pesticide required",
                    rate = "Routine weekly scouting only",
                    phi = "—",
                    source = "ICAR-IISR (2023)",
                    role = "Preventive care",
                ),
            ),
            mitigationTips = listOf(
                "Sow certified, disease-free seed and maintain balanced fertility.",
                "Keep inter-row airflow open to limit prolonged morning leaf wetness.",
                "Continue weekly inspection from vegetative V4 through pod-fill R5 stages.",
            ),
            uavActionTip = "Uniform canopy appearance; keep routine ground spot-checks on border rows.",
        ),
    )

    val ORDERED_GUIDE_CLASSES = listOf(
        "rust",
        "frog_eye_leaf_spot",
        "septoria_brown_spot",
        "mosaic_virus",
        "pest_attack",
        "healthy",
    )

    fun infoFor(classKey: String): DiseaseInfo {
        return ENTRIES[classKey] ?: ENTRIES.getValue("healthy")
    }

    fun softmax(logits: FloatArray, temperature: Float = 1.0f): FloatArray {
        if (logits.isEmpty()) return floatArrayOf()
        val t = max(0.05f, temperature)
        var maxVal = Float.NEGATIVE_INFINITY
        for (v in logits) {
            val sv = v / t
            if (sv > maxVal) maxVal = sv
        }
        val exps = FloatArray(logits.size)
        var sum = 0.0
        for (i in logits.indices) {
            val e = exp(((logits[i] / t) - maxVal).toDouble())
            exps[i] = e.toFloat()
            sum += e
        }
        if (sum <= 0.0) {
            val uniform = 1f / logits.size
            return FloatArray(logits.size) { uniform }
        }
        val inv = (1.0 / sum).toFloat()
        for (i in exps.indices) {
            exps[i] *= inv
        }
        return exps
    }

    /**
     * Implements Equation (4) Calibrated Residual-HNSR fusion over S = {frog_eye, rust, septoria}:
     *   log_p_S_fused = alpha * log(p_A_norm_S) + (1 - alpha) * log(softmax(logits_B / T_B))
     * Preserves total necrotic mass sum_{s in S} p_A(s) and leaves non-necrotic classes unchanged.
     */
    fun applyResidualHnsrFusion(
        modelAProbs: FloatArray,
        modelAClasses: List<String>,
        specialistLogits: FloatArray,
        specialistClasses: List<String>,
        alpha: Float,
        tempB: Float,
    ): FloatArray {
        if (modelAProbs.size != modelAClasses.size || specialistLogits.size != specialistClasses.size) {
            return modelAProbs.copyOf()
        }
        val a = alpha.coerceIn(0f, 1f)
        val specProbs = softmax(specialistLogits, tempB)
        val out = modelAProbs.copyOf()

        var massS = 0.0
        val idxInA = IntArray(specialistClasses.size)
        for (i in specialistClasses.indices) {
            val k = specialistClasses[i]
            val idx = modelAClasses.indexOf(k)
            if (idx < 0) return modelAProbs.copyOf()
            idxInA[i] = idx
            massS += max(0f, modelAProbs[idx]).toDouble()
        }
        if (massS < 1e-6) return out

        val eps = 1e-7
        val logFused = DoubleArray(specialistClasses.size)
        var maxLog = Double.NEGATIVE_INFINITY
        for (i in specialistClasses.indices) {
            val pANorm = max(eps, modelAProbs[idxInA[i]].toDouble() / massS)
            val pB = max(eps, specProbs[i].toDouble())
            val lf = a * ln(pANorm) + (1.0 - a) * ln(pB)
            logFused[i] = lf
            if (lf > maxLog) maxLog = lf
        }
        var sumExp = 0.0
        val exps = DoubleArray(specialistClasses.size)
        for (i in specialistClasses.indices) {
            exps[i] = exp(logFused[i] - maxLog)
            sumExp += exps[i]
        }
        for (i in specialistClasses.indices) {
            out[idxInA[i]] = (massS * (exps[i] / sumExp)).toFloat()
        }
        return out
    }
}

object ResearchAuditData {
    val CV_ROWS = listOf(
        CvMetricRow("ConvNeXt-Tiny", "70.1 ± 1.1%", "67.7 ± 3.3%", "75.0 ± 1.0%", "72.9 ± 2.7%", "−2.41 pp"),
        CvMetricRow("Swin-Tiny", "69.6 ± 1.8%", "67.8 ± 3.0%", "74.6 ± 1.5%", "73.0 ± 2.5%", "−1.82 pp"),
        CvMetricRow("MobileViT-v2", "68.1 ± 1.3%", "66.5 ± 2.6%", "73.3 ± 1.1%", "72.1 ± 2.1%", "−1.53 pp"),
    )

    val EXTERNAL_ROWS = listOf(
        ExternalBenchmarkRow(
            dataset = "PlantDoc (Soybean)",
            n = 56,
            source = "CC BY 4.0 · GitHub",
            convnextHRec = "76.8%",
            mobilevitHRec = "48.2%",
            note = "Wild field leaf images; Healthy class only.",
        ),
        ExternalBenchmarkRow(
            dataset = "Mendeley 6fhphxg297.2",
            n = 188,
            source = "CC BY 4.0 · Motorola/Canon",
            convnextHRec = "19.8%",
            mobilevitHRec = "24.0%",
            note = "96 Healthy + 92 Rust; Swin 32.3%. Sharp Healthy recall collapse.",
        ),
        ExternalBenchmarkRow(
            dataset = "Mendeley bycbh73438.1",
            n = 783,
            source = "CC BY 4.0 · Studio/Field",
            convnextHRec = "97.1%",
            mobilevitHRec = "92.4%",
            note = "383 Healthy + 400 Pest; Pest recall collapsed to 0.0–4.0%.",
        ),
    )

    val HARDWARE_ROWS = listOf(
        Triple("ConvNeXt-Tiny", "27.82M · 106.2 MiB", "95.0 ms FP32 · 343.8 ms INT8 (x86)"),
        Triple("Swin-Tiny", "27.52M · 107.4 MiB", "113.0 ms FP32 · 79.2 ms INT8 (x86)"),
        Triple("MobileViT-v2", "4.39M · 16.9 MiB", "34.4 ms FP32 · 512.3 ms INT8 (x86)*"),
    )

    val GRADCAM_GAPS = listOf(
        Triple("MobileViT-v2", "+0.0918", "Faithful positive deletion gap (n = 120)"),
        Triple("ConvNeXt-Tiny", "+0.0171", "Small positive gap (n = 120)"),
        Triple("Swin-Tiny", "−0.1440", "Negative gap; do not trust saliency"),
    )
}

object OdishaRegionalData {
    val VARIETIES = listOf(
        OdishaVariety("RSC 10-52", 101, "2.0 t/ha"),
        OdishaVariety("RSC 10-71", 107, "1.9 t/ha"),
        OdishaVariety("MACS 1407", 104, "2.1 t/ha"),
    )

    val AGRONOMY_POINTS = listOf(
        "Sowing window" to "Mid-June to end of June · 55–65 kg/ha · 30–45 cm row spacing",
        "Climate & water" to "25–30 °C best growth · 600–650 mm well-distributed rain",
        "Soil reaction" to "pH 6.0–7.5 (2 t/ha 200-mesh lime if pH < 6.0, 7 d pre-sowing)",
        "Ganjam profile" to "OR-4 Coastal Plain · 406k ha cultivated · 763.6 mm normal SW monsoon",
        "Crop caution" to "Verify Assam-sourced NPK/seed-treatment doses with OUAT/KVK Ganjam",
    )

    val GANJAM_SITES = listOf(
        GanjamSite(
            name = "Kusumi–Bagalati Cluster",
            block = "Kukudakhandi",
            coords = "19.2716° N, 84.7370° E",
            lat = 19.2716,
            lon = 84.7370,
            zone = "26 m · OR-4",
            profile = "Sandy loam, pH 5.6; Jun–Sep rain up to 1,276.2 mm",
            role = "KVK Ganjam-II FLD site (Priyadarshini et al., 2025)",
        ),
        GanjamSite(
            name = "Ratanpur",
            block = "Kukudakhandi",
            coords = "19.3539° N, 84.7708° E",
            lat = 19.3539,
            lon = 84.7708,
            zone = "Upland · OR-4",
            profile = "Upland pulse & oilseed station soils",
            role = "OUAT Central Pulse Research Station & KVK Ganjam-II",
        ),
        GanjamSite(
            name = "Palur Hills & Coastal Corridor",
            block = "Rangeilunda / Chhatrapur",
            coords = "19.3150° N, 84.7941° E",
            lat = 19.3150,
            lon = 84.7941,
            zone = "Coastal · OR-4",
            profile = "Coastal alluvial & sandy loam; 763.6 mm SW monsoon",
            role = "Berhampur coastal validation corridor; District HQ",
        ),
        GanjamSite(
            name = "Aska",
            block = "Aska",
            coords = "19.6078° N, 84.6713° E",
            lat = 19.6078,
            lon = 84.6713,
            zone = "Plains · OR-4",
            profile = "Rushikulya plains alluvial–mixed black transition",
            role = "KVK Ganjam-II plains benchmark block",
        ),
        GanjamSite(
            name = "Bellaguntha – Bhanjanagar Belt",
            block = "Bellaguntha / Bhanjanagar",
            coords = "19.8658° N, 84.6497° E",
            lat = 19.8658,
            lon = 84.6497,
            zone = "69 m · Northern",
            profile = "Black clay-loam & red–yellow soils; 1,100–1,300 mm/yr",
            role = "CGWB / KVK Ganjam-I northern hills & upland belt",
        ),
    )
}
