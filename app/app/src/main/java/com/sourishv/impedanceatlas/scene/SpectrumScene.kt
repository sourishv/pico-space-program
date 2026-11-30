package com.sourishv.impedanceatlas.scene

import android.graphics.Bitmap
import com.pico.spatial.core.ecs.Entity
import com.pico.spatial.core.ecs.ModelEntity
import com.pico.spatial.core.ecs.resource.MeshResource
import com.pico.spatial.core.ecs.resource.TextureResource
import com.pico.spatial.core.ecs.resource.UnlitMaterial
import com.pico.spatial.core.math.EulerAngles
import com.pico.spatial.core.math.Vector3
import com.sourishv.impedanceatlas.SpectrumMode
import com.sourishv.impedanceatlas.data.EisDataset
import com.sourishv.impedanceatlas.data.Location
import kotlin.math.atan2
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.hypot
import kotlin.math.log10

/**
 * An impedance spectrum as one 3D curve: x = log f, y = log |Z|, z = -phase (towards the viewer). The
 * back wall and the floor carry the curve's orthographic shadows: the Bode magnitude and Bode phase
 * plots. In landscape mode z becomes months in service and the surface shows |Z| over 24 months.
 *
 * Work is split by how often it changes: the spot's thin tubes, landscape and wall textures are rebuilt
 * only when the spot or view changes; a month change only replaces the highlighted inspection (one thick
 * tube and its two shadow tubes), which keeps Play smooth.
 */
class SpectrumScene(private val data: EisDataset) {
    companion object {
        const val SX = 0.60f
        const val SY = 0.40f
        const val SZ = 0.40f
        const val MARGIN = 0.07f
        private const val WALL_GAP = 0.004f
    }

    /** Rotated by the user; origin at the centre of the plot box. */
    val root = Entity().apply { setName("spectrum_root") }
    private val spotLayer = Entity().apply { setName("spectrum_spot") }
    private val monthLayer = Entity().apply { setName("spectrum_month") }

    private val logZMin: Double
    private val logZMax: Double
    private val logF = data.frequenciesHz.map { log10(it) }

    private val floor: ModelEntity
    private val backMat = unlit(srgb(0xFFFFFFFF), transparent = true, doubleSided = true)
    private val floorMat = unlit(srgb(0xFFFFFFFF), transparent = true, doubleSided = true)
    private var backTex: TextureResource? = null
    private var floorTex: TextureResource? = null

    private var shownSpot: String? = null
    private var shownMode: SpectrumMode? = null
    private var shownMonth = -1

    init {
        val all = data.locations.flatMap { l -> l.runs.flatMap { r -> r.zMag.map { log10(it) } } }
        logZMin = floor(all.min())
        logZMax = ceil(all.max())
        root.addChild(spotLayer)
        root.addChild(monthLayer)

        ModelEntity(MeshResource.createPlane(SX + 2 * MARGIN, SY + 2 * MARGIN), backMat).also {
            it.setName("wall_bode_magnitude")
            it.transform.setPosition(Vector3(0f, 0f, -SZ / 2 - WALL_GAP))
            root.addChild(it)
        }
        floor = ModelEntity(MeshResource.createPlane(SX + 2 * MARGIN, SZ + 2 * MARGIN), floorMat).also {
            it.setName("floor_bode_phase")
            it.transform.setPosition(Vector3(0f, -SY / 2 - WALL_GAP, 0f))
            it.transform.setEulerAngles(EulerAngles(-90f, 0f, 0f))
            root.addChild(it)
        }
    }

    val logZRange: ClosedFloatingPointRange<Double> get() = logZMin..logZMax

    private fun x(lf: Double) = ((lf - data.logFRange.start) / (data.logFRange.endInclusive - data.logFRange.start)).toFloat() * SX - SX / 2
    private fun y(lz: Double) = ((lz - logZMin) / (logZMax - logZMin)).toFloat() * SY - SY / 2
    private fun zPhase(p: Double) = ((p - data.phaseRange.start) / (data.phaseRange.endInclusive - data.phaseRange.start)).toFloat() * SZ - SZ / 2
    private fun zMonth(m: Float) = (m - data.months.first()) / (data.months.last() - data.months.first()) * SZ - SZ / 2

    private fun curve(loc: Location, i: Int, mode: SpectrumMode): List<Vector3> {
        val run = loc.runs[i]
        return run.zMag.indices.map { k ->
            val z = if (mode == SpectrumMode.CURVE) zPhase(run.phaseNeg[k]) else zMonth(run.month)
            Vector3(x(logF[k]), y(log10(run.zMag[k])), z)
        }
    }

