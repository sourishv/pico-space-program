package com.sourishv.impedanceatlas.scene

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.DashPathEffect
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Typeface
import com.sourishv.impedanceatlas.data.EisDataset
import com.sourishv.impedanceatlas.data.Location
import com.sourishv.impedanceatlas.data.formatMonth
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.log10
import kotlin.math.max
import kotlin.math.pow

/**
 * The 2D faces of the spectrum box, drawn with android.graphics into textures. The plot area of each
 * wall bitmap maps exactly onto the box face, so a drawn curve sits where the 3D curve's shadow falls.
 */
object PlotBitmaps {
    /** Pixels per metre for wall textures. */
    private const val PX_PER_M = 1700f

    private val bg = 0xE6121820.toInt()
    private val grid = 0x33FFFFFF
    private val axisText = 0xCCFFFFFF.toInt()
    private val bandLine = 0x88FFFFFF.toInt()

    private fun paint(color: Int, stroke: Float = 0f, size: Float = 0f, bold: Boolean = false) =
        Paint(Paint.ANTI_ALIAS_FLAG).apply {
            this.color = color
            if (stroke > 0f) {
                style = Paint.Style.STROKE
                strokeWidth = stroke
                strokeCap = Paint.Cap.ROUND
                strokeJoin = Paint.Join.ROUND
            }
            if (size > 0f) {
                textSize = size
                typeface = Typeface.create(Typeface.SANS_SERIF, if (bold) Typeface.BOLD else Typeface.NORMAL)
            }
        }

    private fun Long.argb(alpha: Float = 1f): Int {
        val a = (alpha * 255).toInt().coerceIn(0, 255)
        return (a shl 24) or (this.toInt() and 0xFFFFFF)
    }

    /** Face of the box: plot area in metres plus a margin (for labels) outside the box edges. */
    class Face(val widthM: Float, val heightM: Float, val marginM: Float) {
        val wPx = ((widthM + 2 * marginM) * PX_PER_M).toInt()
        val hPx = ((heightM + 2 * marginM) * PX_PER_M).toInt()
        val m = marginM * PX_PER_M
        val plot = RectF(m, m, wPx - m, hPx - m)
    }

    private fun xOfLogF(face: Face, logF: Double, range: ClosedFloatingPointRange<Double>) =
        face.plot.left + ((logF - range.start) / (range.endInclusive - range.start)).toFloat() * face.plot.width()

    private fun yOf(face: Face, v: Double, range: ClosedFloatingPointRange<Double>) =
        face.plot.bottom - ((v - range.start) / (range.endInclusive - range.start)).toFloat() * face.plot.height()

    private fun frequencyAxis(c: Canvas, face: Face, range: ClosedFloatingPointRange<Double>, label: String) {
        val text = paint(axisText, size = 26f)
        val g = paint(grid, stroke = 2f)
        val labels = mapOf(-1 to "0.1", 0 to "1", 1 to "10", 2 to "100", 3 to "1k", 4 to "10k", 5 to "100k")
        for (d in ceil(range.start).toInt()..floor(range.endInclusive).toInt()) {
            val x = xOfLogF(face, d.toDouble(), range)
            c.drawLine(x, face.plot.top, x, face.plot.bottom, g)
            val s = labels[d] ?: "1e$d"
            c.drawText(s, x - text.measureText(s) / 2, face.plot.bottom + 34f, text)
        }
        val t = paint(axisText, size = 28f, bold = true)
        c.drawText(label, face.plot.centerX() - t.measureText(label) / 2, face.plot.bottom + 72f, t)
    }

    private fun frame(c: Canvas, face: Face, title: String) {
        c.drawColor(0, android.graphics.PorterDuff.Mode.CLEAR)
        c.drawRoundRect(RectF(0f, 0f, face.wPx.toFloat(), face.hPx.toFloat()), 36f, 36f, paint(bg))
        c.drawRect(face.plot, paint(0x22FFFFFF, stroke = 3f))
        val t = paint(0xFFFFFFFF.toInt(), size = 32f, bold = true)
        c.drawText(title, face.plot.left, face.plot.top - 22f, t)
    }

    private fun polyline(points: List<Pair<Float, Float>>): Path = Path().apply {
        points.forEachIndexed { i, (x, y) -> if (i == 0) moveTo(x, y) else lineTo(x, y) }
    }

