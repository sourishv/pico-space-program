package com.sourishv.impedanceatlas.scene

import com.pico.spatial.core.ecs.AccessibilityComponent
import com.pico.spatial.core.ecs.CollisionComponent
import com.pico.spatial.core.ecs.Entity
import com.pico.spatial.core.ecs.HoverEffectComponent
import com.pico.spatial.core.ecs.InteractableComponent
import com.pico.spatial.core.ecs.ModelComponent
import com.pico.spatial.core.ecs.ModelEntity
import com.pico.spatial.core.ecs.resource.Material
import com.pico.spatial.core.ecs.resource.MeshResource
import com.pico.spatial.core.ecs.resource.PhysicsMaterialResource
import com.pico.spatial.core.ecs.resource.ShapeResource
import com.pico.spatial.core.math.EulerAngles
import com.pico.spatial.core.math.Vector3
import com.sourishv.impedanceatlas.data.EisDataset
import com.sourishv.impedanceatlas.data.Health
import com.sourishv.impedanceatlas.data.formatMonth
import com.sourishv.impedanceatlas.data.formatOhms

/**
 * A 1.2 m steel I-girder (true scale) on two concrete piers, with one glowing marker per EIS inspection
 * spot. Frame: x along the span (-0.6..0.6 m), y up (0 = underside of the bottom flange), z towards the
 * viewer. Markers are coloured by coating health at the selected month; a rust patch grows with damage.
 */
class GirderScene(private val data: EisDataset) {
    /** Where each spot sits on the steel surface, and the surface normal there. */
    private class Anchor(val surface: Vector3, val normal: Vector3)

    private val anchors = mapOf(
        // Bearing areas: on the bottom flange over the bearing pads, where debris and water collect
        // (and clear of the bearing stiffeners from any front viewpoint).
        "bearing_n" to Anchor(Vector3(-0.54f, 0.02f, 0.10f), Vector3(0f, 1f, 0f)),
        "bearing_s" to Anchor(Vector3(0.54f, 0.02f, 0.10f), Vector3(0f, 1f, 0f)),
        "drip_edge" to Anchor(Vector3(0.15f, 0.02f, 0.12f), Vector3(0f, 1f, 0f)),
        "weld_toe" to Anchor(Vector3(-0.178f, 0.17f, 0.006f), Vector3(0f, 0f, 1f)),
        "splice" to Anchor(Vector3(0.30f, 0.17f, 0.014f), Vector3(0f, 0f, 1f)),
        "web_mid" to Anchor(Vector3(0.0f, 0.22f, 0.006f), Vector3(0f, 0f, 1f)),
        "top_flange" to Anchor(Vector3(-0.35f, 0.34f, 0.09f), Vector3(0f, 1f, 0f)),
        "bottom_mid" to Anchor(Vector3(-0.08f, 0.02f, 0.12f), Vector3(0f, 1f, 0f)),
    )

    val root = Entity().apply { setName("girder_root") }
    private val markers = HashMap<String, ModelEntity>()
    private val halos = HashMap<String, ModelEntity>()
    private val rust = HashMap<String, ModelEntity>()
    // Shared by all markers and swapped as the month changes. Resources are reference-counted by the
    // entities using them, so without toGlobal() a health colour that no marker currently shows would be
    // released, and switching a marker back to it would crash. These live as long as the app.
    private val coreMat: Map<Health, Material> =
        Health.entries.associateWith { unlit(srgb(it.argb)).apply { toGlobal() } }
    private val haloMat: Map<Health, Material> =
        Health.entries.associateWith { unlit(srgb(it.argb, 0.30f), transparent = true).apply { toGlobal() } }
    private val ring: ModelEntity