    /** Show [loc] at inspection [selected]; rebuilds only what changed since the last call. */
    fun show(loc: Location, selected: Int, mode: SpectrumMode) {
        if (loc.id != shownSpot || mode != shownMode) {
            buildSpot(loc, mode)
            shownSpot = loc.id
            shownMode = mode
            shownMonth = -1
        }
        if (selected != shownMonth) {
            buildMonth(loc, selected, mode)
            shownMonth = selected
        }
    }

    private fun clear(layer: Entity) {
        for (c in layer.getChildren()) c.destroy(true)
    }

    private fun buildSpot(loc: Location, mode: SpectrumMode) {
        clear(spotLayer)
        when (mode) {
            SpectrumMode.CURVE -> loc.runs.forEachIndexed { i, run ->
                val mesh = MeshResource.createWithMeshModel(Geometry.tube(curve(loc, i, mode), 0.0022f, 8), null, "run_$i")
                spotLayer.addChild(ModelEntity(mesh, pbr(srgb(run.health.argb), 0f, 0.7f)).also { it.setName("run_$i") })
            }
            SpectrumMode.LANDSCAPE -> {
                val model = Geometry.surface(
                    rows = loc.runs.size,
                    cols = logF.size,
                    at = { r, c -> Vector3(x(logF[c]), y(log10(loc.runs[r].zMag[c])), zMonth(loc.runs[r].month)) },
                    colorAt = { r, c -> phaseColor(loc.runs[r].phaseNeg[c]) },
                )
                val mesh = MeshResource.createWithMeshModel(model, null, "landscape_${loc.id}")
                spotLayer.addChild(ModelEntity(mesh, pbr(srgb(0xFFFFFFFF), 0f, 0.6f)).also { it.setName("landscape") })
            }
        }
        backTex = replaceTexture(backMat, PlotBitmaps.bodeMagnitude(data, loc, SX, SY, MARGIN, logZRange), backTex)
        floor.enabled = mode == SpectrumMode.CURVE
        if (mode == SpectrumMode.CURVE) {
            floorTex = replaceTexture(floorMat, PlotBitmaps.bodePhase(data, loc, SX, SZ, MARGIN), floorTex)
        }
    }

    private fun buildMonth(loc: Location, selected: Int, mode: SpectrumMode) {
        clear(monthLayer)
        val run = loc.runs[selected]
        val pts = curve(loc, selected, mode).let { p ->
            if (mode == SpectrumMode.LANDSCAPE) p.map { Vector3(it.x, it.y + 0.004f, it.z) } else p
        }
        val bright = unlit(srgb(run.health.argb))
        val thick = MeshResource.createWithMeshModel(Geometry.tube(pts, if (mode == SpectrumMode.CURVE) 0.0065f else 0.005f, 14), null, "selected")
        monthLayer.addChild(ModelEntity(thick, bright).also { it.setName("selected_run") })

        // Its shadows, as geometry lying on the walls: the Bode plots of this one inspection.
        val shade = unlit(srgb(darker(run.health.argb, 0.8f)))
        val back = pts.map { Vector3(it.x, it.y, -SZ / 2 - WALL_GAP + 0.0035f) }
        monthLayer.addChild(ModelEntity(MeshResource.createWithMeshModel(Geometry.tube(back, 0.0032f, 8), null, "shadow_back"), shade)
            .also { it.setName("shadow_bode_magnitude") })
        if (mode == SpectrumMode.CURVE) {
            val down = pts.map { Vector3(it.x, -SY / 2 - WALL_GAP + 0.0035f, it.z) }
            monthLayer.addChild(ModelEntity(MeshResource.createWithMeshModel(Geometry.tube(down, 0.0032f, 8), null, "shadow_floor"), shade)
                .also { it.setName("shadow_bode_phase") })
        }

        // Real PalmSens points float on the fitted curve (curve mode, real run only).
        if (mode == SpectrumMode.CURVE && run.isReal && data.measured.locationId == loc.id) {
            val dot = MeshResource.createSphere(0.0075f)
            val white = unlit(srgb(0xFFFFFFFF))
            val m = data.measured
            for (k in m.frequencyHz.indices) {
                val mag = hypot(m.zReal[k], m.zImagNeg[k])
                val ph = Math.toDegrees(atan2(m.zImagNeg[k], m.zReal[k]))
                monthLayer.addChild(ModelEntity(dot, white).also {
                    it.setName("measured_$k")
                    it.transform.setPosition(Vector3(x(log10(m.frequencyHz[k])), y(log10(mag)), zPhase(ph)))
                })
            }
        }
    }

    /** Point [mat] at a texture made from [bmp], then release the texture it used before. */
    private fun replaceTexture(mat: UnlitMaterial, bmp: Bitmap, old: TextureResource?): TextureResource {
        val tex = TextureResource.create(bmp)
        mat.setBaseColorTexture(tex)
        old?.close()
        return tex
    }

    fun setOrientation(yaw: Float, pitch: Float) {
        root.transform.setEulerAngles(EulerAngles(pitch, yaw, 0f))
    }
}