    /** Back wall: log|Z| (up) vs log f (right). */
    fun bodeMagnitude(
        ds: EisDataset,
        loc: Location,
        widthM: Float,
        heightM: Float,
        marginM: Float,
        yr: ClosedFloatingPointRange<Double>,
    ): Bitmap {
        val face = Face(widthM, heightM, marginM)
        val bmp = Bitmap.createBitmap(face.wPx, face.hPx, Bitmap.Config.ARGB_8888)
        val c = Canvas(bmp)
        frame(c, face, "Bode |Z|  —  shadow on the back wall")
        val text = paint(axisText, size = 26f)
        val g = paint(grid, stroke = 2f)
        for (d in ceil(yr.start).toInt()..floor(yr.endInclusive).toInt()) {
            val y = yOf(face, d.toDouble(), yr)
            c.drawLine(face.plot.left, y, face.plot.right, y, g)
            val s = ohmDecade(d)
            c.drawText(s, face.plot.left - text.measureText(s) - 12f, y + 9f, text)
        }
        frequencyAxis(c, face, ds.logFRange, "frequency (Hz)")
        // Health thresholds apply at 0.1 Hz (left edge): dashed lines with labels.
        val dash = paint(bandLine, stroke = 3f).apply { pathEffect = DashPathEffect(floatArrayOf(14f, 10f), 0f) }
        val bandText = paint(bandLine, size = 22f)
        for ((ohm, label) in listOf(ds.healthyMinOhm to "healthy above 10 MΩ at 0.1 Hz", ds.cautionMinOhm to "failed below 100 kΩ")) {
            val y = yOf(face, log10(ohm), yr)
            c.drawLine(face.plot.left, y, face.plot.left + face.plot.width() * 0.45f, y, dash)
            c.drawText(label, face.plot.left + 10f, y - 8f, bandText)
        }
        val logF = ds.frequenciesHz.map { log10(it) }
        // Every inspection, faint; the selected one's shadow is a 3D tube lying on this wall.
        loc.runs.forEach { run ->
            val pts = run.zMag.indices.map { k -> xOfLogF(face, logF[k], ds.logFRange) to yOf(face, log10(run.zMag[k]), yr) }
            c.drawPath(polyline(pts), paint(run.health.argb.argb(0.45f), stroke = 4f))
        }
        if (ds.measured.locationId == loc.id) {
            val dot = paint(0xFFFFFFFF.toInt())
            ds.measured.frequencyHz.indices.forEach { k ->
                val mag = Math.hypot(ds.measured.zReal[k], ds.measured.zImagNeg[k])
                c.drawCircle(xOfLogF(face, log10(ds.measured.frequencyHz[k]), ds.logFRange), yOf(face, log10(mag), yr), 7f, dot)
            }
            val t = paint(0xFFFFFFFF.toInt(), size = 26f, bold = true)
            val legend = "● month 12: real potentiostat measurement (2025-11-12)"
            c.drawText(legend, face.plot.right - t.measureText(legend) - 10f, face.plot.top + 36f, t)
        }
        return bmp
    }

    /** Floor: -phase (towards the viewer) vs log f (right). Drawn as seen from above with the viewer at the bottom. */
    fun bodePhase(ds: EisDataset, loc: Location, widthM: Float, depthM: Float, marginM: Float): Bitmap {
        val face = Face(widthM, depthM, marginM)
        val bmp = Bitmap.createBitmap(face.wPx, face.hPx, Bitmap.Config.ARGB_8888)
        val c = Canvas(bmp)
        frame(c, face, "Bode phase  —  shadow on the floor")
        // Image top = far (back wall) = 0 deg; image bottom = near (viewer) = 90 deg.
        val pr = ds.phaseRange
        fun yOfPhase(p: Double) = face.plot.top + ((p - pr.start) / (pr.endInclusive - pr.start)).toFloat() * face.plot.height()
        val text = paint(axisText, size = 26f)
        val g = paint(grid, stroke = 2f)
        var p = pr.start
        while (p <= pr.endInclusive + 1e-6) {
            val y = yOfPhase(p)
            c.drawLine(face.plot.left, y, face.plot.right, y, g)
            val s = "${p.toInt()}°"
            c.drawText(s, face.plot.left - text.measureText(s) - 12f, y + 9f, text)
            p += 15.0
        }
        frequencyAxis(c, face, ds.logFRange, "frequency (Hz)   ·   −phase grows towards you")
        val logF = ds.frequenciesHz.map { log10(it) }
        loc.runs.forEach { run ->
            val pts = run.phaseNeg.indices.map { k -> xOfLogF(face, logF[k], ds.logFRange) to yOfPhase(run.phaseNeg[k]) }
            c.drawPath(polyline(pts), paint(run.health.argb.argb(0.45f), stroke = 4f))
        }
        if (ds.measured.locationId == loc.id) {
            val dot = paint(0xFFFFFFFF.toInt())
            ds.measured.frequencyHz.indices.forEach { k ->
                val ph = Math.toDegrees(Math.atan2(ds.measured.zImagNeg[k], ds.measured.zReal[k]))
                c.drawCircle(xOfLogF(face, log10(ds.measured.frequencyHz[k]), ds.logFRange), yOfPhase(ph), 7f, dot)
            }
        }
        return bmp
    }

