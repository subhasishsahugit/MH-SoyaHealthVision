package com.mhsoy2.diagnose.ui.diagnose

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.MyLocation
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.mhsoy2.diagnose.data.remote.AgriIntelLogic
import com.mhsoy2.diagnose.data.remote.AgroWeatherSnapshot
import com.mhsoy2.diagnose.data.remote.FieldLocation
import com.mhsoy2.diagnose.data.remote.FungalPressureLevel
import com.mhsoy2.diagnose.data.remote.GbifPathogenIntel
import com.mhsoy2.diagnose.data.remote.MandiSnapshot
import com.mhsoy2.diagnose.data.remote.NasaPowerBaseline
import com.mhsoy2.diagnose.data.remote.SprayRiskLevel
import com.mhsoy2.diagnose.ui.theme.AppleTheme
import java.util.Locale

@Composable
fun ShimmerPlaceholderPill(
    width: Dp,
    height: Dp = 14.dp,
    modifier: Modifier = Modifier,
) {
    val c = AppleTheme.colors
    val reducedMotion = AppleTheme.reducedMotion
    val alpha = if (reducedMotion) {
        0.55f
    } else {
        val inf = rememberInfiniteTransition(label = "shimmer")
        val a by inf.animateFloat(
            initialValue = 0.35f,
            targetValue = 0.78f,
            animationSpec = infiniteRepeatable(
                animation = tween(durationMillis = 850),
                repeatMode = RepeatMode.Reverse,
            ),
            label = "shimmer_a",
        )
        a
    }
    Box(
        modifier = modifier
            .width(width)
            .height(height)
            .clip(CircleShape)
            .background(c.fillControl.copy(alpha = alpha)),
    )
}

@Composable
fun StatusPill(
    label: String,
    bgColor: Color,
    fgColor: Color,
    modifier: Modifier = Modifier,
) {
    Box(
        modifier = modifier
            .clip(CircleShape)
            .background(bgColor)
            .padding(horizontal = 10.dp, vertical = 4.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelSmall,
            fontWeight = FontWeight.SemiBold,
            color = fgColor,
            maxLines = 1,
        )
    }
}

@Composable
fun SectionHeaderWithRefresh(
    title: String,
    inSheet: Boolean = false,
    onRefresh: () -> Unit,
    refreshLabel: String = "Refresh $title",
) {
    val c = AppleTheme.colors
    val haptic = LocalHapticFeedback.current
    val src = remember { MutableInteractionSource() }
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        InsetSectionHeader(
            title = title,
            inSheet = inSheet,
            modifier = Modifier.weight(1f),
        )
        Box(
            modifier = Modifier
                .size(44.dp)
                .applePressScale(src, targetScale = 0.92f)
                .semantics {
                    role = Role.Button
                    contentDescription = refreshLabel
                }
                .clickable(interactionSource = src, indication = null) {
                    haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                    onRefresh()
                },
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                imageVector = Icons.Rounded.Refresh,
                contentDescription = null,
                tint = c.accentText,
                modifier = Modifier.size(19.dp),
            )
        }
    }
}

