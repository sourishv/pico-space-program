package com.sourishv.impedanceatlas.data

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.log10

/** Coating health at the lowest frequency (0.1 Hz), same bands as the EIS Analysis Tool. */
enum class Health(val label: String, val argb: Long) {
    HEALTHY("Healthy", 0xFF2EA043),
    CAUTION("Caution", 0xFFE6AA14),
    FAIL("Failed", 0xFFD73027);

    companion object {
        fun of(name: String): Health = when (name) {
            "healthy" -> HEALTHY
            "caution" -> CAUTION
            else -> FAIL
        }
    }
}

/** One inspection (EIS run) at one spot. Spectra are ordered like [EisDataset.frequenciesHz] (100 kHz -> 0.1 Hz). */
class Run(
    val month: Float,
    val source: String,
    val damage: Float,
    val zReal: DoubleArray,
    val zImagNeg: DoubleArray,
    val zMag: DoubleArray,
    val phaseNeg: DoubleArray,
    val zLowOhm: Double,
    val health: Health,
) {
    /** True for the one run that is the model fitted to the real potentiostat measurement. */
    val isReal: Boolean get() = source != "simulated"
}

class Location(
    val id: String,
    val name: String,
    /** Marker position on the 1.2 m girder, metres, +Y up (girder.glb frame). */
    val markerPos: FloatArray,
    val runs: List<Run>,
)

class Measured(
    val locationId: String,
    val month: Float,
    val frequencyHz: DoubleArray,
    val zReal: DoubleArray,
    val zImagNeg: DoubleArray,
)

class EisDataset(
    val title: String,
    val disclaimer: String,
    val circuit: String,
    val healthyMinOhm: Double,
    val cautionMinOhm: Double,
    val fitRelRmse: Double,
    val frequenciesHz: DoubleArray,
    val months: FloatArray,
    val locations: List<Location>,
    val measured: Measured,
    /** Plot ranges shared with the GLB exporter: log10 f, log10 |Z|, -phase (deg). */
    val logFRange: ClosedFloatingPointRange<Double>,
    val logZRange: ClosedFloatingPointRange<Double>,
    val phaseRange: ClosedFloatingPointRange<Double>,
) {
    fun location(id: String): Location = locations.first { it.id == id }

    companion object {
        const val ASSET = "eis_dataset.json"

        fun load(context: Context): EisDataset =
            context.assets.open(ASSET).bufferedReader().use { parse(JSONObject(it.readText())) }

        fun parse(root: JSONObject): EisDataset {
            val meta = root.getJSONObject("meta")
            val rule = meta.getJSONObject("health_rule")
            val axes = meta.getJSONObject("axes")
            val fit = root.getJSONObject("fit_to_real_measurement")
            val measured = root.getJSONObject("measured")
            return EisDataset(
                title = meta.getString("title"),
                disclaimer = meta.getString("disclaimer"),
                circuit = meta.getString("circuit"),
                healthyMinOhm = rule.getDouble("healthy_min_ohm"),
                cautionMinOhm = rule.getDouble("caution_min_ohm"),
                fitRelRmse = fit.getDouble("rel_rmse"),
                frequenciesHz = root.getJSONArray("frequencies_hz").doubles(),
                months = root.getJSONArray("inspections_months").doubles().map { it.toFloat() }.toFloatArray(),
                locations = root.getJSONArray("locations").objects().map { loc ->
                    Location(
                        id = loc.getString("id"),
                        name = loc.getString("name"),
                        markerPos = loc.getJSONArray("marker_position_m").doubles().map { it.toFloat() }.toFloatArray(),
                        runs = loc.getJSONArray("runs").objects().map { r ->
                            Run(
                                month = r.getDouble("month").toFloat(),
                                source = r.getString("source"),
                                damage = r.getDouble("damage").toFloat(),
                                zReal = r.getJSONArray("z_real_ohm").doubles(),
                                zImagNeg = r.getJSONArray("z_imag_neg_ohm").doubles(),
                                zMag = r.getJSONArray("z_mag_ohm").doubles(),
                                phaseNeg = r.getJSONArray("phase_neg_deg").doubles(),
                                zLowOhm = r.getDouble("z_mag_lowest_f_ohm"),
                                health = Health.of(r.getString("health")),
                            )
                        },
                    )
                },
                measured = Measured(
                    locationId = measured.getString("location_id"),
                    month = measured.getDouble("month").toFloat(),
                    frequencyHz = measured.getJSONArray("frequency_hz").doubles(),
                    zReal = measured.getJSONArray("z_real_ohm").doubles(),
                    zImagNeg = measured.getJSONArray("z_imag_neg_ohm").doubles(),
                ),
                logFRange = axes.getJSONObject("x").range(),
                logZRange = axes.getJSONObject("y").range(),
                phaseRange = axes.getJSONObject("z_curves").range(),
            )
        }

        private fun JSONArray.doubles() = DoubleArray(length()) { getDouble(it) }
        private fun JSONArray.objects() = List(length()) { getJSONObject(it) }
        private fun JSONObject.range(): ClosedFloatingPointRange<Double> =
            getJSONArray("range").let { it.getDouble(0)..it.getDouble(1) }
    }
}