    init {
        val paint = pbr(srgb(0xFFA9BCCD), metallic = 0f, roughness = 0.5f)
        val concrete = pbr(srgb(0xFFDAD6CC), metallic = 0f, roughness = 0.9f)
        val rubber = pbr(srgb(0xFF3A3A3A), metallic = 0f, roughness = 0.85f)
        val boltMat = pbr(srgb(0xFFC9CED3), metallic = 0.3f, roughness = 0.4f)

        fun box(name: String, size: Vector3, at: Vector3, mat: Material) =
            ModelEntity(MeshResource.createBox(size), mat).also {
                it.setName(name)
                it.transform.setPosition(at)
                root.addChild(it)
            }

        box("bottom_flange", Vector3(1.2f, 0.02f, 0.30f), Vector3(0f, 0.01f, 0f), paint)
        box("top_flange", Vector3(1.2f, 0.02f, 0.30f), Vector3(0f, 0.33f, 0f), paint)
        box("web", Vector3(1.2f, 0.30f, 0.012f), Vector3(0f, 0.17f, 0f), paint)
        box("stiffener", Vector3(0.012f, 0.30f, 0.14f), Vector3(-0.20f, 0.17f, 0.076f), paint)
        for (x in listOf(-0.44f, 0.44f)) for (z in listOf(0.076f, -0.076f)) {
            box("bearing_stiffener", Vector3(0.014f, 0.30f, 0.14f), Vector3(x, 0.17f, z), paint)
        }
        box("splice_plate", Vector3(0.18f, 0.22f, 0.008f), Vector3(0.30f, 0.17f, 0.010f), paint)
        for (x in listOf(0.25f, 0.35f)) for (y in listOf(0.09f, 0.135f, 0.205f, 0.25f)) {
            ModelEntity(MeshResource.createCylinder(0.008f, 0.0075f), boltMat).also {
                it.setName("bolt")
                it.transform.setPosition(Vector3(x, y, 0.018f))
                it.transform.setEulerAngles(EulerAngles(90f, 0f, 0f))
                root.addChild(it)
            }
        }
        for (x in listOf(-0.55f, 0.55f)) {
            box("bearing_pad", Vector3(0.18f, 0.03f, 0.26f), Vector3(x, -0.015f, 0f), rubber)
            box("pier", Vector3(0.26f, 0.14f, 0.38f), Vector3(x, -0.10f, 0f), concrete)
        }

        val rustMat = pbr(srgb(0xFFB5562A), metallic = 0f, roughness = 0.95f)
        val unitSphere = MeshResource.createSphere(1f)
        for (loc in data.locations) {
            val a = anchors[loc.id] ?: continue
            // Rust patch: a flattened sphere centred on the surface, scaled by damage in applyMonth().
            rust[loc.id] = ModelEntity(unitSphere, rustMat).also {
                it.setName("rust_${loc.id}")
                it.transform.setPosition(a.surface + a.normal * 0.001f)
                it.isEnabledSafe(false)
                root.addChild(it)
            }
            val core = ModelEntity(MeshResource.createSphere(0.02f), coreMat.getValue(Health.HEALTHY))
            core.setName("marker_${loc.id}")
            core.transform.setPosition(a.surface + a.normal * 0.026f)
            core.components.set(
                CollisionComponent(listOf(ShapeResource.createSphere(0.04f)), PhysicsMaterialResource())
            )
            core.components.set(InteractableComponent())
            core.components.set(HoverEffectComponent())
            val halo = ModelEntity(MeshResource.createSphere(0.036f), haloMat.getValue(Health.HEALTHY))
            halo.setName("halo_${loc.id}")
            core.addChild(halo)
            root.addChild(core)
            markers[loc.id] = core
            halos[loc.id] = halo
        }

        ring = ModelEntity(MeshResource.createTorus(0.056f, 0.049f), unlit(srgb(0xFFFFFFFF))).also {
            it.setName("selection_ring")
            it.transform.setEulerAngles(EulerAngles(90f, 0f, 0f))
            root.addChild(it)
        }
    }

    /** Recolour markers and grow rust for inspection [monthIndex]. */
    fun applyMonth(monthIndex: Int) {
        for (loc in data.locations) {
            val run = loc.runs[monthIndex]
            markers[loc.id]?.setMaterial(coreMat.getValue(run.health))
            halos[loc.id]?.setMaterial(haloMat.getValue(run.health))
            val a = anchors[loc.id] ?: continue
            rust[loc.id]?.let { patch ->
                // Rust shows from ~30 % damage (about when a spot turns Caution) and spreads as it fails.
                val d = run.damage
                patch.isEnabledSafe(d > 0.3f)
                val r = 0.015f + 0.07f * ((d - 0.3f) / 0.7f).coerceIn(0f, 1f)
                val flat = 0.0035f
                patch.transform.setScaleVector(
                    Vector3(
                        if (a.normal.x != 0f) flat else r,
                        if (a.normal.y != 0f) flat else r,
                        if (a.normal.z != 0f) flat else r,
                    )
                )
            }
            markers[loc.id]?.components?.get(AccessibilityComponent::class.java)?.value =
                "${run.health.label}: ${formatOhms(run.zLowOhm)} at 0.1 Hz, month ${formatMonth(run.month)}"
        }
    }

    /** Marker entities by spot id, for accessibility wiring. */
    val markerEntities: Map<String, ModelEntity> get() = markers

    fun spotName(spotId: String): String = data.location(spotId).name

    /** Put the white selection ring around [spotId]'s marker, facing the way the marker's surface faces. */
    fun select(spotId: String) {
        val a = anchors[spotId] ?: return
        ring.transform.setPosition(a.surface + a.normal * 0.026f)
        ring.transform.setEulerAngles(if (a.normal.y != 0f) EulerAngles(0f, 0f, 0f) else EulerAngles(90f, 0f, 0f))
    }

    /** Position (girder frame) just above a spot, for its floating label. */
    fun labelAnchor(spotId: String): Vector3 {
        val a = anchors.getValue(spotId)
        return Vector3(a.surface.x, a.surface.y + 0.085f, 0.19f)
    }

    companion object {
        fun spotIdOf(entity: Entity?): String? =
            entity?.getName()?.takeIf { it.startsWith("marker_") }?.removePrefix("marker_")
    }
}

private fun ModelEntity.setMaterial(m: Material) {
    components[ModelComponent::class.java]?.materials?.set(0, m)
}

private fun Entity.isEnabledSafe(on: Boolean) {
    enabled = on
}
