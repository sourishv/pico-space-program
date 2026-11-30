package com.sourishv.impedanceatlas

import com.pico.spatial.ui.design.PicoTheme
import com.pico.spatial.ui.foundation.dsl.DefaultWindowContainer
import com.pico.spatial.ui.foundation.dsl.Form
import com.pico.spatial.ui.foundation.dsl.Placement
import com.pico.spatial.ui.foundation.dsl.SpatialAppScope
import com.pico.spatial.ui.foundation.dsl.WindowContainer
import com.pico.spatial.ui.foundation.dsl.WindowContainerSize
import com.pico.spatial.ui.platform.LengthUnit
import com.sourishv.impedanceatlas.content.GirderVolume
import com.sourishv.impedanceatlas.content.SpectrumVolume

/** Id of the second volume (spectrum + report). The girder volume is the default container (manifest). */
const val SPECTRUM_CONTAINER = "spectrum"

fun mainApp(scope: SpatialAppScope) =
    with(scope) {
        DefaultWindowContainer { PicoTheme { GirderVolume() } }

        WindowContainer(
            id = SPECTRUM_CONTAINER,
            form = Form.Volumetric,
            defaultSize = WindowContainerSize(1.4f, 0.8f, 0.7f, LengthUnit.Meters),
            enableMaterialBackground = false,
            placement = { containers.firstOrNull()?.let { Placement.right(it) } ?: Placement.none() },
        ) {
            PicoTheme { SpectrumVolume() }
        }
    }
