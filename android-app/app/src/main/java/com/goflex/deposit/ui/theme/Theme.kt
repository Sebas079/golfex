package com.goflex.deposit.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

/** Modo oscuro: operación nocturna en depósito. */
private val DarkColors = darkColorScheme(
    primary = GoFlexCyan,
    onPrimary = GoFlexNavyDark,
    primaryContainer = GoFlexNavyElevated,
    onPrimaryContainer = GoFlexCyanLight,
    secondary = GoFlexVioletLight,
    onSecondary = Color.White,
    secondaryContainer = GoFlexNavyElevated,
    onSecondaryContainer = Color(0xFFDDD6FE),
    tertiary = GoFlexEmerald,
    onTertiary = GoFlexNavyDark,
    background = GoFlexNavyDark,
    onBackground = TextPrimaryDark,
    surface = GoFlexNavy,
    onSurface = TextPrimaryDark,
    surfaceVariant = GoFlexNavyElevated,
    onSurfaceVariant = TextSecondaryDark,
    outline = BorderDark,
    outlineVariant = BorderDark,
    error = GoFlexDanger,
    onError = Color.White,
    errorContainer = Color(0xFF3F1D1D),
    onErrorContainer = Color(0xFFFECACA),
)

/** Modo claro: lectura bajo luz solar directa. */
private val LightColors = lightColorScheme(
    primary = GoFlexCyan,
    onPrimary = GoFlexNavyDark,
    primaryContainer = Color(0xFFCFFAFE),
    onPrimaryContainer = Color(0xFF0E4A55),
    secondary = GoFlexViolet,
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFEDE9FE),
    onSecondaryContainer = Color(0xFF3B1D8F),
    tertiary = GoFlexEmerald,
    onTertiary = Color.White,
    background = SurfaceLight,
    onBackground = TextPrimaryLight,
    surface = CardLight,
    onSurface = TextPrimaryLight,
    surfaceVariant = ElevatedLight,
    onSurfaceVariant = TextSecondaryLight,
    outline = BorderLight,
    outlineVariant = BorderLight,
    error = GoFlexDanger,
    onError = Color.White,
    errorContainer = Color(0xFFFEE2E2),
    onErrorContainer = Color(0xFF7F1D1D),
)

@Composable
fun GoFlexTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkColors else LightColors,
        typography = GoFlexTypography,
        content = content,
    )
}
