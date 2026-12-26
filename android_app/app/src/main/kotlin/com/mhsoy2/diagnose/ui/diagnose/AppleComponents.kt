package com.mhsoy2.diagnose.ui.diagnose

import android.os.Build
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.spring
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.BugReport
import androidx.compose.material.icons.rounded.ChevronRight
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.Coronavirus
import androidx.compose.material.icons.rounded.Grain
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material.icons.rounded.Spa
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.composed
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import com.mhsoy2.diagnose.data.remote.AgriIntelLogic
import com.mhsoy2.diagnose.data.remote.GbifPathogenIntel
import com.mhsoy2.diagnose.data.remote.MandiRateRow
import com.mhsoy2.diagnose.model.DiseaseCatalog
import com.mhsoy2.diagnose.model.DiseaseInfo
import com.mhsoy2.diagnose.model.GanjamSite
import com.mhsoy2.diagnose.model.OdishaRegionalData
import com.mhsoy2.diagnose.model.SeverityLevel
import com.mhsoy2.diagnose.ui.theme.AppleTheme
import dev.chrisbanes.haze.HazeState
import dev.chrisbanes.haze.HazeStyle
import dev.chrisbanes.haze.HazeTint
import dev.chrisbanes.haze.hazeEffect
import kotlinx.coroutines.yield

/**
 * iOS 26 / Liquid Glass building blocks implementing apple-ios26 + emilkowalski + apple-style-ui:
 * - Instant scale(0.97) press spring on pointer-down (never blocking input)
 * - Liquid Glass specular top-rim border strictly for floating functional chrome
 * - Single-separation Inset Grouped cards (pure surface shift, no stacked border+shadow)
 * - Hairline 0.5dp separators aligned to leading text edge
 */

fun Modifier.applePressScale(
    interactionSource: MutableInteractionSource,
    targetScale: Float = 0.97f,
): Modifier = composed {
    val reducedMotion = AppleTheme.reducedMotion
    val pressed by interactionSource.collectIsPressedAsState()
    val scale by animateFloatAsState(
        targetValue = if (pressed && !reducedMotion) targetScale else 1f,
        animationSpec = if (reducedMotion) {
            snap()
        } else {
            spring(
                dampingRatio = Spring.DampingRatioNoBouncy,
                stiffness = Spring.StiffnessHigh,
            )
        },
        label = "apple_press_scale",
    )
    graphicsLayer {
        scaleX = scale
        scaleY = scale
    }
}

@Composable
fun rememberDockMinimizeObserver(
    scrollState: ScrollState,
    onMinimizedChange: (Boolean) -> Unit,
    topResetThreshold: Dp = 16.dp,
    collapseMinOffset: Dp = 72.dp,
    hysteresisDelta: Dp = 10.dp,
) {
    val density = LocalDensity.current
    val topResetPx = with(density) { topResetThreshold.roundToPx() }
    val collapseMinPx = with(density) { collapseMinOffset.roundToPx() }
    val deltaPx = with(density) { hysteresisDelta.roundToPx() }
    val currentCallback by rememberUpdatedState(onMinimizedChange)

    LaunchedEffect(scrollState, topResetPx, collapseMinPx, deltaPx) {
        var anchor = scrollState.value
        snapshotFlow { scrollState.value }.collect { cur ->
            when {
                cur <= topResetPx -> {
                    currentCallback(false)
                    anchor = cur
                }
                cur - anchor > deltaPx -> {
                    if (cur >= collapseMinPx) {
                        currentCallback(true)
                    }
                    anchor = cur
                }
                anchor - cur > deltaPx -> {
                    currentCallback(false)
                    anchor = cur
                }
            }
        }
    }
}

@Composable
fun Modifier.liquidGlassChrome(
    shape: Shape,
    hazeState: HazeState? = null,
): Modifier {
    val c = AppleTheme.colors
    val reducedMotion = AppleTheme.reducedMotion
    val canBlur = hazeState != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S && !reducedMotion
    val topHighlight = if (c.isDark) Color.White.copy(alpha = 0.22f) else Color.White.copy(alpha = 0.72f)
    val midRim = if (c.isDark) Color.White.copy(alpha = 0.08f) else Color.Black.copy(alpha = 0.08f)
    val botRim = if (c.isDark) Color.White.copy(alpha = 0.14f) else Color.Black.copy(alpha = 0.12f)
    val base = this
        .shadow(
            elevation = if (c.isDark) 6.dp else 14.dp,
            shape = shape,
            ambientColor = Color.Black.copy(alpha = if (c.isDark) 0.45f else 0.10f),
            spotColor = Color.Black.copy(alpha = if (c.isDark) 0.55f else 0.14f),
        )
        .clip(shape)
    val surface = if (canBlur) {
        val style = remember(c.bgGrouped, c.floatingBarBg) {
            HazeStyle(
                backgroundColor = c.bgGrouped,
                tint = HazeTint(c.floatingBarBg),
                blurRadius = 24.dp,
                noiseFactor = 0.04f,
            )
        }
        base.hazeEffect(state = hazeState, style = style) {
            blurEnabled = true
            fallbackTint = HazeTint(c.floatingBarBgFallback)
        }
    } else {
        base.background(c.floatingBarBgFallback)
    }
    return surface.border(
        width = 0.75.dp,
        brush = Brush.verticalGradient(
            0.0f to topHighlight,
            0.45f to midRim,
            1.0f to botRim,
        ),
        shape = shape,
    )
}

