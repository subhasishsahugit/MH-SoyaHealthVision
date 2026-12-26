package com.mhsoy2.diagnose.ui.diagnose

import android.app.Application
import android.graphics.Bitmap
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.mhsoy2.diagnose.data.remote.AgriIntelLogic
import com.mhsoy2.diagnose.data.remote.AgriIntelRepository
import com.mhsoy2.diagnose.data.remote.AgroWeatherSnapshot
import com.mhsoy2.diagnose.data.remote.FieldLocation
import com.mhsoy2.diagnose.data.remote.GbifPathogenIntel
import com.mhsoy2.diagnose.data.remote.MandiSnapshot
import com.mhsoy2.diagnose.data.remote.NasaPowerBaseline
import com.mhsoy2.diagnose.ml.DiagnosisResult
import com.mhsoy2.diagnose.ml.SoybeanClassifier
import com.mhsoy2.diagnose.model.DiagnosticModel
import com.mhsoy2.diagnose.model.DiseaseCatalog
import com.mhsoy2.diagnose.model.GanjamSite
import com.mhsoy2.diagnose.model.SamplePreset
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class AppTab(val label: String, val largeTitle: String) {
    DIAGNOSE("Diagnose", "Diagnose"),
    GUIDE("Guide", "Field Guide"),
    AUDIT("Audit", "Audit"),
}

data class AgriIntelUiState(
    val activeFieldLocation: FieldLocation = AgriIntelLogic.DEFAULT_FIELD_LOCATION,
    val fieldWeather: AgroWeatherSnapshot? = null,
    val isWeatherLoading: Boolean = false,
    val weatherError: String? = null,
    val hqNasaBaseline: NasaPowerBaseline? = null,
    val isHqNasaLoading: Boolean = false,
    val mandiSnapshot: MandiSnapshot = AgriIntelLogic.referenceMandiSnapshot(0L),
    val isMandiLoading: Boolean = false,
    val siteWeather: Map<String, AgroWeatherSnapshot> = emptyMap(),
    val siteWeatherLoading: Set<String> = emptySet(),
    val siteNasa: Map<String, NasaPowerBaseline> = emptyMap(),
    val siteNasaLoading: Set<String> = emptySet(),
    val gbifByClass: Map<String, GbifPathogenIntel> = emptyMap(),
    val gbifLoading: Set<String> = emptySet(),
)

data class DiagnoseUiState(
    val activeTab: AppTab = AppTab.DIAGNOSE,
    val selectedModel: DiagnosticModel = DiagnosticModel.CONVNEXT_TINY,
    val useHnsrRefine: Boolean = true,
    val useTemperatureScaling: Boolean = true,
    val showRawProbs: Boolean = false,
    val isModelPreparing: Boolean = true,
    val readyModel: DiagnosticModel? = null,
    val selectedBitmap: Bitmap? = null,
    val imageLabel: String? = null,
    val isUserPhoto: Boolean = false,
    val activeSampleId: String? = null,
    val sampleThumbnails: Map<String, Bitmap> = emptyMap(),
    val isAnalyzing: Boolean = false,
    val result: DiagnosisResult? = null,
    val showHeatmap: Boolean = false,
    val guideFilter: String = "All",
    val errorMessage: String? = null,
    val agriIntel: AgriIntelUiState = AgriIntelUiState(),
)

class DiagnoseViewModel(application: Application) : AndroidViewModel(application) {

    private val classifier = SoybeanClassifier(application)
    private val agriRepo = AgriIntelRepository(application)
    private val _uiState = MutableStateFlow(DiagnoseUiState())
    val uiState: StateFlow<DiagnoseUiState> = _uiState.asStateFlow()

    private var preloadJob: Job? = null
    private var recognizeJob: Job? = null

    init {
        preloadModel(DiagnosticModel.CONVNEXT_TINY)
        loadSampleThumbnails()
        refreshFieldWeather(forceRefresh = false)
        refreshMandiRates(forceRefresh = false)
        refreshHqNasaBaseline(forceRefresh = false)
    }

    fun selectTab(tab: AppTab) {
        _uiState.update { it.copy(activeTab = tab) }
    }

    fun setGuideFilter(filter: String) {
        _uiState.update { it.copy(guideFilter = filter) }
    }

    fun toggleHnsrRefine() {
        val next = !_uiState.value.useHnsrRefine
        _uiState.update { it.copy(useHnsrRefine = next) }
        val state = _uiState.value
        if (state.result != null && state.selectedBitmap != null && !state.selectedModel.isUav) {
            recognize()
        }
    }

    fun toggleShowRawProbs(raw: Boolean) {
        _uiState.update { it.copy(showRawProbs = raw) }
    }

    fun selectModel(model: DiagnosticModel) {
        val prev = _uiState.value
        if (prev.selectedModel == model) return
        val shouldRerun = prev.result != null && prev.selectedBitmap != null
        _uiState.update {
            it.copy(
                selectedModel = model,
                result = if (shouldRerun) it.result else null,
                showHeatmap = false,
                errorMessage = null,
            )
        }
        preloadModel(model)
        if (shouldRerun) {
            recognize()
        }
    }