@Composable
private fun LocationChip(
    label: String,
    selected: Boolean,
    showGpsIcon: Boolean = false,
    onClick: () -> Unit,
) {
    val c = AppleTheme.colors
    val haptic = LocalHapticFeedback.current
    val src = remember { MutableInteractionSource() }
    Box(
        modifier = Modifier
            .heightIn(min = 44.dp)
            .applePressScale(src, targetScale = 0.96f)
            .semantics {
                role = Role.Tab
                this.selected = selected
            }
            .clickable(interactionSource = src, indication = null) {
                haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                onClick()
            },
        contentAlignment = Alignment.Center,
    ) {
        Row(
            modifier = Modifier
                .clip(CircleShape)
                .background(if (selected) c.accentTint else c.fillControl)
                .padding(horizontal = 12.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            if (showGpsIcon) {
                Icon(
                    imageVector = Icons.Rounded.MyLocation,
                    contentDescription = null,
                    tint = if (selected) c.accentText else c.labelSecondary,
                    modifier = Modifier.size(13.dp),
                )
            }
            Text(
                text = label,
                style = MaterialTheme.typography.labelSmall,
                fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                color = if (selected) c.accentText else c.labelSecondary,
                maxLines = 1,
            )
        }
    }
}

@Composable
fun FieldMicroclimateCard(
    weather: AgroWeatherSnapshot?,
    isLoading: Boolean,
    errorMessage: String?,
    activeLocation: FieldLocation? = null,
    showLocationSelector: Boolean = true,
    inSheet: Boolean = false,
    onSelectGanjamHq: (() -> Unit)? = null,
    onRequestCoarseGps: (() -> Unit)? = null,
    onRefresh: () -> Unit,
) {
    val c = AppleTheme.colors
    val reducedMotion = AppleTheme.reducedMotion
    val contentSpec = if (reducedMotion) {
        snap<Float>()
    } else {
        spring(dampingRatio = Spring.DampingRatioNoBouncy, stiffness = Spring.StiffnessMediumLow)
    }

    Column {
        SectionHeaderWithRefresh(
            title = if (inSheet) "Live Microclimate" else "Field Microclimate & Spray Window",
            inSheet = inSheet,
            onRefresh = onRefresh,
            refreshLabel = "Refresh weather and spray window",
        )

        if (showLocationSelector && activeLocation != null && onSelectGanjamHq != null && onRequestCoarseGps != null) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(bottom = 4.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                LocationChip(
                    label = "Ganjam HQ",
                    selected = !activeLocation.isGps,
                    onClick = onSelectGanjamHq,
                )
                LocationChip(
                    label = if (activeLocation.isGps) "Field GPS" else "Use GPS",
                    selected = activeLocation.isGps,
                    showGpsIcon = true,
                    onClick = onRequestCoarseGps,
                )
            }
        }

        InsetGroupCard {
            AnimatedContent(
                targetState = Triple(weather != null, isLoading, weather?.updatedAtEpochMs ?: 0L),
                transitionSpec = { fadeIn(contentSpec) togetherWith fadeOut(contentSpec) },
                label = "weather_card_content",
            ) { (hasData, loading, _) ->
                if (!hasData && loading) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 14.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                        ) {
                            ShimmerPlaceholderPill(124.dp, 22.dp)
                            ShimmerPlaceholderPill(72.dp, 22.dp)
                        }
                        ShimmerPlaceholderPill(210.dp, 13.dp)
                        ShimmerPlaceholderPill(168.dp, 13.dp)
                        ShimmerPlaceholderPill(148.dp, 13.dp)
                    }
                } else if (weather == null) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 14.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Text(
                            text = errorMessage ?: "Microclimate unavailable offline.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = c.labelSecondary,
                        )
                        Text(
                            text = "Tap refresh when connected to load 6-hour spray guidance.",
                            style = MaterialTheme.typography.bodySmall,
                            color = c.labelTertiary,
                        )
                    }
                } else {
                    val (sprayBg, sprayFg) = when (weather.sprayRisk) {
                        SprayRiskLevel.SAFE -> c.signalGreenBg to c.signalGreenFg
                        SprayRiskLevel.CAUTION -> c.signalAmberBg to c.signalAmberFg
                        SprayRiskLevel.UNSAFE -> c.signalRedBg to c.signalRedFg
                    }
                    val fungalFg = when (weather.fungalPressure) {
                        FungalPressureLevel.LOW -> c.signalGreenFg
                        FungalPressureLevel.MODERATE -> c.signalAmberFg
                        FungalPressureLevel.HIGH -> c.signalRedFg
                    }

                    Column {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = 16.dp, vertical = 13.dp),
                            verticalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Text(
                                    text = "6h Spray Window",
                                    style = MaterialTheme.typography.titleMedium,
                                    color = c.label,
                                )
                                StatusPill(
                                    label = weather.sprayRisk.label,
                                    bgColor = sprayBg,
                                    fgColor = sprayFg,
                                )
                            }
                            Text(
                                text = weather.sprayAdvice,
                                style = MaterialTheme.typography.bodySmall,
                                color = c.labelSecondary,
                            )
                        }
                        InsetDivider()
                        InsetKeyValueRow(
                            label = "Temp · Humidity",
                            value = "${String.format(Locale.US, "%.1f", weather.tempC)} °C · ${weather.humidityPct}% RH",
                            valueColor = c.label,
                            valueBold = true,
                        )
                        InsetDivider()
                        InsetKeyValueRow(
                            label = "6h Rain Risk · Wind",
                            value = "${weather.maxRainProb6hPct}% · ${String.format(Locale.US, "%.0f", weather.maxWind6hKmh)} km/h",
                            valueColor = c.labelSecondary,
                        )
                        if (weather.soilMoisture0to7 != null || weather.soilTemp0cmC != null) {
                            InsetDivider()
                            val moistText = weather.soilMoisture0to7?.let { String.format(Locale.US, "%.2f m³/m³", it) } ?: "—"
                            val soilTText = weather.soilTemp0cmC?.let { String.format(Locale.US, "%.1f °C", it) } ?: "—"
                            InsetKeyValueRow(
                                label = "Topsoil (0–7 cm)",
                                value = "$moistText · $soilTText",
                                valueColor = c.labelSecondary,
                            )
                        }
                        InsetDivider()
                        InsetKeyValueRow(
                            label = "Fungal Pressure (24h)",
                            value = "${weather.fungalPressure.label} · ${weather.meanHumidity24hPct}% avg",
                            valueColor = fungalFg,
                            valueBold = true,
                        )
                    }
                }
            }
        }

        val statusText = when {
            weather == null -> "Open-Meteo (CC BY 4.0) · Offline"
            weather.isCached -> "Updated ${AgriIntelLogic.relativeTimeLabel(weather.updatedAtEpochMs)} · Cached · ${weather.locationLabel} · Open-Meteo (CC BY 4.0)"
            else -> "Updated ${AgriIntelLogic.relativeTimeLabel(weather.updatedAtEpochMs)} · Live · ${weather.locationLabel} · Open-Meteo (CC BY 4.0)"
        }
        InsetSectionFooter(statusText)
    }
}

