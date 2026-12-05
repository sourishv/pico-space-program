package com.sourishv.impedanceatlas.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.pico.spatial.ui.design.Button
import com.pico.spatial.ui.design.ButtonDefaults
import com.pico.spatial.ui.design.PicoTheme
import com.pico.spatial.ui.design.Slider
import com.pico.spatial.ui.design.Text
import com.pico.spatial.ui.design.ToggleableChip
import com.pico.spatial.ui.foundation.material.backgroundMaterial
import com.pico.spatial.ui.platform.Material
import com.sourishv.impedanceatlas.AtlasState
import com.sourishv.impedanceatlas.SpectrumMode
import com.sourishv.impedanceatlas.data.Health
import com.sourishv.impedanceatlas.data.formatMonth
import com.sourishv.impedanceatlas.data.formatOhms
import com.sourishv.impedanceatlas.data.projection
import com.sourishv.impedanceatlas.scene.PlotBitmaps
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlin.math.log10
import kotlin.math.roundToInt

private fun Health.color() = Color(argb)

@Composable
private fun GlassCard(width: Dp, content: @Composable () -> Unit) {
    Box(
        Modifier.width(width)
            .background(Color.Transparent, RoundedCornerShape(28.dp))
            .backgroundMaterial(style = Material.Regular)
            .padding(horizontal = 28.dp, vertical = 22.dp)
    ) {
        content()
    }
}

@Composable
private fun HealthDot(h: Health, size: Dp = 14.dp) {
    Box(Modifier.size(size).background(h.color(), CircleShape))
}

