package com.mhsoy2.diagnose.data.remote

import com.mhsoy2.diagnose.model.DiseaseCatalog
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AgriIntelLogicTest {

    @Test
    fun sprayRiskThresholdsMatchAgronomicRules() {
        assertEquals(SprayRiskLevel.SAFE, AgriIntelLogic.computeSprayRisk(10, 8.0, 27.0).first)
        assertEquals(SprayRiskLevel.CAUTION, AgriIntelLogic.computeSprayRisk(30, 8.0, 27.0).first)
        assertEquals(SprayRiskLevel.CAUTION, AgriIntelLogic.computeSprayRisk(10, 14.0, 27.0).first)
        assertEquals(SprayRiskLevel.CAUTION, AgriIntelLogic.computeSprayRisk(10, 8.0, 35.5).first)
        assertEquals(SprayRiskLevel.UNSAFE, AgriIntelLogic.computeSprayRisk(50, 8.0, 27.0).first)
        assertEquals(SprayRiskLevel.UNSAFE, AgriIntelLogic.computeSprayRisk(10, 18.0, 27.0).first)
    }

    @Test
    fun fungalPressureThresholdsWork() {
        assertEquals(FungalPressureLevel.HIGH, AgriIntelLogic.computeFungalPressure(88, 26.0).first)
        assertEquals(FungalPressureLevel.MODERATE, AgriIntelLogic.computeFungalPressure(76, 33.0).first)
        assertEquals(FungalPressureLevel.LOW, AgriIntelLogic.computeFungalPressure(52, 26.0).first)
    }

    @Test
    fun allSixLeafClassesMapToCanonicalGbifTaxa() {
        for (cls in DiseaseCatalog.LEAF6_CLASSES) {
            val spec = AgriIntelLogic.pathogenSpecForClass(cls)
            assertTrue(spec.scientificName.isNotBlank())
        }
        val healthy = AgriIntelLogic.pathogenSpecForClass("healthy")
        assertEquals("Glycine max", healthy.scientificName)
        assertTrue(healthy.isHostPlant)
        assertEquals("Phakopsora pachyrhizi", AgriIntelLogic.pathogenSpecForClass("rust").scientificName)
    }

    @Test
    fun referenceMandiSnapshotAndFormatting() {
        val snap = AgriIntelLogic.referenceMandiSnapshot(nowMs = 1_000L)
        assertFalse(snap.isLiveFeed)
        assertTrue(snap.rows.isNotEmpty())
        assertEquals(5708, snap.rows.first().modalPrice)
        assertTrue(snap.rows.all { it.isReference })
        assertEquals("₹500", AgriIntelLogic.formatInr(500))
        assertEquals("₹5,708", AgriIntelLogic.formatInr(5708))
        assertEquals("₹1,23,456", AgriIntelLogic.formatInr(123456))
    }

    @Test
    fun relativeTimeLabelsFormatAccurately() {
        val now = 10L * 24L * 60L * 60_000L
        assertEquals("just now", AgriIntelLogic.relativeTimeLabel(now - 20_000L, now))
        assertEquals("4m ago", AgriIntelLogic.relativeTimeLabel(now - 4L * 60_000L, now))
        assertEquals("3h ago", AgriIntelLogic.relativeTimeLabel(now - 3L * 60L * 60_000L, now))
        assertEquals("2d ago", AgriIntelLogic.relativeTimeLabel(now - 2L * 24L * 60L * 60_000L, now))
    }
}
