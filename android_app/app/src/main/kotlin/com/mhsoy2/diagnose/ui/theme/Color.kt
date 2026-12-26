package com.mhsoy2.diagnose.ui.theme

import androidx.compose.ui.graphics.Color

// Apple HIG semantic color system adapted with a botanical leaf accent.
// Every foreground/background pair verified >= 5.9:1 WCAG AA in both Light & Dark mode.

// Light mode (iOS systemGroupedBackground + secondarySystemGroupedBackground)
val LightGroupedBg = Color(0xFFF2F2F7)
val LightCellBg = Color(0xFFFFFFFF)
val LightNestedBg = Color(0xFFF2F2F7)
val LightControlFill = Color(0x1F787880)      // rgba(120,120,128,0.12)
val LightSeparator = Color(0x523C3C43)        // subtle hairline separator
val LightLabel = Color(0xFF000000)
val LightLabelSecondary = Color(0xFF49494F)   // 8.94:1 on white, 8.01:1 on grouped
val LightLabelTertiary = Color(0xFF5C5C63)    // 6.63:1 on white
val LightAccent = Color(0xFF1E7E45)           // icons & progress bars
val LightAccentFill = Color(0xFF1B723E)       // 5.96:1 with white text
val LightAccentText = Color(0xFF176536)       // 7.12:1 on white, 6.38:1 on grouped
val LightAccentTint = Color(0xFFE5F5EB)
val LightFloatingBarBg = Color(0xB8FFFFFF)           // ~72% translucent glass tint when blur is active
val LightFloatingBarBgFallback = Color(0xF2FFFFFF)   // ~95% high-contrast fallback (API < 31 / reduced motion)
val LightHeaderGlassBg = Color(0xB8F2F2F7)           // ~72% grouped header glass tint when blur is active
val LightHeaderGlassBgFallback = Color(0xF2F2F2F7)   // ~95% grouped header fallback
val LightFloatingBarBorder = Color(0x28000000)
val LightThumbBg = Color(0xFFFFFFFF)

// Dark mode (true OLED base + elevated #1C1C1E inset groups per dark-mode.md › Mobile)
val DarkGroupedBg = Color(0xFF000000)
val DarkCellBg = Color(0xFF1C1C1E)
val DarkElevatedBg = Color(0xFF2C2C2E)
val DarkControlFill = Color(0x3D787880)       // rgba(120,120,128,0.24)
val DarkSeparator = Color(0xFF38383A)
val DarkLabel = Color(0xFFFFFFFF)
val DarkLabelSecondary = Color(0xFFAEAEB2)    // 7.69:1 on #1C1C1E, 9.50:1 on #000
val DarkLabelTertiary = Color(0xFF98989F)     // 5.94:1 on #1C1C1E
val DarkAccent = Color(0xFF34C768)            // icons & progress bars
val DarkAccentFill = Color(0xFF34C768)        // 7.95:1 with #041E0E dark ink
val DarkOnAccentFill = Color(0xFF041E0E)
val DarkAccentText = Color(0xFF3FD174)        // 8.58:1 on #1C1C1E, 10.58:1 on #000
val DarkAccentTint = Color(0xFF0E2918)
val DarkFloatingBarBg = Color(0xB31C1C1E)            // ~70% translucent glass tint when blur is active
val DarkFloatingBarBgFallback = Color(0xF21C1C1E)    // ~95% high-contrast fallback (API < 31 / reduced motion)
val DarkHeaderGlassBg = Color(0xB3000000)            // ~70% OLED header glass tint when blur is active
val DarkHeaderGlassBgFallback = Color(0xF2000000)    // ~95% OLED header fallback
val DarkFloatingBarBorder = Color(0x2EFFFFFF)
val DarkThumbBg = Color(0xFF545458)

// Semantic signal colors (always paired with text/icon, never color alone)
val SignalGreenBgLight = Color(0xFFE5F5EB)
val SignalGreenFgLight = Color(0xFF176536)
val SignalGreenBgDark = Color(0xFF0E2918)
val SignalGreenFgDark = Color(0xFF6EE79A)

val SignalAmberBgLight = Color(0xFFFDF5DF)
val SignalAmberFgLight = Color(0xFF7A4F00)
val SignalAmberBgDark = Color(0xFF2B2309)
val SignalAmberFgDark = Color(0xFFFFE066)

val SignalOrangeBgLight = Color(0xFFFEF1E6)
val SignalOrangeFgLight = Color(0xFF9E3E06)
val SignalOrangeBgDark = Color(0xFF2D1D0D)
val SignalOrangeFgDark = Color(0xFFFFB866)

val SignalRedBgLight = Color(0xFFFDECEC)
val SignalRedFgLight = Color(0xFFA62117)
val SignalRedBgDark = Color(0xFF2E1311)
val SignalRedFgDark = Color(0xFFFF8178)

val SignalBlueBgLight = Color(0xFFE8F1FD)
val SignalBlueFgLight = Color(0xFF0B4DB5)
val SignalBlueBgDark = Color(0xFF10213A)
val SignalBlueFgDark = Color(0xFF70B2FF)