    /** Nyquist plot of the selected run (equal axes, auto-scaled), with the measured points when real. */
    fun nyquist(ds: EisDataset, loc: Location, selected: Int, sizePx: Int = 900): Bitmap {
        val bmp = Bitmap.createBitmap(sizePx, sizePx, Bitmap.Config.ARGB_8888)
        val c = Canvas(bmp)
        val m = 110f
        val plot = RectF(m, m, sizePx - 50f, sizePx - m)
        c.drawRoundRect(RectF(0f, 0f, sizePx.toFloat(), sizePx.toFloat()), 36f, 36f, paint(bg))
        val run = loc.runs[selected]
        val t = paint(0xFFFFFFFF.toInt(), size = 34f, bold = true)
        c.drawText("Nyquist  ·  month ${formatMonth(run.month)}", plot.left, 64f, t)
        val maxV = max(run.zReal.max(), run.zImagNeg.max()).let { if (run.isReal) max(it, ds.measured.zReal.max()) else it }
        val (scale, unit) = niceUnit(maxV)
        val top = niceCeil(maxV / scale)
        fun px(v: Double) = plot.left + (v / scale / top).toFloat() * plot.width()
        fun py(v: Double) = plot.bottom - (v / scale / top).toFloat() * plot.height()
        val text = paint(axisText, size = 24f)
        val g = paint(grid, stroke = 2f)
        for (i in 0..4) {
            val v = top * i / 4.0
            val x = plot.left + plot.width() * i / 4f
            val y = plot.bottom - plot.height() * i / 4f
            c.drawLine(x, plot.top, x, plot.bottom, g)
            c.drawLine(plot.left, y, plot.right, y, g)
            val s = trimNum(v)
            c.drawText(s, x - text.measureText(s) / 2, plot.bottom + 32f, text)
            c.drawText(s, plot.left - text.measureText(s) - 10f, y + 8f, text)
        }
        val lt = paint(axisText, size = 26f, bold = true)
        c.drawText("Z′ ($unit)", plot.centerX() - 50f, plot.bottom + 72f, lt)
        c.save()
        c.rotate(-90f, 34f, plot.centerY())
        c.drawText("−Z″ ($unit)", 34f - 60f, plot.centerY(), lt)
        c.restore()
        c.save()
        c.clipRect(plot)
        val pts = run.zReal.indices.map { k -> px(run.zReal[k]) to py(run.zImagNeg[k]) }
        c.drawPath(polyline(pts), paint(run.health.argb.argb(), stroke = 8f))
        if (run.isReal && ds.measured.locationId == loc.id) {
            val dot = paint(0xFFFFFFFF.toInt())
            ds.measured.zReal.indices.forEach { k -> c.drawCircle(px(ds.measured.zReal[k]), py(ds.measured.zImagNeg[k]), 7f, dot) }
        }
        c.restore()
        val foot = paint(axisText, size = 22f)
        val note = if (run.isReal) "line: fitted circuit · dots: real measurement" else "simulated from the fitted circuit"
        c.drawText(note, plot.left, sizePx - 22f, foot)
        return bmp
    }

    private fun ohmDecade(d: Int): String = when {
        d >= 9 -> "${10.0.pow(d - 9).toInt()} GΩ"
        d >= 6 -> "${10.0.pow(d - 6).toInt()} MΩ"
        d >= 3 -> "${10.0.pow(d - 3).toInt()} kΩ"
        else -> "${10.0.pow(d).toInt()} Ω"
    }

    private fun niceUnit(maxOhm: Double): Pair<Double, String> = when {
        maxOhm >= 2e9 -> 1e9 to "GΩ"
        maxOhm >= 2e6 -> 1e6 to "MΩ"
        maxOhm >= 2e3 -> 1e3 to "kΩ"
        else -> 1.0 to "Ω"
    }

    private fun niceCeil(v: Double): Double {
        val e = 10.0.pow(floor(log10(v)))
        for (s in listOf(1.0, 2.0, 2.5, 4.0, 5.0, 8.0, 10.0)) if (s * e >= v) return s * e
        return 10 * e
    }

    private fun trimNum(v: Double): String =
        if (abs(v - Math.round(v)) < 1e-6) Math.round(v).toString() else "%.1f".format(v)
}