@Composable
fun NasaPowerBaselineCard(
    baseline: NasaPowerBaseline?,
    isLoading: Boolean,
    title: String = "Agro-Satellite Baseline (NASA POWER)",
    inSheet: Boolean = false,
    onRefresh: () -> Unit,
) {
    val c = AppleTheme.colors
    Column {
        SectionHeaderWithRefresh(
            title = title,
            inSheet = inSheet,
            onRefresh = onRefresh,
            refreshLabel = "Refresh NASA POWER baseline",
        )
        InsetGroupCard {
            if (baseline == null && isLoading) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 14.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    ShimmerPlaceholderPill(180.dp, 13.dp)
                    ShimmerPlaceholderPill(150.dp, 13.dp)
                    ShimmerPlaceholderPill(165.dp, 13.dp)
                }
            } else if (baseline == null) {
                Text(
                    text = "Satellite baseline unavailable offline. Tap refresh when connected.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = c.labelSecondary,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 14.dp),
                )
            } else {
                InsetKeyValueRow(
                    label = "Solar Irradiance",
                    value = "${String.format(Locale.US, "%.2f", baseline.meanIrradiance)} ${baseline.irradianceUnit}",
                    valueColor = c.accentText,
                    valueBold = true,
                )
                InsetDivider()
                InsetKeyValueRow(
                    label = "Dew Point Depression",
                    value = "${String.format(Locale.US, "%.1f", baseline.dewPointDepressionC)} °C",
                    valueColor = c.label,
                )
                InsetDivider()
                InsetKeyValueRow(
                    label = "Mean Temp / Dew Pt",
                    value = "${String.format(Locale.US, "%.1f", baseline.meanTempC)}° / ${String.format(Locale.US, "%.1f", baseline.meanDewPointC)}°C",
                    valueColor = c.labelSecondary,
                )
                InsetDivider()
                InsetKeyValueRow(
                    label = "Satellite Rainfall Avg",
                    value = "${String.format(Locale.US, "%.2f", baseline.meanRainMmDay)} mm/day",
                    valueColor = c.labelSecondary,
                )
            }
        }
        val footer = if (baseline == null) {
            "NASA POWER AG 14-day window (lag-adjusted by 4 days)."
        } else {
            val tag = if (baseline.isCached) "Cached" else "Live"
            "${baseline.startDate} to ${baseline.endDate} (${baseline.validDays}d) · $tag · Updated ${AgriIntelLogic.relativeTimeLabel(baseline.updatedAtEpochMs)}"
        }
        InsetSectionFooter(footer)
    }
}

