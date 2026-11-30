package com.sourishv.impedanceatlas.scene

import com.pico.spatial.core.ecs.Entity
import com.pico.spatial.core.ecs.TransformComponent
import com.pico.spatial.core.ecs.resource.BlendingMode
import com.pico.spatial.core.ecs.resource.MaterialCullingMode
import com.pico.spatial.core.ecs.resource.PhysicallyBasedMaterial
import com.pico.spatial.core.ecs.resource.UnlitMaterial
import com.pico.spatial.core.math.Color4
import kotlin.math.pow

/** sRGB 0xAARRGGBB -> linear Color4 (materials and vertex colours take linear values). */
fun srgb(argb: Long, alpha: Float? = null): Color4 {
    fun lin(c: Long): Float {
        val s = (c and 0xFF) / 255f
        return if (s <= 0.04045f) s / 12.92f else ((s + 0.055f) / 1.055f).pow(2.4f)
    }
    val a = alpha ?: (((argb shr 24) and 0xFF) / 255f)
    return Color4(lin(argb shr 16), lin(argb shr 8), lin(argb), a)
}

/** Scale an sRGB 0xAARRGGBB colour's channels by [k] (keeps alpha). */
fun darker(argb: Long, k: Float): Long {
    fun ch(shift: Int) = ((((argb shr shift) and 0xFF) * k).toLong().coerceIn(0, 255)) shl shift
    return (argb and 0xFF000000) or ch(16) or ch(8) or ch(0)
}

fun unlit(color: Color4, transparent: Boolean = false, doubleSided: Boolean = false): UnlitMaterial =
    UnlitMaterial.create(if (transparent) BlendingMode.TRANSPARENT else BlendingMode.OPAQUE).apply {
        setBaseColor(color)
        setApplyToneMapping(false)
        if (doubleSided) setCullingMode(MaterialCullingMode.NONE)
    }

fun pbr(color: Color4, metallic: Float, roughness: Float, emissive: Color4? = null, doubleSided: Boolean = false) =
    PhysicallyBasedMaterial.create().apply {
        setBaseColor(color)
        setMetallic(metallic)
        setRoughness(roughness)
        emissive?.let { setEmissiveColor(it) }
        if (doubleSided) setCullingMode(MaterialCullingMode.NONE)
    }

/** Phase colour ramp used by the landscape: 0 deg (resistive) dark blue -> 45 teal -> 90 (capacitive) pale yellow. */
fun phaseColor(phaseDeg: Double): Color4 {
    val stops = arrayOf(
        doubleArrayOf(0.0, 37.0, 52.0, 148.0),
        doubleArrayOf(0.5, 44.0, 162.0, 155.0),
        doubleArrayOf(1.0, 255.0, 237.0, 160.0),
    )
    val x = (phaseDeg / 90.0).coerceIn(0.0, 1.0)
    val i = if (x <= 0.5) 0 else 1
    val t = (x - stops[i][0]) / (stops[i + 1][0] - stops[i][0])
    fun ch(k: Int) = (stops[i][k] + t * (stops[i + 1][k] - stops[i][k])).toLong().coerceIn(0, 255)
    return srgb((0xFFL shl 24) or (ch(1) shl 16) or (ch(2) shl 8) or ch(3))
}

val Entity.transform: TransformComponent get() = components[TransformComponent::class.java]!!