@Composable
private fun HealthPill(h: Health) {
    Row(
        Modifier.background(h.color().copy(alpha = 0.22f), RoundedCornerShape(50)).padding(horizontal = 14.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        HealthDot(h)
        Spacer(Modifier.width(8.dp))
        Text(h.label, fontWeight = FontWeight.SemiBold)
    }
}

@Composable
private fun RealBadge() {
    Box(
        Modifier.background(Color(0xFFFFFFFF), RoundedCornerShape(8.dp))
            .padding(horizontal = 10.dp, vertical = 4.dp)
            .semantics { contentDescription = "Real measurement" }
    ) {
        Text("★ REAL MEASUREMENT", color = Color(0xFF111111), style = PicoTheme.typography.labelMedium, fontWeight = FontWeight.Bold)
    }
}

/** Title, play button, month slider and health counts, floating above the girder. */
@Composable
fun HeaderPanel(onOpenSpectrum: () -> Unit) {
    val data = AtlasState.data
    val idx = AtlasState.monthIndex
    val counts = data.locations.groupingBy { it.runs[idx].health }.eachCount()
    GlassCard(width = 1000.dp) {
        Column {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("Impedance Atlas", style = PicoTheme.typography.headlineSmall)
                    Text(
                        "Coating health of a 1.2 m steel girder, read by EIS at 8 spots",
                        style = PicoTheme.typography.bodyMedium,
                        color = PicoTheme.colorScheme.labelSecondary,
                    )
                }
                Button(onClick = onOpenSpectrum, size = ButtonDefaults.Small) { Text("Open spectrum") }
                Spacer(Modifier.width(12.dp))
                Button(
                    onClick = {
                        if (!AtlasState.playing && idx == AtlasState.lastIndex) AtlasState.monthIndex = 0
                        AtlasState.playing = !AtlasState.playing
                    },
                    size = ButtonDefaults.Small,
                ) { Text(if (AtlasState.playing) "Pause" else "▶ Play 24 months") }
            }
            Spacer(Modifier.height(18.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Month ${formatMonth(AtlasState.month)}", style = PicoTheme.typography.titleMedium, modifier = Modifier.width(150.dp))
                Slider(
                    value = idx.toFloat(),
                    onValueChange = {
                        AtlasState.playing = false
                        AtlasState.monthIndex = it.roundToInt().coerceIn(0, AtlasState.lastIndex)
                    },
                    valueRange = 0f..AtlasState.lastIndex.toFloat(),
                    modifier = Modifier.weight(1f).semantics { contentDescription = "Inspection month" },
                )
            }
            Row(Modifier.fillMaxWidth().padding(start = 150.dp), horizontalArrangement = Arrangement.SpaceBetween) {
                data.months.forEach {
                    Text(formatMonth(it), style = PicoTheme.typography.labelSmall, color = PicoTheme.colorScheme.labelTertiary)
                }
            }
            Spacer(Modifier.height(14.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Health.entries.forEach { h ->
                    HealthDot(h)
                    Spacer(Modifier.width(6.dp))
                    Text("${counts[h] ?: 0} ${h.label.lowercase()}", style = PicoTheme.typography.bodyMedium)
                    Spacer(Modifier.width(22.dp))
                }
                Text(
                    "|Z| at 0.1 Hz: healthy ≥ 10 MΩ · failed < 100 kΩ",
                    style = PicoTheme.typography.labelMedium,
                    color = PicoTheme.colorScheme.labelTertiary,
                )
            }
            Spacer(Modifier.height(8.dp))
            Text(
                "★ North bearing, month 12 is a real potentiostat measurement (2025-11-12). Every other spectrum is simulated by ageing its fitted circuit. Tap a marker to inspect it.",
                style = PicoTheme.typography.labelMedium,
                color = PicoTheme.colorScheme.labelTertiary,
            )
        }
    }
}

/** Small floating label above the selected marker. */
@Composable
fun SpotLabel() {
    val loc = AtlasState.location
    val run = AtlasState.run
    Row(
        Modifier.background(Color.Transparent, RoundedCornerShape(50))
            .backgroundMaterial(style = Material.Thick)
            .padding(horizontal = 18.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        HealthDot(run.health)
        Spacer(Modifier.width(10.dp))
        Text(loc.name, fontWeight = FontWeight.SemiBold)
        Spacer(Modifier.width(10.dp))
        Text(formatOhms(run.zLowOhm), color = PicoTheme.colorScheme.labelSecondary)
        if (run.isReal) {
            Spacer(Modifier.width(10.dp))
            Text("★ real", fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
private fun KeyValue(key: String, value: String) {
    Row(Modifier.fillMaxWidth().padding(vertical = 3.dp)) {
        Text(key, color = PicoTheme.colorScheme.labelSecondary, modifier = Modifier.weight(1f))
        Text(value, fontWeight = FontWeight.SemiBold)
    }
}

/** Inspection report for the selected spot and month, with view controls and the Nyquist plot. */
@Composable
fun ReportPanel() {
    val data = AtlasState.data
    val loc = AtlasState.location
    val idx = AtlasState.monthIndex
    val run = loc.runs[idx]
    val prev = if (idx > 0) loc.runs[idx - 1] else null
    val proj = loc.projection(idx, data.cautionMinOhm)
    // Drawn off the main thread so stepping months (or Play) stays smooth.
    val nyquist by produceState<ImageBitmap?>(null, loc.id, idx) {
        value = withContext(Dispatchers.Default) { PlotBitmaps.nyquist(data, loc, idx).asImageBitmap() }
    }

    GlassCard(width = 560.dp) {
        Column {
            Text(loc.name, style = PicoTheme.typography.titleLarge)
            Spacer(Modifier.height(4.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    "Month ${formatMonth(run.month)} · inspection ${idx + 1} of ${loc.runs.size}",
                    color = PicoTheme.colorScheme.labelSecondary,
                    modifier = Modifier.weight(1f),
                )
                if (run.isReal) RealBadge()
            }
            Spacer(Modifier.height(12.dp))
            HealthPill(run.health)
            Spacer(Modifier.height(12.dp))
            KeyValue("|Z| at 0.1 Hz", formatOhms(run.zLowOhm))
            if (prev != null) {
                val dec = log10(run.zLowOhm) - log10(prev.zLowOhm)
                KeyValue("Since month ${formatMonth(prev.month)}", (if (dec <= 0) "▼ " else "▲ ") + "%.2f decades".format(kotlin.math.abs(dec)))
            }
            KeyValue("Coating damage (model)", "${(run.damage * 100).roundToInt()} %")
            KeyValue(
                "Failure line (100 kΩ)",
                when {
                    proj.failMonth == null && run.health == Health.FAIL -> "already crossed"
                    proj.failMonth == null -> "not in sight"
                    proj.observed -> "crossed ≈ month ${formatMonth((proj.failMonth * 2).roundToInt() / 2f)}"
                    else -> "projected ≈ month ${proj.failMonth.roundToInt()}"
                },
            )
            Spacer(Modifier.height(14.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                SpectrumMode.entries.forEach { m ->
                    ToggleableChip(
                        label = { Text(m.label) },
                        onClick = { AtlasState.mode = m },
                        isToggleOn = AtlasState.mode == m,
                    )
                    Spacer(Modifier.width(10.dp))
                }
            }
            Spacer(Modifier.height(10.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Button(
                    onClick = { AtlasState.playing = false; AtlasState.monthIndex = (idx - 1).coerceAtLeast(0) },
                    size = ButtonDefaults.Small,
                    enabled = idx > 0,
                ) { Text("◀ Earlier") }
                Spacer(Modifier.width(10.dp))
                Button(
                    onClick = { AtlasState.playing = false; AtlasState.monthIndex = (idx + 1).coerceAtMost(AtlasState.lastIndex) },
                    size = ButtonDefaults.Small,
                    enabled = idx < AtlasState.lastIndex,
                ) { Text("Later ▶") }
            }
            Spacer(Modifier.height(14.dp))
            nyquist?.let {
                Image(
                    bitmap = it,
                    contentDescription = "Nyquist plot for ${loc.name}, month ${formatMonth(run.month)}",
                    modifier = Modifier.size(500.dp),
                )
            } ?: Spacer(Modifier.size(500.dp))
            Spacer(Modifier.height(10.dp))
            Text(
                if (run.isReal) "Dots: the real potentiostat measurement. Line: the circuit fitted to it (${"%.1f".format(data.fitRelRmse * 100)} % rel. RMSE)."
                else "Simulated: the fitted coating circuit aged to this month. Only the north bearing at month 12 is measured.",
                style = PicoTheme.typography.labelMedium,
                color = PicoTheme.colorScheme.labelTertiary,
            )
        }
    }
}
