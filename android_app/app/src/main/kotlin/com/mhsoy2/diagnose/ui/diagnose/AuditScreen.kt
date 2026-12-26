package com.mhsoy2.diagnose.ui.diagnose

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.mhsoy2.diagnose.data.remote.NasaPowerBaseline
import com.mhsoy2.diagnose.model.ResearchAuditData
import com.mhsoy2.diagnose.ui.theme.AppleTheme
import dev.chrisbanes.haze.HazeState
import dev.chrisbanes.haze.hazeSource

@Composable
fun AuditScreen(
    nasaBaseline: NasaPowerBaseline? = null,
    isNasaLoading: Boolean = false,
    onRefreshNasa: () -> Unit = {},
    onScrollMinimize: (Boolean) -> Unit,
    hazeState: HazeState,
    contentPadding: PaddingValues,
) {
    val c = AppleTheme.colors
    val scrollState = rememberScrollState()
    val inlineThresholdPx = with(LocalDensity.current) { 44.dp.roundToPx() }
    val showInlineHeader by remember(inlineThresholdPx) { derivedStateOf { scrollState.value > inlineThresholdPx } }

    rememberDockMinimizeObserver(
        scrollState = scrollState,
        onMinimizedChange = onScrollMinimize,
    )

    Box(modifier = Modifier.fillMaxSize().background(c.bgGrouped)) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .hazeSource(state = hazeState)
                .background(c.bgGrouped)
                .verticalScroll(scrollState)
                .padding(
                    start = 16.dp,
                    end = 16.dp,
                    top = contentPadding.calculateTopPadding(),
                    bottom = contentPadding.calculateBottomPadding() + 112.dp,
                ),
        ) {
            Spacer(modifier = Modifier.height(8.dp))

            Text(
                text = "Audit",
                style = MaterialTheme.typography.displayLarge,
                color = c.label,
            )
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = "Empirical limits, cross-validation, and external checks.",
                style = MaterialTheme.typography.bodyMedium,
                color = c.labelSecondary,
            )

            Spacer(modifier = Modifier.height(28.dp))
            InsetSectionHeader("Cross-Validation")
            InsetGroupCard {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 10.dp),
                ) {
                    Text("Backbone", style = MaterialTheme.typography.labelSmall, color = c.labelSecondary, modifier = Modifier.weight(1.3f))
                    Text("Group", style = MaterialTheme.typography.labelSmall, color = c.labelSecondary, textAlign = TextAlign.End, modifier = Modifier.weight(1f))
                    Text("Date-Blk", style = MaterialTheme.typography.labelSmall, color = c.labelSecondary, textAlign = TextAlign.End, modifier = Modifier.weight(1f))
                    Text("Δ", style = MaterialTheme.typography.labelSmall, color = c.labelSecondary, textAlign = TextAlign.End, modifier = Modifier.weight(0.75f))
                }
                InsetDivider(startInset = 0.dp)
                ResearchAuditData.CV_ROWS.forEachIndexed { idx, row ->
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 13.dp),
                    ) {
                        Text(row.backbone, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium, color = c.label, modifier = Modifier.weight(1.3f))
                        Text(row.group5Dis, style = MaterialTheme.typography.bodySmall, color = c.labelSecondary, textAlign = TextAlign.End, modifier = Modifier.weight(1f))
                        Text(row.dateBlocked5Dis, style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.SemiBold, color = c.accentText, textAlign = TextAlign.End, modifier = Modifier.weight(1f))
                        Text(row.delta5Dis, style = MaterialTheme.typography.bodySmall, color = c.labelSecondary, textAlign = TextAlign.End, modifier = Modifier.weight(0.75f))
                    }
                    if (idx < ResearchAuditData.CV_ROWS.lastIndex) {
                        InsetDivider()
                    }
                }
            }
            InsetSectionFooter("5-fold × 3-seed CV (90 runs, N = 2,769). Primary 5-Diseased Macro-F1 excludes the hardware-confounded Healthy class. 6-class date-blocked: ConvNeXt 72.9%, Swin 73.0%, MobileViT-v2 72.1%.")

            Spacer(modifier = Modifier.height(30.dp))
            InsetSectionHeader("Dataset & Bias")
            InsetGroupCard {
                val facts = listOf(
                    "Curated Corpus" to "2,769 leaf · 2,835 UAV (5,624 raw)",
                    "Healthy Camera" to "204/204 Samsung SM-A135F (2023)",
                    "Diseased Camera" to "2,565/2,565 Galaxy F34 5G (2024)",
                    "Duplicate Conflicts" to "13/13 leaf · 4/7 UAV exact SHA-256",
                    "Background-Only Probe" to "97.6–98.8% Healthy F1",
                    "Disputed OOF Labels" to "231/2,769 (8.3%)",
                    "Residual-HNSR (5F)" to "+0.80 pp (p = 0.124) ConvNeXt",
                    "ConvNeXt-V2 LR Check" to "61.1% (3e-4) vs 74.6% (1e-4)",
                )
                facts.forEachIndexed { idx, (k, v) ->
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 12.dp),
                        verticalArrangement = Arrangement.spacedBy(2.dp),
                    ) {
                        Text(k, style = MaterialTheme.typography.labelMedium, color = c.labelSecondary)
                        Text(v, style = MaterialTheme.typography.bodyLarge, color = c.label)
                    }
                    if (idx < facts.lastIndex) {
                        InsetDivider()
                    }
                }
            }

            Spacer(modifier = Modifier.height(30.dp))
            InsetSectionHeader("External Validation")
            InsetGroupCard {
                ResearchAuditData.EXTERNAL_ROWS.forEachIndexed { idx, ext ->
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 13.dp),
                    ) {
                        Text(
                            text = "${ext.dataset} · n = ${ext.n}",
                            style = MaterialTheme.typography.bodyLarge,
                            fontWeight = FontWeight.SemiBold,
                            color = c.label,
                        )
                        Text(
                            text = ext.source,
                            style = MaterialTheme.typography.bodySmall,
                            color = c.labelSecondary,
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            text = "Healthy Recall — ConvNeXt ${ext.convnextHRec} · MobileViT-v2 ${ext.mobilevitHRec}",
                            style = MaterialTheme.typography.bodyMedium,
                            fontWeight = FontWeight.Medium,
                            color = c.accentText,
                        )
                        Text(
                            text = ext.note,
                            style = MaterialTheme.typography.bodySmall,
                            color = c.labelSecondary,
                        )
                    }
                    if (idx < ResearchAuditData.EXTERNAL_ROWS.lastIndex) {
                        InsetDivider()
                    }
                }
            }
            InsetSectionFooter("Zero-shot external total N = 1,027 across three CC BY 4.0 datasets with non-overlapping camera EXIF.")

            Spacer(modifier = Modifier.height(30.dp))
            InsetSectionHeader("Efficiency & Saliency")
            InsetGroupCard {
                ResearchAuditData.HARDWARE_ROWS.forEach { (name, sz, lat) ->
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 12.dp),
                    ) {
                        Text(name, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium, color = c.label)
                        Text("$sz · $lat", style = MaterialTheme.typography.bodySmall, color = c.labelSecondary)
                    }
                    InsetDivider()
                }
                ResearchAuditData.GRADCAM_GAPS.forEachIndexed { idx, (name, gap, _) ->
                    InsetKeyValueRow(
                        label = "$name CAM Gap",
                        value = gap,
                        valueColor = if (gap.startsWith("−")) c.signalRedFg else c.accentText,
                        valueBold = true,
                    )
                    if (idx < ResearchAuditData.GRADCAM_GAPS.lastIndex) {
                        InsetDivider()
                    }
                }
            }
            InsetSectionFooter("*MobileViT-v2 dynamic INT8 slowed on x86 CPU and collapsed agreement to 20.8%. This app bundles verified FP32 ONNX models only. Swin-Tiny Grad-CAM yielded a negative deletion gap (−0.1440).")

            Spacer(modifier = Modifier.height(30.dp))
            NasaPowerBaselineCard(
                baseline = nasaBaseline,
                isLoading = isNasaLoading,
                title = "Environmental Context (NASA POWER)",
                onRefresh = onRefreshNasa,
            )
        }

        CollapsingInlineHeader(
            title = "Audit",
            visible = showInlineHeader,
            hazeState = hazeState,
            modifier = Modifier.align(Alignment.TopCenter),
        )
    }
}
