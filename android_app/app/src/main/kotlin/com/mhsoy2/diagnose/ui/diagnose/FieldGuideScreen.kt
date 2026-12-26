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
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.mhsoy2.diagnose.data.remote.AgroWeatherSnapshot
import com.mhsoy2.diagnose.data.remote.GbifPathogenIntel
import com.mhsoy2.diagnose.data.remote.NasaPowerBaseline
import com.mhsoy2.diagnose.model.DiseaseCatalog
import com.mhsoy2.diagnose.model.DiseaseInfo
import com.mhsoy2.diagnose.model.GanjamSite
import com.mhsoy2.diagnose.model.OdishaRegionalData
import com.mhsoy2.diagnose.ui.theme.AppleTheme
import dev.chrisbanes.haze.HazeState
import dev.chrisbanes.haze.hazeSource

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun FieldGuideScreen(
    activeFilter: String,
    agriIntel: AgriIntelUiState,
    onFilterChange: (String) -> Unit,
    onRefreshMandi: () -> Unit,
    onEnsureSiteIntel: (GanjamSite, Boolean) -> Unit,
    onEnsureGbifIntel: (String, Boolean) -> Unit,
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

    val filters = listOf("All", "Fungal", "Viral", "Insect")
    var selectedDisease by remember { mutableStateOf<DiseaseInfo?>(null) }
    var selectedSite by remember { mutableStateOf<GanjamSite?>(null) }

    val visibleClasses = DiseaseCatalog.ORDERED_GUIDE_CLASSES
        .map { DiseaseCatalog.infoFor(it) }
        .filter { info ->
            when (activeFilter) {
                "All" -> true
                "Insect" -> info.causeGroup.startsWith("Insect")
                else -> info.causeGroup.equals(activeFilter, ignoreCase = true)
            }
        }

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
                text = "Field Guide",
                style = MaterialTheme.typography.displayLarge,
                color = c.label,
            )
            Spacer(modifier = Modifier.height(14.dp))

            AppleSegmentedControl(
                items = filters,
                selectedIndex = filters.indexOf(activeFilter).coerceAtLeast(0),
                onSelected = { idx -> onFilterChange(filters[idx]) },
            )

            Spacer(modifier = Modifier.height(28.dp))
            InsetSectionHeader("Conditions & Pathogens")
            InsetGroupCard {
                visibleClasses.forEachIndexed { idx, info ->
                    InsetDisclosureRow(
                        title = info.displayName,
                        subtitle = "${info.causeGroup} · ${info.pathogen}",
                        leadingContent = {
                            CategoryIconBadge(
                                causeGroup = info.causeGroup,
                                severity = info.severityLevel,
                            )
                        },
                        onClick = { selectedDisease = info },
                    )
                    if (idx < visibleClasses.lastIndex) {
                        InsetDivider(startInset = 60.dp)
                    }
                }
            }
            InsetSectionFooter("Tap any condition for symptoms, CIBRC (2025) & ICAR-IISR (2023) formulations, PHIs, and IPM steps.")

            Spacer(modifier = Modifier.height(30.dp))
            InsetSectionHeader("Odisha Varieties")
            InsetGroupCard {
                OdishaRegionalData.VARIETIES.forEachIndexed { idx, v ->
                    InsetKeyValueRow(
                        label = v.name,
                        value = "${v.durationDays} days · ${v.yieldTha}",
                        valueColor = c.accentText,
                        valueBold = true,
                    )
                    if (idx < OdishaRegionalData.VARIETIES.lastIndex) {
                        InsetDivider()
                    }
                }
            }

            Spacer(modifier = Modifier.height(30.dp))
            InsetSectionHeader("Regional Agronomy")
            InsetGroupCard {
                OdishaRegionalData.AGRONOMY_POINTS.forEachIndexed { idx, (k, v) ->
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 12.dp),
                        verticalArrangement = Arrangement.spacedBy(2.dp),
                    ) {
                        Text(
                            text = k,
                            style = MaterialTheme.typography.labelMedium,
                            color = c.labelSecondary,
                        )
                        Text(
                            text = v,
                            style = MaterialTheme.typography.bodyLarge,
                            color = c.label,
                        )
                    }
                    if (idx < OdishaRegionalData.AGRONOMY_POINTS.lastIndex) {
                        InsetDivider()
                    }
                }
            }

            Spacer(modifier = Modifier.height(30.dp))
            MandiEconomicsCard(
                snapshot = agriIntel.mandiSnapshot,
                isLoading = agriIntel.isMandiLoading,
                onRefresh = onRefreshMandi,
            )

            Spacer(modifier = Modifier.height(30.dp))
            InsetSectionHeader("Ganjam Reference Sites")
            InsetGroupCard {
                OdishaRegionalData.GANJAM_SITES.forEachIndexed { idx, site ->
                    InsetDisclosureRow(
                        title = site.name,
                        subtitle = site.coords,
                        trailingText = site.zone,
                        onClick = { selectedSite = site },
                    )
                    if (idx < OdishaRegionalData.GANJAM_SITES.lastIndex) {
                        InsetDivider()
                    }
                }
            }
            InsetSectionFooter(DiseaseCatalog.STATUTORY_DISCLAIMER)

            Spacer(modifier = Modifier.height(16.dp))
            Text(
                text = "Open-Meteo (CC BY 4.0) · NASA POWER · OGD India (Agmarknet) · GBIF",
                style = MaterialTheme.typography.labelSmall,
                color = c.labelTertiary,
                textAlign = TextAlign.Center,
                modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp),
            )
        }

        CollapsingInlineHeader(
            title = "Field Guide",
            visible = showInlineHeader,
            hazeState = hazeState,
            modifier = Modifier.align(Alignment.TopCenter),
        )
    }

    selectedDisease?.let { info ->
        DiseaseDetailSheet(
            info = info,
            gbifIntel = agriIntel.gbifByClass[info.key],
            isGbifLoading = agriIntel.gbifLoading.contains(info.key),
            onEnsureGbif = { force -> onEnsureGbifIntel(info.key, force) },
            onDismiss = { selectedDisease = null },
        )
    }

    selectedSite?.let { site ->
        GanjamSiteDetailSheet(
            site = site,
            weather = agriIntel.siteWeather[site.name],
            isWeatherLoading = agriIntel.siteWeatherLoading.contains(site.name),
            nasaBaseline = agriIntel.siteNasa[site.name],
            isNasaLoading = agriIntel.siteNasaLoading.contains(site.name),
            onEnsureIntel = { force -> onEnsureSiteIntel(site, force) },
            onDismiss = { selectedSite = null },
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GanjamSiteDetailSheet(
    site: GanjamSite,
    weather: AgroWeatherSnapshot? = null,
    isWeatherLoading: Boolean = false,
    nasaBaseline: NasaPowerBaseline? = null,
    isNasaLoading: Boolean = false,
    onEnsureIntel: (Boolean) -> Unit = {},
    onDismiss: () -> Unit,
) {
    val c = AppleTheme.colors
    LaunchedEffect(site.name) {
        onEnsureIntel(false)
    }
    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = false),
        containerColor = c.bgGrouped,
        dragHandle = { BottomSheetDefaults.DragHandle() },
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp)
                .padding(bottom = 32.dp),
            verticalArrangement = Arrangement.spacedBy(18.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = site.name,
                    style = MaterialTheme.typography.headlineSmall,
                    color = c.label,
                    modifier = Modifier.weight(1f),
                )
                TextButton(onClick = onDismiss) {
                    Text("Done", color = c.accentText, fontWeight = FontWeight.SemiBold)
                }
            }
            InsetGroupCard {
                InsetKeyValueRow("Block", site.block, valueColor = c.label)
                InsetDivider()
                InsetKeyValueRow("Coordinates", site.coords, valueColor = c.accentText, valueBold = true)
                InsetDivider()
                InsetKeyValueRow("Zone", site.zone, valueColor = c.label)
            }
            Column {
                Text("Soil & Rainfall", style = MaterialTheme.typography.labelMedium, color = c.labelSecondary)
                Spacer(modifier = Modifier.height(4.dp))
                Text(site.profile, style = MaterialTheme.typography.bodyLarge, color = c.label)
            }
            Column {
                Text("Source & Role", style = MaterialTheme.typography.labelMedium, color = c.labelSecondary)
                Spacer(modifier = Modifier.height(4.dp))
                Text(site.role, style = MaterialTheme.typography.bodyLarge, color = c.label)
            }
            FieldMicroclimateCard(
                weather = weather,
                isLoading = isWeatherLoading,
                errorMessage = "Microclimate unavailable offline for ${site.name}.",
                showLocationSelector = false,
                inSheet = true,
                onRefresh = { onEnsureIntel(true) },
            )
            NasaPowerBaselineCard(
                baseline = nasaBaseline,
                isLoading = isNasaLoading,
                inSheet = true,
                onRefresh = { onEnsureIntel(true) },
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DiseaseDetailSheet(
    info: DiseaseInfo,
    gbifIntel: GbifPathogenIntel? = null,
    isGbifLoading: Boolean = false,
    onEnsureGbif: (Boolean) -> Unit = {},
    onDismiss: () -> Unit,
) {
    val c = AppleTheme.colors
    val (sevBg, sevFg) = severityColors(info.severityLevel)
    LaunchedEffect(info.key) {
        onEnsureGbif(false)
    }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = false),
        containerColor = c.bgGrouped,
        dragHandle = { BottomSheetDefaults.DragHandle() },
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp)
                .padding(bottom = 32.dp),
            verticalArrangement = Arrangement.spacedBy(20.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    modifier = Modifier.weight(1f),
                ) {
                    CategoryIconBadge(info.causeGroup, info.severityLevel)
                    Column {
                        Text(
                            text = info.displayName,
                            style = MaterialTheme.typography.headlineSmall,
                            color = c.label,
                        )
                        Text(
                            text = info.pathogen,
                            style = MaterialTheme.typography.bodySmall,
                            fontStyle = FontStyle.Italic,
                            color = c.labelSecondary,
                        )
                    }
                }
                TextButton(onClick = onDismiss) {
                    Text("Done", color = c.accentText, fontWeight = FontWeight.SemiBold)
                }
            }

            InsetGroupCard {
                InsetKeyValueRow("Cause Group", info.causeGroup, valueColor = c.label)
                InsetDivider()
                InsetKeyValueRow("Severity", info.severityLabel, valueColor = sevFg, valueBold = true)
                InsetDivider()
                InsetKeyValueRow("Spread", info.spread, valueColor = c.labelSecondary)
            }

            if (info.labelNote != null) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(12.dp))
                        .background(sevBg)
                        .padding(14.dp),
                ) {
                    Text(
                        text = info.labelNote,
                        style = MaterialTheme.typography.bodyMedium,
                        color = sevFg,
                    )
                }
            }

            Column {
                InsetSectionHeader("Symptoms To Verify", inSheet = true)
                InsetGroupCard {
                    Text(
                        text = info.symptoms,
                        style = MaterialTheme.typography.bodyLarge,
                        color = c.label,
                        modifier = Modifier.padding(16.dp),
                    )
                }
            }

            GbifSurveillanceCard(
                intel = gbifIntel,
                isLoading = isGbifLoading,
                onRefresh = { onEnsureGbif(true) },
            )

            Column {
                InsetSectionHeader("Management Options", inSheet = true)
                InsetGroupCard {
                    info.options.forEachIndexed { idx, opt ->
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = 16.dp, vertical = 12.dp),
                            verticalArrangement = Arrangement.spacedBy(3.dp),
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.Top,
                            ) {
                                Text(
                                    text = opt.formulation,
                                    style = MaterialTheme.typography.bodyLarge,
                                    fontWeight = FontWeight.SemiBold,
                                    color = c.label,
                                    modifier = Modifier.weight(1f),
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                Text(
                                    text = if (opt.phi == "—" || opt.phi == "Check label" || opt.phi == "Seed stage") {
                                        opt.phi
                                    } else {
                                        "PHI ${opt.phi}"
                                    },
                                    style = MaterialTheme.typography.labelSmall,
                                    color = c.labelSecondary,
                                )
                            }
                            Text(opt.rate, style = MaterialTheme.typography.bodyMedium, color = c.label)
                            Text("${opt.role} · ${opt.source}", style = MaterialTheme.typography.labelSmall, color = c.labelSecondary)
                        }
                        if (idx < info.options.lastIndex) {
                            InsetDivider()
                        }
                    }
                }
                InsetSectionFooter(DiseaseCatalog.STATUTORY_DISCLAIMER)
            }

            Column {
                InsetSectionHeader("Prevention & IPM", inSheet = true)
                InsetGroupCard {
                    info.mitigationTips.forEachIndexed { idx, tip ->
                        Text(
                            text = tip,
                            style = MaterialTheme.typography.bodyLarge,
                            color = c.label,
                            modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
                        )
                        if (idx < info.mitigationTips.lastIndex) {
                            InsetDivider()
                        }
                    }
                }
            }
        }
    }
}