@Composable
fun CollapsingInlineHeader(
    title: String,
    visible: Boolean,
    hazeState: HazeState? = null,
    trailing: (@Composable () -> Unit)? = null,
    modifier: Modifier = Modifier,
) {
    val c = AppleTheme.colors
    val reducedMotion = AppleTheme.reducedMotion
    val canBlur = hazeState != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S && !reducedMotion
    val animSpec = if (reducedMotion) {
        snap()
    } else {
        spring<Float>(dampingRatio = Spring.DampingRatioNoBouncy, stiffness = Spring.StiffnessMedium)
    }
    val headerModifier = if (canBlur) {
        val style = remember(c.bgGrouped, c.headerGlassBg) {
            HazeStyle(
                backgroundColor = c.bgGrouped,
                tint = HazeTint(c.headerGlassBg),
                blurRadius = 24.dp,
                noiseFactor = 0.03f,
            )
        }
        Modifier
            .fillMaxWidth()
            .hazeEffect(state = hazeState, style = style) {
                blurEnabled = true
                fallbackTint = HazeTint(c.headerGlassBgFallback)
            }
            .statusBarsPadding()
    } else {
        Modifier
            .fillMaxWidth()
            .background(c.headerGlassBgFallback)
            .statusBarsPadding()
    }
    AnimatedVisibility(
        visible = visible,
        enter = fadeIn(animSpec),
        exit = fadeOut(animSpec),
        modifier = modifier,
    ) {
        Column(modifier = headerModifier) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(44.dp)
                    .padding(horizontal = 16.dp),
            ) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleLarge,
                    color = c.label,
                    modifier = Modifier.align(Alignment.Center),
                )
                if (trailing != null) {
                    Box(modifier = Modifier.align(Alignment.CenterEnd)) {
                        trailing()
                    }
                }
            }
            HorizontalDivider(thickness = 0.5.dp, color = c.separator)
        }
    }
}

@Composable
fun InsetSectionHeader(
    title: String,
    modifier: Modifier = Modifier,
    inSheet: Boolean = false,
) {
    val c = AppleTheme.colors
    Text(
        text = title,
        style = if (inSheet) MaterialTheme.typography.titleSmall else MaterialTheme.typography.headlineSmall,
        color = if (inSheet) c.labelSecondary else c.label,
        modifier = modifier.padding(start = 4.dp, end = 4.dp, bottom = if (inSheet) 8.dp else 10.dp),
    )
}

@Composable
fun InsetSectionFooter(
    text: String,
    modifier: Modifier = Modifier,
) {
    Text(
        text = text,
        style = MaterialTheme.typography.bodySmall,
        color = AppleTheme.colors.labelSecondary,
        modifier = modifier.padding(start = 16.dp, end = 16.dp, top = 8.dp),
    )
}

@Composable
fun InsetGroupCard(
    modifier: Modifier = Modifier,
    content: @Composable ColumnScope.() -> Unit,
) {
    // Single separation: pure background shift (#FFFFFF on #F2F2F7; #1C1C1E on #000000)
    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .background(AppleTheme.colors.bgCell),
        content = content,
    )
}

@Composable
fun InsetDivider(
    startInset: Dp = 16.dp,
) {
    HorizontalDivider(
        modifier = Modifier.padding(start = startInset),
        thickness = 0.5.dp,
        color = AppleTheme.colors.separator,
    )
}

