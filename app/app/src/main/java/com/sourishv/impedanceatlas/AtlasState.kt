package com.sourishv.impedanceatlas

import android.content.Context
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.sourishv.impedanceatlas.data.EisDataset
import com.sourishv.impedanceatlas.data.Location
import com.sourishv.impedanceatlas.data.Run

/** How the spectrum volume draws the selected spot. */
enum class SpectrumMode(val label: String) {
    CURVE("Spectrum curve"),
    LANDSCAPE("24-month landscape"),
}

/**
 * State shared by the girder volume and the spectrum volume. Both containers run in this process on
 * the main thread, so Compose snapshot state keeps them in step.
 */
object AtlasState {
    lateinit var data: EisDataset
        private set

    /** Inspection spot shown in the spectrum volume. */
    var spotId by mutableStateOf("bearing_n")

    /** Index into [EisDataset.months] (0..8 -> month 0..24). */
    var monthIndex by mutableIntStateOf(0)

    var playing by mutableStateOf(false)
    var mode by mutableStateOf(SpectrumMode.CURVE)

    fun load(context: Context) {
        if (!::data.isInitialized) data = EisDataset.load(context.applicationContext)
    }

    val location: Location get() = data.location(spotId)
    val run: Run get() = location.runs[monthIndex]
    val month: Float get() = data.months[monthIndex]
    val lastIndex: Int get() = data.months.size - 1
}