    fun onPhotoFromUri(uri: Uri, sourceLabel: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(errorMessage = null) }
            try {
                val bmp = classifier.loadDisplayBitmapFromUri(uri)
                _uiState.update {
                    it.copy(
                        selectedBitmap = bmp,
                        imageLabel = sourceLabel,
                        isUserPhoto = true,
                        activeSampleId = null,
                        result = null,
                        showHeatmap = false,
                    )
                }
            } catch (t: Throwable) {
                _uiState.update {
                    it.copy(errorMessage = "Could not load photo: ${t.localizedMessage ?: "unknown error"}")
                }
            }
        }
    }

    fun onSampleSelected(sample: SamplePreset) {
        viewModelScope.launch {
            _uiState.update { it.copy(errorMessage = null) }
            try {
                val bmp = classifier.loadDisplayBitmapFromAsset(sample.assetPath)
                val currentModel = _uiState.value.selectedModel
                val targetModel = when {
                    sample.suggestedModel == DiagnosticModel.UAV_MOBILEVIT_V2 -> DiagnosticModel.UAV_MOBILEVIT_V2
                    currentModel == DiagnosticModel.UAV_MOBILEVIT_V2 -> DiagnosticModel.CONVNEXT_TINY
                    else -> currentModel
                }
                _uiState.update {
                    it.copy(
                        selectedModel = targetModel,
                        selectedBitmap = bmp,
                        imageLabel = "Sample · ${sample.label}",
                        isUserPhoto = false,
                        activeSampleId = sample.id,
                        result = null,
                        showHeatmap = false,
                    )
                }
                if (targetModel != currentModel) {
                    preloadModel(targetModel)
                }
            } catch (t: Throwable) {
                _uiState.update {
                    it.copy(errorMessage = "Could not load sample: ${t.localizedMessage ?: "unknown error"}")
                }
            }
        }
    }

    fun recognize() {
        val state = _uiState.value
        val bitmap = state.selectedBitmap ?: return
        val model = state.selectedModel

        recognizeJob?.cancel()
        recognizeJob = viewModelScope.launch {
            _uiState.update {
                it.copy(
                    isAnalyzing = true,
                    errorMessage = null,
                )
            }
            try {
                val res = classifier.classify(
                    displayBitmap = bitmap,
                    model = model,
                    useHnsrRefine = state.useHnsrRefine,
                    useTemperatureScaling = state.useTemperatureScaling,
                    isUserPhoto = state.isUserPhoto,
                )
                _uiState.update {
                    it.copy(
                        isAnalyzing = false,
                        isModelPreparing = false,
                        readyModel = if (res.hnsrApplied) null else model,
                        result = res,
                        showHeatmap = false,
                        showRawProbs = false,
                    )
                }
            } catch (t: Throwable) {
                _uiState.update {
                    it.copy(
                        isAnalyzing = false,
                        errorMessage = "Analysis failed: ${t.localizedMessage ?: "model runtime error"}",
                    )
                }
            }
        }
    }

    fun setShowHeatmap(show: Boolean) {
        _uiState.update { it.copy(showHeatmap = show) }
    }

    fun clearError() {
        _uiState.update { it.copy(errorMessage = null) }
    }

    fun selectDefaultGanjamLocation() {
        val target = AgriIntelLogic.DEFAULT_FIELD_LOCATION
        _uiState.update {
            it.copy(agriIntel = it.agriIntel.copy(activeFieldLocation = target))
        }
        refreshFieldWeather(forceRefresh = false)
    }

    fun useCoarseGpsLocation() {
        val gpsLoc = agriRepo.resolveLastKnownCoarseLocation()
        if (gpsLoc == null) {
            _uiState.update {
                it.copy(errorMessage = "No recent coarse GPS fix available — showing Ganjam HQ.")
            }
            return
        }
        _uiState.update {
            it.copy(agriIntel = it.agriIntel.copy(activeFieldLocation = gpsLoc))
        }
        refreshFieldWeather(forceRefresh = true)
    }

    fun refreshFieldWeather(forceRefresh: Boolean = true) {
        val loc = _uiState.value.agriIntel.activeFieldLocation
        viewModelScope.launch {
            _uiState.update {
                it.copy(agriIntel = it.agriIntel.copy(isWeatherLoading = true, weatherError = null))
            }
            val snap = agriRepo.fetchWeather(loc, forceRefresh = forceRefresh)
            _uiState.update { state ->
                if (state.agriIntel.activeFieldLocation.id != loc.id) return@update state
                state.copy(
                    agriIntel = state.agriIntel.copy(
                        fieldWeather = snap ?: state.agriIntel.fieldWeather,
                        isWeatherLoading = false,
                        weatherError = if (snap == null) "Offline — microclimate unavailable." else null,
                    ),
                )
            }
        }
    }

    fun refreshHqNasaBaseline(forceRefresh: Boolean = false) {
        val hq = AgriIntelLogic.DEFAULT_FIELD_LOCATION
        viewModelScope.launch {
            _uiState.update {
                it.copy(agriIntel = it.agriIntel.copy(isHqNasaLoading = true))
            }
            val baseline = agriRepo.fetchNasaPowerBaseline(hq, forceRefresh = forceRefresh)
            _uiState.update {
                it.copy(
                    agriIntel = it.agriIntel.copy(
                        hqNasaBaseline = baseline ?: it.agriIntel.hqNasaBaseline,
                        isHqNasaLoading = false,
                    ),
                )
            }
        }
    }

    fun refreshMandiRates(forceRefresh: Boolean = true) {
        viewModelScope.launch {
            _uiState.update {
                it.copy(agriIntel = it.agriIntel.copy(isMandiLoading = true))
            }
            val snap = agriRepo.fetchMandiRates(forceRefresh = forceRefresh)
            _uiState.update {
                it.copy(
                    agriIntel = it.agriIntel.copy(
                        mandiSnapshot = snap,
                        isMandiLoading = false,
                    ),
                )
            }
        }
    }

    fun ensureSiteIntel(site: GanjamSite, forceRefresh: Boolean = false) {
        val loc = FieldLocation(
            id = "site_${site.name.lowercase().replace(Regex("[^a-z0-9]+"), "_")}",
            label = site.name,
            lat = site.lat,
            lon = site.lon,
        )
        val cur = _uiState.value.agriIntel
        if (forceRefresh || cur.siteWeather[site.name] == null) {
            if (!cur.siteWeatherLoading.contains(site.name)) {
                viewModelScope.launch {
                    _uiState.update {
                        it.copy(agriIntel = it.agriIntel.copy(siteWeatherLoading = it.agriIntel.siteWeatherLoading + site.name))
                    }
                    val weather = agriRepo.fetchWeather(loc, forceRefresh = forceRefresh)
                    _uiState.update {
                        val updatedMap = if (weather != null) it.agriIntel.siteWeather + (site.name to weather) else it.agriIntel.siteWeather
                        it.copy(
                            agriIntel = it.agriIntel.copy(
                                siteWeather = updatedMap,
                                siteWeatherLoading = it.agriIntel.siteWeatherLoading - site.name,
                            ),
                        )
                    }
                }
            }
        }
        if (forceRefresh || cur.siteNasa[site.name] == null) {
            if (!cur.siteNasaLoading.contains(site.name)) {
                viewModelScope.launch {
                    _uiState.update {
                        it.copy(agriIntel = it.agriIntel.copy(siteNasaLoading = it.agriIntel.siteNasaLoading + site.name))
                    }
                    val nasa = agriRepo.fetchNasaPowerBaseline(loc, forceRefresh = forceRefresh)
                    _uiState.update {
                        val updatedMap = if (nasa != null) it.agriIntel.siteNasa + (site.name to nasa) else it.agriIntel.siteNasa
                        it.copy(
                            agriIntel = it.agriIntel.copy(
                                siteNasa = updatedMap,
                                siteNasaLoading = it.agriIntel.siteNasaLoading - site.name,
                            ),
                        )
                    }
                }
            }
        }
    }

    fun ensureGbifIntel(diseaseKey: String, forceRefresh: Boolean = false) {
        val cur = _uiState.value.agriIntel
        if (!forceRefresh && (cur.gbifByClass.containsKey(diseaseKey) || cur.gbifLoading.contains(diseaseKey))) {
            return
        }
        viewModelScope.launch {
            _uiState.update {
                it.copy(agriIntel = it.agriIntel.copy(gbifLoading = it.agriIntel.gbifLoading + diseaseKey))
            }
            val intel = agriRepo.fetchGbifIntel(diseaseKey, forceRefresh = forceRefresh)
            _uiState.update {
                val nextMap = if (intel != null) it.agriIntel.gbifByClass + (diseaseKey to intel) else it.agriIntel.gbifByClass
                it.copy(
                    agriIntel = it.agriIntel.copy(
                        gbifByClass = nextMap,
                        gbifLoading = it.agriIntel.gbifLoading - diseaseKey,
                    ),
                )
            }
        }
    }

    private fun loadSampleThumbnails() {
        viewModelScope.launch {
            val loaded = mutableMapOf<String, Bitmap>()
            for (sample in DiseaseCatalog.SAMPLES) {
                runCatching {
                    classifier.loadDisplayBitmapFromAsset(sample.assetPath, maxDim = 160)
                }.onSuccess { bmp ->
                    loaded[sample.id] = bmp
                }
            }
            _uiState.update { it.copy(sampleThumbnails = loaded) }
        }
    }

    private fun preloadModel(model: DiagnosticModel) {
        preloadJob?.cancel()
        preloadJob = viewModelScope.launch {
            _uiState.update { it.copy(isModelPreparing = true) }
            try {
                classifier.preload(model)
                _uiState.update {
                    if (it.selectedModel == model) {
                        it.copy(isModelPreparing = false, readyModel = model)
                    } else {
                        it
                    }
                }
            } catch (t: Throwable) {
                _uiState.update {
                    it.copy(
                        isModelPreparing = false,
                        errorMessage = "Failed to initialize ${model.displayName}: ${t.localizedMessage}",
                    )
                }
            }
        }
    }

    override fun onCleared() {
        classifier.close()
        super.onCleared()
    }
}
