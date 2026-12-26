package com.mhsoy2.diagnose.model

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class DiseaseCatalogTest {

    @Test
    fun allModelClassesHaveCibrcMetadata() {
        for (model in DiagnosticModel.entries) {
            assertTrue(model.classes.isNotEmpty())
            for (cls in model.classes) {
                val info = DiseaseCatalog.infoFor(cls)
                assertEquals(cls, info.key)
                assertTrue(info.options.isNotEmpty())
                assertTrue(info.mitigationTips.isNotEmpty())
                assertTrue(info.symptoms.isNotBlank())
                assertTrue(info.spread.isNotBlank())
            }
        }
    }

    @Test
    fun softmaxTemperatureScalingSoftensConfidence() {
        val logits = floatArrayOf(1.0f, 3.0f, -1.0f)
        val raw = DiseaseCatalog.softmax(logits, temperature = 1.0f)
        val cal = DiseaseCatalog.softmax(logits, temperature = 1.5f)
        assertEquals(1.0f, raw.sum(), 1e-4f)
        assertEquals(1.0f, cal.sum(), 1e-4f)
        assertTrue(cal[1] < raw[1])
        assertTrue(cal[1] > cal[0] && cal[0] > cal[2])
    }

    @Test
    fun residualHnsrFusionPreservesMassAndNonNecroticProbs() {
        val modelAProbs = floatArrayOf(0.10f, 0.25f, 0.10f, 0.05f, 0.30f, 0.20f)
        val specLogits = floatArrayOf(3.0f, -1.0f, -1.0f) // strongly favors frog_eye
        val fused = DiseaseCatalog.applyResidualHnsrFusion(
            modelAProbs = modelAProbs,
            modelAClasses = DiseaseCatalog.LEAF6_CLASSES,
            specialistLogits = specLogits,
            specialistClasses = DiseaseCatalog.HNSR_CLASSES,
            alpha = 0.2f,
            tempB = 1.0f,
        )
        assertEquals(1.0f, fused.sum(), 1e-4f)
        // Non-necrotic classes: healthy(1), mosaic(2), pest(3) unchanged
        assertEquals(modelAProbs[1], fused[1], 1e-5f)
        assertEquals(modelAProbs[2], fused[2], 1e-5f)
        assertEquals(modelAProbs[3], fused[3], 1e-5f)
        // Necrotic mass preserved
        val origMass = modelAProbs[0] + modelAProbs[4] + modelAProbs[5]
        val fusedMass = fused[0] + fused[4] + fused[5]
        assertEquals(origMass, fusedMass, 1e-4f)
        // Frog-eye boosted relative to original
        assertTrue(fused[0] > modelAProbs[0])
    }

    @Test
    fun odishaRegionalDataComplete() {
        assertEquals(3, OdishaRegionalData.VARIETIES.size)
        assertEquals(5, OdishaRegionalData.GANJAM_SITES.size)
        assertEquals(7, DiseaseCatalog.SAMPLES.size)
    }
}
