package com.sourishv.impedanceatlas.platform

import android.app.Application
import com.pico.spatial.ui.foundation.dsl.launch
import com.sourishv.impedanceatlas.mainApp

class SpatialApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        launch(::mainApp)
    }
}
