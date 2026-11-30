package com.sourishv.impedanceatlas.platform

import android.app.Application
import com.pico.spatial.ui.foundation.dsl.launch
import com.sourishv.impedanceatlas.AtlasState
import com.sourishv.impedanceatlas.mainApp

class SpatialApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        // ~0.4 MB of JSON from assets/eis_dataset.json; parsed once, shared by both volumes.
        AtlasState.load(this)
        launch(::mainApp)
    }
}