/** What an inspector could say at [monthIndex], using only the inspections made so far. */
data class Projection(
    /** Month the coating crossed (or is projected to cross) the failure line; null = no failure in sight. */
    val failMonth: Float?,
    /** True when [failMonth] is already observed (interpolated between two inspections), not extrapolated. */
    val observed: Boolean,
    /** Trend of log10 |Z| at 0.1 Hz over the last two inspections, decades per month (negative = degrading). */
    val decadesPerMonth: Double?,
)

fun Location.projection(monthIndex: Int, failBelowOhm: Double): Projection {
    val target = log10(failBelowOhm)
    val upTo = runs.take(monthIndex + 1)
    // Already crossed? Interpolate in log space between the two inspections around the crossing.
    for (i in 1 until upTo.size) {
        val a = upTo[i - 1]
        val b = upTo[i]
        if (a.zLowOhm >= failBelowOhm && b.zLowOhm < failBelowOhm) {
            val la = log10(a.zLowOhm)
            val lb = log10(b.zLowOhm)
            val t = (la - target) / (la - lb)
            return Projection(a.month + (t * (b.month - a.month)).toFloat(), observed = true, decadesPerMonth = null)
        }
    }
    if (upTo.size < 2) return Projection(null, observed = false, decadesPerMonth = null)
    val a = upTo[upTo.size - 2]
    val b = upTo.last()
    val slope = (log10(b.zLowOhm) - log10(a.zLowOhm)) / (b.month - a.month)
    if (b.zLowOhm < failBelowOhm) return Projection(null, observed = true, decadesPerMonth = slope)
    // Extrapolate the recent trend; a flat or rising trend (or one beyond 10 years) means nothing to report.
    if (slope > -0.005) return Projection(null, observed = false, decadesPerMonth = slope)
    val months = b.month + ((target - log10(b.zLowOhm)) / slope).toFloat()
    return Projection(if (months - b.month > 120f) null else months, observed = false, decadesPerMonth = slope)
}

/** 6.59e5 -> "659 kΩ", 7.53e8 -> "753 MΩ", 2.14e4 -> "21.4 kΩ". */
fun formatOhms(ohm: Double): String {
    val (v, unit) = when {
        ohm >= 1e9 -> ohm / 1e9 to "GΩ"
        ohm >= 1e6 -> ohm / 1e6 to "MΩ"
        ohm >= 1e3 -> ohm / 1e3 to "kΩ"
        else -> ohm to "Ω"
    }
    val digits = when {
        v >= 100 -> "%.0f"
        v >= 10 -> "%.1f"
        else -> "%.2f"
    }
    return digits.format(v) + " " + unit
}

fun formatMonth(m: Float): String = if (m % 1f == 0f) "%.0f".format(m) else "%.1f".format(m)
