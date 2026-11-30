package com.sourishv.impedanceatlas.content

import android.util.Log
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.CustomAccessibilityAction
import com.pico.spatial.core.ecs.AccessibilityComponent
import com.pico.spatial.core.ecs.CollisionComponent
import com.pico.spatial.core.ecs.InteractableComponent
import com.pico.spatial.core.ecs.resource.PhysicsMaterialResource
import com.pico.spatial.core.ecs.resource.ShapeResource
import com.pico.spatial.core.math.Vector3
import com.pico.spatial.ui.design.PicoTheme
import com.pico.spatial.ui.foundation.content.SpatialView
import com.pico.spatial.ui.foundation.content.setAccessibilityActions
import com.pico.spatial.ui.foundation.gesture.TargetEntity
import com.pico.spatial.ui.foundation.gesture.detectSpatialDragGesture
import com.pico.spatial.ui.platform.LengthUnit
import com.pico.spatial.ui.platform.LocalPhysicalLengthConverter
import com.sourishv.impedanceatlas.AtlasState
import com.sourishv.impedanceatlas.data.formatMonth
import com.sourishv.impedanceatlas.data.formatOhms
import com.sourishv.impedanceatlas.scene.SpectrumScene
import com.sourishv.impedanceatlas.scene.transform
import com.sourishv.impedanceatlas.ui.ReportPanel

private const val TAG = "ImpedanceAtlas"
private const val REPORT = "report"

/** Second volume: the selected spot's spectrum as a 3D curve with its Bode shadows, plus the report. */
@Composable
fun SpectrumVolume() {
    val context = LocalContext.current
    val density = LocalDensity.current
    val converter = LocalPhysicalLengthConverter.current
    val scene = remember { SpectrumScene(AtlasState.data) }
    var yaw by remember { mutableFloatStateOf(-24f) }
    var pitch by remember { mutableFloatStateOf(14f) }

    SpatialView(
        modifier =
            Modifier.fillMaxSize().pointerInput(Unit) {
                detectSpatialDragGesture(context, TargetEntity.hit(scene.root)) { drag ->
                    // Drag (pixels) -> metres -> degrees: 1 cm of hand travel turns the plot ~3 degrees.
                    val dx = with(density) { converter.dpToLength(drag.dragAmount.x.toDp(), LengthUnit.Meters) }
                    val dy = with(density) { converter.dpToLength(drag.dragAmount.y.toDp(), LengthUnit.Meters) }
                    yaw = (yaw + dx * 300f).coerceIn(-38f, 38f)
                    pitch = (pitch + dy * 300f).coerceIn(-8f, 40f)
                    scene.setOrientation(yaw, pitch)
                }
            },
        attachments = { AttachmentPanel(REPORT) { PicoTheme { ReportPanel() } } },
        update = { _, _ ->
            // Re-runs whenever the spot, month or view mode changes.
            val run = AtlasState.run
            scene.show(AtlasState.location, AtlasState.monthIndex, AtlasState.mode)
            scene.root.components.get(AccessibilityComponent::class.java)?.value =
                "${AtlasState.location.name}, month ${formatMonth(run.month)}: ${run.health.label}, " +
                    "${formatOhms(run.zLowOhm)} at 0.1 Hz. ${AtlasState.mode.label}."
        },
    ) { content, attachments ->
        // Volume is 1.4 x 0.8 x 0.7 m (centre origin): plot box on the left, report on the right.
        scene.root.transform.setPosition(Vector3(-0.26f, -0.02f, -0.02f))
        scene.setOrientation(yaw, pitch)
        val grab = Vector3(SpectrumScene.SX + 0.1f, SpectrumScene.SY + 0.1f, SpectrumScene.SZ + 0.1f)
        scene.root.components.set(CollisionComponent(listOf(ShapeResource.createBox(grab)), PhysicsMaterialResource()))
        scene.root.components.set(InteractableComponent())
        scene.root.components.set(
            AccessibilityComponent(label = "Impedance spectrum plot").apply { isAccessibilityElement = true }
        )
        fun turn(dYaw: Float, dPitch: Float = 0f): Boolean {
            yaw = (yaw + dYaw).coerceIn(-38f, 38f)
            pitch = (pitch + dPitch).coerceIn(-8f, 40f)
            scene.setOrientation(yaw, pitch)
            return true
        }
        content.setAccessibilityActions(entity = scene.root, semanticId = "spectrum.plot") {
            customActions = listOf(
                CustomAccessibilityAction("Turn left") { turn(-15f) },
                CustomAccessibilityAction("Turn right") { turn(15f) },
                CustomAccessibilityAction("Reset view") { yaw = -24f; pitch = 14f; turn(0f) },
            )
        }
        content.addEntity(scene.root)
        attachments.entity(REPORT)?.let {
            it.transform.setPosition(Vector3(0.40f, 0f, 0.08f))
            content.addEntity(it)
        }
        Log.i(TAG, "spectrum scene ready")
    }
}