@Composable
fun InsetKeyValueRow(
    label: String,
    value: String,
    modifier: Modifier = Modifier,
    valueColor: Color = AppleTheme.colors.labelSecondary,
    valueBold: Boolean = false,
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .heightIn(min = 44.dp)
            .padding(horizontal = 16.dp, vertical = 11.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyLarge,
            color = AppleTheme.colors.label,
            modifier = Modifier.weight(1f),
        )
        Spacer(modifier = Modifier.width(12.dp))
        Text(
            text = value,
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = if (valueBold) FontWeight.SemiBold else FontWeight.Normal,
            color = valueColor,
            textAlign = androidx.compose.ui.text.style.TextAlign.End,
        )
    }
}

@Composable
fun InsetDisclosureRow(
    title: String,
    subtitle: String? = null,
    trailingText: String? = null,
    leadingContent: (@Composable () -> Unit)? = null,
    onClick: () -> Unit,
) {
    val src = remember { MutableInteractionSource() }
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 48.dp)
            .applePressScale(src, targetScale = 0.985f)
            .clickable(interactionSource = src, indication = null, onClick = onClick)
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (leadingContent != null) {
            leadingContent()
            Spacer(modifier = Modifier.width(12.dp))
        }
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = title,
                style = MaterialTheme.typography.bodyLarge,
                color = AppleTheme.colors.label,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
            if (!subtitle.isNullOrBlank()) {
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = AppleTheme.colors.labelSecondary,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
        if (!trailingText.isNullOrBlank()) {
            Spacer(modifier = Modifier.width(8.dp))
            Text(
                text = trailingText,
                style = MaterialTheme.typography.bodyMedium,
                color = AppleTheme.colors.labelSecondary,
            )
        }
        Spacer(modifier = Modifier.width(4.dp))
        Icon(
            imageVector = Icons.Rounded.ChevronRight,
            contentDescription = null,
            tint = AppleTheme.colors.labelTertiary,
            modifier = Modifier.size(20.dp),
        )
    }
}

