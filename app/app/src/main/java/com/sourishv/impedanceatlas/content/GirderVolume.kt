package com.sourishv.impedanceatlas.content

import android.util.Log
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import com.pico.spatial.core.ecs.AccessibilityComponent
import com.pico.spatial.core.math.Vector3
import com.pico.spatial.ui.design.PicoTheme
import com.pico.spatial.ui.foundation.content.SpatialView
import com.pico.spatial.ui.foundation.content.setAccessibilityActions
import com.pico.spatial.ui.foundation.gesture.TargetEntity
import com.pico.spatial.ui.foundation.gesture.detectSpatialTapGesture
import com.pico.spatial.ui.platform.containers.LocalSpatialNavigator
import com.sourishv.impedanceatlas.AtlasState
import com.sourishv.impedanceatlas.SPECTRUM_CONTAINER
import com.sourishv.impedanceatlas.scene.GirderScene
import com.sourishv.impedanceatlas.scene.transform
import com.sourishv.impedanceatlas.ui.HeaderPanel
import com.sourishv.impedanceatlas.ui.SpotLabel
import kotlinx.coroutines.delay

private const val TAG = "ImpedanceAtlas"
private const val HEADER = "header"
private const val LABEL = "spot-label"

/** The main volume: the girder at true scale, its inspection markers and the time controls. */
@Composable
fun GirderVolume() {
    val context = LocalContext.current
    val navigator = LocalSpatialNavigator.current
    val scene = remember { GirderScene(AtlasState.data) }
    val openSpectrum = { navigator.openWindowContainer(SPECTRUM_CONTAINER, "main") }
    // Pointer taps and the accessibility "Inspect" action share this.
    val inspect = { id: String ->
        Log.i(TAG, "inspect $id")
        AtlasState.spotId = id
        openSpectrum()
    }

    // Play: one inspection every 1.3 s, stopping at month 24.
    LaunchedEffect(AtlasState.playing) {
        while (AtlasState.playing) {
            delay(1300)
            if (AtlasState.monthIndex >= AtlasState.lastIndex) AtlasState.playing = false
            else AtlasState.monthIndex += 1
        }
    }

    SpatialView(
        modifier =
            Modifier.fillMaxSize().pointerInput(Unit) {
                detectSpatialTapGesture(context, TargetEntity.any { GirderScene.spotIdOf(it) != null }) { tap ->
                    GirderScene.spotIdOf(tap.targetEntity)?.let(inspect)
                }
            },
        attachments = {
            AttachmentPanel(HEADER) { PicoTheme { HeaderPanel(onOpenSpectrum = openSpectrum) } }
            AttachmentPanel(LABEL) { PicoTheme { SpotLabel() } }
        },
        update = { _, attachments ->
            // Re-runs whenever the month or the selected spot changes.
            scene.applyMonth(AtlasState.monthIndex)
            scene.select(AtlasState.spotId)
            attachments.entity(LABEL)?.transform?.setPosition(scene.labelAnchor(AtlasState.spotId))
        },
    ) { content, attachments ->
        // Volume is 1.4 x 0.8 x 0.5 m (centre origin). Piers stand on the volume floor (y = -0.40).
        scene.root.transform.setPosition(Vector3(0f, -0.23f, -0.03f))
        content.addEntity(scene.root)
        attachments.entity(HEADER)?.let {
            it.transform.setPosition(Vector3(0f, 0.25f, 0.05f))
            content.addEntity(it)
        }
        attachments.entity(LABEL)?.let { scene.root.addChild(it) }
        // Each marker is a public accessibility node (label = spot, value = health), so screen
        // readers and `pico-cli interact` can inspect spots without pointing at them.
        for ((id, marker) in scene.markerEntities) {
            marker.components.set(
                AccessibilityComponent(label = "${scene.spotName(id)} inspection spot").apply { isAccessibilityElement = true }
            )
            content.setAccessibilityActions(entity = marker, semanticId = "girder.spot.$id") {
                onClick(label = "Inspect") {
                    inspect(id)
                    true
                }
            }
        }
        scene.applyMonth(AtlasState.monthIndex)
        Log.i(TAG, "girder scene ready")
    }
}
