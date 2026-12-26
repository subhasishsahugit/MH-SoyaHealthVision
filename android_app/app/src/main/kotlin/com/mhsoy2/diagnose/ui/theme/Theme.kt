package com.mhsoy2.diagnose.ui.theme

import android.database.ContentObserver
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext

@Immutable
data class ApplePalette(
    val isDark: Boolean,
    val bgGrouped: Color,
    val bgCell: Color,
    val bgNested: Color,
    val fillControl: Color,
    val separator: Color,
    val label: Color,
    val labelSecondary: Color,
    val labelTertiary: Color,
    val accent: Color,
    val accentFill: Color,
    val onAccentFill: Color,
    val accentText: Color,
    val accentTint: Color,
    val floatingBarBg: Color,
    val floatingBarBgFallback: Color,
    val headerGlassBg: Color,
    val headerGlassBgFallback: Color,
    val floatingBarBorder: Color,
    val thumbBg: Color,
    val signalGreenBg: Color,
    val signalGreenFg: Color,
    val signalAmberBg: Color,
    val signalAmberFg: Color,
    val signalOrangeBg: Color,
    val signalOrangeFg: Color,
    val signalRedBg: Color,
    val signalRedFg: Color,
    val signalBlueBg: Color,
    val signalBlueFg: Color,
)

private val LightApplePalette = ApplePalette(
    isDark = false,
    bgGrouped = LightGroupedBg,
    bgCell = LightCellBg,
    bgNested = LightNestedBg,
    fillControl = LightControlFill,
    separator = LightSeparator,
    label = LightLabel,
    labelSecondary = LightLabelSecondary,
    labelTertiary = LightLabelTertiary,
    accent = LightAccent,
    accentFill = LightAccentFill,
    onAccentFill = Color.White,
    accentText = LightAccentText,
    accentTint = LightAccentTint,
    floatingBarBg = LightFloatingBarBg,
    floatingBarBgFallback = LightFloatingBarBgFallback,
    headerGlassBg = LightHeaderGlassBg,
    headerGlassBgFallback = LightHeaderGlassBgFallback,
    floatingBarBorder = LightFloatingBarBorder,
    thumbBg = LightThumbBg,
    signalGreenBg = SignalGreenBgLight,
    signalGreenFg = SignalGreenFgLight,
    signalAmberBg = SignalAmberBgLight,
    signalAmberFg = SignalAmberFgLight,
    signalOrangeBg = SignalOrangeBgLight,
    signalOrangeFg = SignalOrangeFgLight,
    signalRedBg = SignalRedBgLight,
    signalRedFg = SignalRedFgLight,
    signalBlueBg = SignalBlueBgLight,
    signalBlueFg = SignalBlueFgLight,
)

private val DarkApplePalette = ApplePalette(
    isDark = true,
    bgGrouped = DarkGroupedBg,
    bgCell = DarkCellBg,
    bgNested = DarkElevatedBg,
    fillControl = DarkControlFill,
    separator = DarkSeparator,
    label = DarkLabel,
    labelSecondary = DarkLabelSecondary,
    labelTertiary = DarkLabelTertiary,
    accent = DarkAccent,
    accentFill = DarkAccentFill,
    onAccentFill = DarkOnAccentFill,
    accentText = DarkAccentText,
    accentTint = DarkAccentTint,
    floatingBarBg = DarkFloatingBarBg,
    floatingBarBgFallback = DarkFloatingBarBgFallback,
    headerGlassBg = DarkHeaderGlassBg,
    headerGlassBgFallback = DarkHeaderGlassBgFallback,
    floatingBarBorder = DarkFloatingBarBorder,
    thumbBg = DarkThumbBg,
    signalGreenBg = SignalGreenBgDark,
    signalGreenFg = SignalGreenFgDark,
    signalAmberBg = SignalAmberBgDark,
    signalAmberFg = SignalAmberFgDark,
    signalOrangeBg = SignalOrangeBgDark,
    signalOrangeFg = SignalOrangeFgDark,
    signalRedBg = SignalRedBgDark,
    signalRedFg = SignalRedFgDark,
    signalBlueBg = SignalBlueBgDark,
    signalBlueFg = SignalBlueFgDark,
)

val LocalApplePalette = staticCompositionLocalOf { LightApplePalette }
val LocalReducedMotion = staticCompositionLocalOf { false }

object AppleTheme {
    val colors: ApplePalette
        @Composable get() = LocalApplePalette.current

    val typography: AppleTypeTokens
        get() = AppleTypeTokens

    val reducedMotion: Boolean
        @Composable get() = LocalReducedMotion.current
}

private val LightColorScheme = lightColorScheme(
    primary = LightAccentFill,
    onPrimary = Color.White,
    primaryContainer = LightAccentTint,
    onPrimaryContainer = LightAccentText,
    secondary = LightLabelSecondary,
    onSecondary = Color.White,
    background = LightGroupedBg,
    onBackground = LightLabel,
    surface = LightCellBg,
    onSurface = LightLabel,
    surfaceVariant = LightNestedBg,
    onSurfaceVariant = LightLabelSecondary,
    outline = LightLabelTertiary,
    outlineVariant = LightSeparator,
    error = SignalRedFgLight,
    onError = Color.White,
)

private val DarkColorScheme = darkColorScheme(
    primary = DarkAccentFill,
    onPrimary = DarkOnAccentFill,
    primaryContainer = DarkAccentTint,
    onPrimaryContainer = DarkAccentText,
    secondary = DarkLabelSecondary,
    onSecondary = Color.Black,
    background = DarkGroupedBg,
    onBackground = DarkLabel,
    surface = DarkCellBg,
    onSurface = DarkLabel,
    surfaceVariant = DarkElevatedBg,
    onSurfaceVariant = DarkLabelSecondary,
    outline = DarkLabelTertiary,
    outlineVariant = DarkSeparator,
    error = SignalRedFgDark,
    onError = Color.Black,
)

@Composable
fun MHsoy2DiagnoseTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    val context = LocalContext.current
    var reducedMotion by remember(context) { mutableStateOf(readReducedMotion(context)) }
    DisposableEffect(context) {
        val resolver = context.contentResolver
        val uri = Settings.Global.getUriFor(Settings.Global.ANIMATOR_DURATION_SCALE)
        val observer = object : ContentObserver(Handler(Looper.getMainLooper())) {
            override fun onChange(selfChange: Boolean) {
                reducedMotion = readReducedMotion(context)
            }
        }
        resolver.registerContentObserver(uri, false, observer)
        onDispose { resolver.unregisterContentObserver(observer) }
    }
    val palette = if (darkTheme) DarkApplePalette else LightApplePalette
    CompositionLocalProvider(
        LocalApplePalette provides palette,
        LocalReducedMotion provides reducedMotion,
    ) {
        MaterialTheme(
            colorScheme = if (darkTheme) DarkColorScheme else LightColorScheme,
            typography = Typography,
            content = content,
        )
    }
}

private fun readReducedMotion(context: android.content.Context): Boolean = runCatching {
    Settings.Global.getFloat(
        context.contentResolver,
        Settings.Global.ANIMATOR_DURATION_SCALE,
        1f,
    ) == 0f
}.getOrDefault(false)