@Composable
fun MandiEconomicsCard(
    snapshot: MandiSnapshot,
    isLoading: Boolean,
    onRefresh: () -> Unit,
) {
    val c = AppleTheme.colors
    Column {
        SectionHeaderWithRefresh(
            title = "Soybean Market & Treatment Economics",
            onRefresh = onRefresh,
            refreshLabel = "Refresh soybean mandi prices",
        )
        InsetGroupCard {
            if (isLoading && snapshot.rows.isEmpty()) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 14.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    ShimmerPlaceholderPill(190.dp, 14.dp)
                    ShimmerPlaceholderPill(140.dp, 12.dp)
                }
            } else {
                val badgeBg = if (snapshot.isLiveFeed) c.signalGreenBg else c.signalBlueBg
                val badgeFg = if (snapshot.isLiveFeed) c.signalGreenFg else c.signalBlueFg
                val badgeLabel = when {
                    snapshot.isLiveFeed && snapshot.isCached -> "Agmarknet · Cached"
                    snapshot.isLiveFeed -> "Agmarknet · Live"
                    else -> "MSP / Reference"
                }

                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 11.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "Rates in ₹ / quintal",
                        style = MaterialTheme.typography.labelMedium,
                        color = c.labelSecondary,
                    )
                    StatusPill(label = badgeLabel, bgColor = badgeBg, fgColor = badgeFg)
                }
                InsetDivider(startInset = 0.dp)

                snapshot.rows.forEachIndexed { idx, row ->
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 52.dp)
                            .padding(horizontal = 16.dp, vertical = 11.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = "${row.market}, ${row.state}",
                                style = MaterialTheme.typography.bodyLarge,
                                fontWeight = FontWeight.Medium,
                                color = c.label,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                            Text(
                                text = if (row.arrivalDate.isBlank() || row.variety.contains(row.arrivalDate, ignoreCase = true)) {
                                    row.variety
                                } else {
                                    "${row.variety} · ${row.arrivalDate}"
                                },
                                style = MaterialTheme.typography.bodySmall,
                                color = c.labelSecondary,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        }
                        Spacer(modifier = Modifier.width(12.dp))
                        Column(horizontalAlignment = Alignment.End) {
                            Text(
                                text = AgriIntelLogic.formatInr(row.modalPrice),
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.SemiBold,
                                color = c.accentText,
                            )
                            Text(
                                text = if (row.minPrice == row.maxPrice) {
                                    if (row.isReference) "Statutory / Ref" else "Fixed quote"
                                } else {
                                    "${AgriIntelLogic.formatInr(row.minPrice)}–${AgriIntelLogic.formatInr(row.maxPrice)}"
                                },
                                style = MaterialTheme.typography.labelSmall,
                                color = c.labelSecondary,
                            )
                        }
                    }
                    if (idx < snapshot.rows.lastIndex) InsetDivider()
                }
            }
        }
        val tsPart = if (snapshot.updatedAtEpochMs > 0L) {
            " · Updated ${AgriIntelLogic.relativeTimeLabel(snapshot.updatedAtEpochMs)}"
        } else {
            ""
        }
        InsetSectionFooter("${snapshot.note}$tsPart")
    }
}

@Composable
fun GbifSurveillanceCard(
    intel: GbifPathogenIntel?,
    isLoading: Boolean,
    onRefresh: () -> Unit,
) {
    val c = AppleTheme.colors
    Column {
        SectionHeaderWithRefresh(
            title = "Pathogen Taxonomy & Surveillance (GBIF)",
            inSheet = true,
            onRefresh = onRefresh,
            refreshLabel = "Refresh GBIF taxonomy and occurrences",
        )
        InsetGroupCard {
            if (intel == null && isLoading) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 14.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    ShimmerPlaceholderPill(185.dp, 14.dp)
                    ShimmerPlaceholderPill(140.dp, 13.dp)
                    ShimmerPlaceholderPill(160.dp, 13.dp)
                }
            } else if (intel == null) {
                Text(
                    text = "GBIF biodiversity record unavailable offline. Tap refresh when connected.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = c.labelSecondary,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 14.dp),
                )
            } else {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 12.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                    Text(
                        text = intel.scientificName,
                        style = MaterialTheme.typography.bodyLarge,
                        fontStyle = FontStyle.Italic,
                        fontWeight = FontWeight.SemiBold,
                        color = c.label,
                    )
                    Text(
                        text = "${intel.kingdom} · Family ${intel.family} · ${intel.taxonomicStatus}",
                        style = MaterialTheme.typography.bodySmall,
                        color = c.labelSecondary,
                    )
                }
                InsetDivider()
                InsetKeyValueRow(
                    label = if (intel.isHostPlant) "Verified India Crop Records" else "Verified India Sightings",
                    value = intel.indiaOccurrences?.let { String.format(Locale.US, "%,d", it) } ?: "—",
                    valueColor = c.accentText,
                    valueBold = true,
                )
                InsetDivider()
                InsetKeyValueRow(
                    label = "Global GBIF Records",
                    value = intel.globalOccurrences?.let { String.format(Locale.US, "%,d", it) } ?: "—",
                    valueColor = c.label,
                )
                if (intel.contextNote != null) {
                    InsetDivider()
                    Text(
                        text = intel.contextNote,
                        style = MaterialTheme.typography.bodySmall,
                        color = c.labelSecondary,
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 10.dp),
                    )
                }
            }
        }
        val footer = if (intel == null) {
            "GBIF Backbone Taxonomy & occurrence search (zero key required)."
        } else {
            val tag = if (intel.isCached) "Cached" else "Live"
            "GBIF taxonKey ${intel.usageKey ?: "unmatched"} · $tag · Updated ${AgriIntelLogic.relativeTimeLabel(intel.updatedAtEpochMs)}"
        }
        InsetSectionFooter(footer)
    }
}