@Composable
fun AppleSegmentedControl(
    items: List<String>,
    selectedIndex: Int,
    onSelected: (Int) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    val c = AppleTheme.colors
    val reducedMotion = AppleTheme.reducedMotion
    val haptic = LocalHapticFeedback.current
    val safeIndex = selectedIndex.coerceIn(0, (items.size - 1).coerceAtLeast(0))

    BoxWithConstraints(
        modifier = modifier
            .fillMaxWidth()
            .height(44.dp),
        contentAlignment = Alignment.Center,
    ) {
        val trackWidth = maxWidth - 4.dp
        val segWidth = trackWidth / items.size.coerceAtLeast(1)
        val thumbOffset by animateDpAsState(
            targetValue = segWidth * safeIndex,
            animationSpec = if (reducedMotion) {
                snap()
            } else {
                spring(
                    dampingRatio = Spring.DampingRatioNoBouncy,
                    stiffness = Spring.StiffnessMediumLow,
                )
            },
            label = "seg_thumb",
        )

        // Visual 38dp track centered inside 44dp physical touch wrapper
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(38.dp)
                .clip(RoundedCornerShape(10.dp))
                .background(c.fillControl)
                .padding(2.dp),
        ) {
            // Concentric inner thumb: outer 10dp - padding 2dp = 8dp
            Box(
                modifier = Modifier
                    .offset { IntOffset(thumbOffset.roundToPx(), 0) }
                    .width(segWidth)
                    .fillMaxHeight()
                    .shadow(
                        elevation = if (c.isDark) 0.dp else 1.5.dp,
                        shape = RoundedCornerShape(8.dp),
                        ambientColor = Color.Black.copy(alpha = 0.08f),
                        spotColor = Color.Black.copy(alpha = 0.12f),
                    )
                    .clip(RoundedCornerShape(8.dp))
                    .background(c.thumbBg),
            )
        }

        Row(
            modifier = Modifier
                .fillMaxSize()
                .padding(horizontal = 2.dp),
        ) {
            items.forEachIndexed { idx, label ->
                val isSelected = idx == safeIndex
                val segSrc = remember { MutableInteractionSource() }
                Box(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxHeight()
                        .applePressScale(segSrc, targetScale = 0.97f)
                        .semantics {
                            role = Role.Tab
                            selected = isSelected
                        }
                        .clickable(
                            enabled = enabled,
                            indication = null,
                            interactionSource = segSrc,
                        ) {
                            if (idx != safeIndex) {
                                haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                            }
                            onSelected(idx)
                        },
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        text = label,
                        style = MaterialTheme.typography.bodySmall,
                        fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Medium,
                        color = if (isSelected) c.label else c.labelSecondary,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
        }
    }
}

@Composable
fun CategoryIconBadge(
    causeGroup: String,
    severity: SeverityLevel,
) {
    val (bg, fg) = severityColors(severity)
    val icon: ImageVector = when {
        causeGroup.startsWith("Fungal", ignoreCase = true) -> Icons.Rounded.Grain
        causeGroup.startsWith("Viral", ignoreCase = true) -> Icons.Rounded.Coronavirus
        causeGroup.startsWith("Insect", ignoreCase = true) -> Icons.Rounded.BugReport
        else -> Icons.Rounded.Spa
    }
    Box(
        modifier = Modifier
            .size(32.dp)
            .clip(RoundedCornerShape(8.dp))
            .background(bg),
        contentAlignment = Alignment.Center,
    ) {
        Icon(
            imageVector = icon,
            contentDescription = causeGroup,
            tint = fg,
            modifier = Modifier.size(18.dp),
        )
    }
}

@Composable
fun severityColors(level: SeverityLevel): Pair<Color, Color> {
    val c = AppleTheme.colors
    return when (level) {
        SeverityLevel.NONE -> c.signalGreenBg to c.signalGreenFg
        SeverityLevel.MODERATE -> c.signalAmberBg to c.signalAmberFg
        SeverityLevel.HIGH -> c.signalOrangeBg to c.signalOrangeFg
        SeverityLevel.CRITICAL -> c.signalRedBg to c.signalRedFg
    }
}

fun confidenceBandLabel(confidence: Float): String = when {
    confidence >= 0.80f -> "High Confidence"
    confidence >= 0.55f -> "Moderate Confidence"
    else -> "Low Confidence — Verify"
}

/**
 * Detached Search Circle target sheet — searches all 6 diseases, causal agents,
 * CIBRC formulations, Odisha varieties, and Ganjam reference sites offline.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GlobalSearchSheet(
    mandiRows: List<MandiRateRow> = emptyList(),
    gbifByClass: Map<String, GbifPathogenIntel> = emptyMap(),
    onDismiss: () -> Unit,
    onSelectDisease: (DiseaseInfo) -> Unit,
    onSelectSite: (GanjamSite) -> Unit,
) {
    val c = AppleTheme.colors
    var query by remember { mutableStateOf("") }
    val q = query.trim().lowercase()
    val focusRequester = remember { FocusRequester() }
    LaunchedEffect(Unit) {
        yield()
        runCatching { focusRequester.requestFocus() }
    }

    val matchedDiseases = remember(q, gbifByClass) {
        DiseaseCatalog.ORDERED_GUIDE_CLASSES.map { DiseaseCatalog.infoFor(it) }.filter { d ->
            val spec = AgriIntelLogic.pathogenSpecForClass(d.key)
            val gbif = gbifByClass[d.key]
            q.isEmpty() ||
                d.displayName.lowercase().contains(q) ||
                d.pathogen.lowercase().contains(q) ||
                spec.scientificName.lowercase().contains(q) ||
                (gbif?.scientificName?.lowercase()?.contains(q) == true) ||
                (gbif?.family?.lowercase()?.contains(q) == true) ||
                d.causeGroup.lowercase().contains(q) ||
                d.options.any { it.formulation.lowercase().contains(q) || it.source.lowercase().contains(q) }
        }
    }
    val matchedMandi = remember(q, mandiRows) {
        mandiRows.filter { m ->
            q.isNotEmpty() && (
                m.market.lowercase().contains(q) ||
                    m.state.lowercase().contains(q) ||
                    m.district.lowercase().contains(q) ||
                    m.variety.lowercase().contains(q) ||
                    m.commodity.lowercase().contains(q) ||
                    "mandi".contains(q) ||
                    "msp".contains(q) ||
                    "price".contains(q)
                )
        }
    }
    val matchedSites = remember(q) {
        OdishaRegionalData.GANJAM_SITES.filter { s ->
            q.isNotEmpty() && (
                s.name.lowercase().contains(q) ||
                    s.block.lowercase().contains(q) ||
                    s.profile.lowercase().contains(q) ||
                    s.role.lowercase().contains(q)
                )
        }
    }
    val matchedVarieties = remember(q) {
        OdishaRegionalData.VARIETIES.filter { v ->
            q.isNotEmpty() && v.name.lowercase().contains(q)
        }
    }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = c.bgGrouped,
        dragHandle = { BottomSheetDefaults.DragHandle() },
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .imePadding()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp)
                .padding(bottom = 32.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text("Search", style = MaterialTheme.typography.headlineMedium, color = c.label)
                TextButton(onClick = onDismiss) {
                    Text("Done", color = c.accentText, fontWeight = FontWeight.SemiBold)
                }
            }

            // Native-style iOS Search Field
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(44.dp)
                    .clip(RoundedCornerShape(12.dp))
                    .background(c.fillControl)
                    .padding(horizontal = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(
                    imageVector = Icons.Rounded.Search,
                    contentDescription = null,
                    tint = c.labelSecondary,
                    modifier = Modifier.size(20.dp),
                )
                Spacer(modifier = Modifier.width(8.dp))
                Box(modifier = Modifier.weight(1f), contentAlignment = Alignment.CenterStart) {
                    if (query.isEmpty()) {
                        Text(
                            text = "Diseases, binomials, mandi rates, or sites",
                            style = MaterialTheme.typography.bodyMedium,
                            color = c.labelSecondary,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                    BasicTextField(
                        value = query,
                        onValueChange = { query = it },
                        singleLine = true,
                        textStyle = MaterialTheme.typography.bodyLarge.copy(color = c.label),
                        cursorBrush = SolidColor(c.accent),
                        modifier = Modifier
                            .fillMaxWidth()
                            .focusRequester(focusRequester),
                    )
                }
                if (query.isNotEmpty()) {
                    val clearSrc = remember { MutableInteractionSource() }
                    Box(
                        modifier = Modifier
                            .size(44.dp)
                            .offset(x = 10.dp)
                            .applePressScale(clearSrc, targetScale = 0.94f)
                            .semantics {
                                role = Role.Button
                                contentDescription = "Clear search"
                            }
                            .clickable(interactionSource = clearSrc, indication = null) { query = "" },
                        contentAlignment = Alignment.Center,
                    ) {
                        Box(
                            modifier = Modifier
                                .size(24.dp)
                                .clip(CircleShape)
                                .background(c.labelTertiary.copy(alpha = 0.22f)),
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(
                                imageVector = Icons.Rounded.Close,
                                contentDescription = null,
                                tint = c.labelSecondary,
                                modifier = Modifier.size(14.dp),
                            )
                        }
                    }
                }
            }

            if (matchedDiseases.isNotEmpty()) {
                Column {
                    InsetSectionHeader("Conditions & Formulations", inSheet = true)
                    InsetGroupCard {
                        matchedDiseases.forEachIndexed { idx, info ->
                            InsetDisclosureRow(
                                title = info.displayName,
                                subtitle = info.options.firstOrNull()?.formulation ?: info.pathogen,
                                leadingContent = { CategoryIconBadge(info.causeGroup, info.severityLevel) },
                                onClick = { onSelectDisease(info) },
                            )
                            if (idx < matchedDiseases.lastIndex) InsetDivider(startInset = 60.dp)
                        }
                    }
                }
            }

            if (matchedVarieties.isNotEmpty()) {
                Column {
                    InsetSectionHeader("Odisha Varieties", inSheet = true)
                    InsetGroupCard {
                        matchedVarieties.forEachIndexed { idx, v ->
                            InsetKeyValueRow(
                                label = v.name,
                                value = "${v.durationDays} days · ${v.yieldTha}",
                                valueColor = c.accentText,
                                valueBold = true,
                            )
                            if (idx < matchedVarieties.lastIndex) InsetDivider()
                        }
                    }
                }
            }

            if (matchedSites.isNotEmpty()) {
                Column {
                    InsetSectionHeader("Ganjam Sites", inSheet = true)
                    InsetGroupCard {
                        matchedSites.forEachIndexed { idx, s ->
                            InsetDisclosureRow(
                                title = s.name,
                                subtitle = s.coords,
                                trailingText = s.zone,
                                onClick = { onSelectSite(s) },
                            )
                            if (idx < matchedSites.lastIndex) InsetDivider()
                        }
                    }
                }
            }

            if (matchedMandi.isNotEmpty()) {
                Column {
                    InsetSectionHeader("Market Rates & MSP", inSheet = true)
                    InsetGroupCard {
                        matchedMandi.forEachIndexed { idx, m ->
                            InsetKeyValueRow(
                                label = "${m.market}, ${m.state}",
                                value = AgriIntelLogic.formatInr(m.modalPrice) + "/q",
                                valueColor = c.accentText,
                                valueBold = true,
                            )
                            if (idx < matchedMandi.lastIndex) InsetDivider()
                        }
                    }
                }
            }

            if (matchedDiseases.isEmpty() && matchedSites.isEmpty() && matchedVarieties.isEmpty() && matchedMandi.isEmpty()) {
                Text(
                    text = "No offline matches for \"$query\".",
                    style = MaterialTheme.typography.bodyMedium,
                    color = c.labelSecondary,
                    modifier = Modifier.padding(vertical = 24.dp),
                )
            }
        }
    }
}
