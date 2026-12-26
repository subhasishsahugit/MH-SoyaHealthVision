package com.mhsoy2.diagnose.ui.diagnose

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.spring
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.Orientation
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.draggable
import androidx.compose.foundation.gestures.rememberDraggableState
import androidx.compose.foundation.gestures.rememberTransformableState
import androidx.compose.foundation.gestures.transformable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.MenuBook
import androidx.compose.material.icons.automirrored.rounded.MenuBook
import androidx.compose.material.icons.outlined.Assessment
import androidx.compose.material.icons.outlined.CameraAlt
import androidx.compose.material.icons.outlined.CenterFocusStrong
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.rounded.Assessment
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.CenterFocusStrong
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.OpenInFull
import androidx.compose.material.icons.rounded.PhotoLibrary
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material.icons.rounded.WarningAmber
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.lerp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.mhsoy2.diagnose.ml.ClassProbability
import com.mhsoy2.diagnose.ml.DiagnosisResult
import com.mhsoy2.diagnose.model.DiagnosticModel
import com.mhsoy2.diagnose.model.DiseaseCatalog
import com.mhsoy2.diagnose.model.DiseaseInfo
import com.mhsoy2.diagnose.model.GanjamSite
import com.mhsoy2.diagnose.model.SamplePreset
import com.mhsoy2.diagnose.model.SeverityLevel
import com.mhsoy2.diagnose.ui.theme.AppleTheme
import dev.chrisbanes.haze.HazeState
import dev.chrisbanes.haze.hazeSource
import kotlinx.coroutines.launch
import java.io.File
import java.util.Locale

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DiagnoseScreen(
    viewModel: DiagnoseViewModel = viewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val c = AppleTheme.colors
    val context = LocalContext.current
    val haptic = LocalHapticFeedback.current
    val scope = rememberCoroutineScope()
    val snackbarHostState = remember { SnackbarHostState() }
    val hazeState = remember { HazeState() }

    var pendingCameraUriString by rememberSaveable { mutableStateOf<String?>(null) }
    var showZoomDialog by remember { mutableStateOf(false) }
    var showModelInfoSheet by remember { mutableStateOf(false) }
    var showProbabilitiesSheet by remember { mutableStateOf(false) }
    var showSearchSheet by remember { mutableStateOf(false) }
    var isTabBarMinimized by remember { mutableStateOf(false) }
    var activeDiseaseSheet by remember { mutableStateOf<DiseaseInfo?>(null) }
    var activeSiteSheet by remember { mutableStateOf<GanjamSite?>(null) }

    val takePictureLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.TakePicture(),
    ) { success ->
        val uriStr = pendingCameraUriString
        if (success && uriStr != null) {
            viewModel.onPhotoFromUri(Uri.parse(uriStr), "Camera Photo")
        }
    }

    val launchCameraCapture: () -> Unit = {
        try {
            val uri = createCaptureUri(context)
            pendingCameraUriString = uri.toString()
            takePictureLauncher.launch(uri)
        } catch (t: Throwable) {
            scope.launch {
                snackbarHostState.showSnackbar("Unable to open camera: ${t.localizedMessage}")
            }
        }
    }

    val cameraPermissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission(),
    ) { granted ->
        if (granted) {
            launchCameraCapture()
        } else {
            scope.launch {
                snackbarHostState.showSnackbar("Camera access is needed to photograph a leaf.")
            }
        }
    }

    // Coarse GPS permission strictly requested when user explicitly taps "Use GPS"
    val coarseLocationLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission(),
    ) { granted ->
        if (granted) {
            viewModel.useCoarseGpsLocation()
        } else {
            scope.launch {
                snackbarHostState.showSnackbar("Location denied — showing Ganjam HQ weather.")
            }
        }
    }

    val onRequestCoarseGps: () -> Unit = {
        val granted = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.ACCESS_COARSE_LOCATION,
        ) == PackageManager.PERMISSION_GRANTED
        if (granted) {
            viewModel.useCoarseGpsLocation()
        } else {
            coarseLocationLauncher.launch(Manifest.permission.ACCESS_COARSE_LOCATION)
        }
    }

    val legacyGalleryLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.GetContent(),
    ) { uri ->
        if (uri != null) {
            viewModel.onPhotoFromUri(uri, "Library Photo")
        }
    }

    val photoPickerLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia(),
    ) { uri ->
        if (uri != null) {
            viewModel.onPhotoFromUri(uri, "Library Photo")
        }
    }

    val onTakePhotoClick: () -> Unit = {
        val granted = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.CAMERA,
        ) == PackageManager.PERMISSION_GRANTED
        if (granted) {
            launchCameraCapture()
        } else {
            cameraPermissionLauncher.launch(Manifest.permission.CAMERA)
        }
    }

    val onUploadPhotoClick: () -> Unit = {
        try {
            photoPickerLauncher.launch(
                PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly),
            )
        } catch (_: Throwable) {
            legacyGalleryLauncher.launch("image/*")
        }
    }

    LaunchedEffect(state.activeTab) {
        isTabBarMinimized = false
    }

    LaunchedEffect(state.errorMessage) {
        val msg = state.errorMessage
        if (msg != null) {
            snackbarHostState.showSnackbar(msg)
            viewModel.clearError()
        }
    }

    LaunchedEffect(state.result) {
        if (state.result != null) {
            haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
        }
    }

    Scaffold(
        containerColor = c.bgGrouped,
        snackbarHost = {
            SnackbarHost(
                hostState = snackbarHostState,
                modifier = Modifier.padding(bottom = 96.dp),
            )
        },
    ) { innerPadding ->
        Box(modifier = Modifier.fillMaxSize()) {
            when (state.activeTab) {
                AppTab.DIAGNOSE -> DiagnoseTabContent(
                    state = state,
                    contentPadding = innerPadding,
                    hazeState = hazeState,
                    onScrollMinimize = { isTabBarMinimized = it },
                    onShowInfo = { showModelInfoSheet = true },
                    onSelectModel = viewModel::selectModel,
                    onToggleHnsr = viewModel::toggleHnsrRefine,
                    onToggleHeatmap = viewModel::setShowHeatmap,
                    onOpenZoom = { showZoomDialog = true },
                    onSampleClick = viewModel::onSampleSelected,
                    onTakePhoto = onTakePhotoClick,
                    onUploadPhoto = onUploadPhotoClick,
                    onAnalyze = viewModel::recognize,
                    onOpenProbabilities = { showProbabilitiesSheet = true },
                    onOpenDiseaseDetail = { info -> activeDiseaseSheet = info },
                    onSelectGanjamHq = viewModel::selectDefaultGanjamLocation,
                    onRequestCoarseGps = onRequestCoarseGps,
                    onRefreshWeather = { viewModel.refreshFieldWeather(forceRefresh = true) },
                )

                AppTab.GUIDE -> FieldGuideScreen(
                    activeFilter = state.guideFilter,
                    agriIntel = state.agriIntel,
                    onFilterChange = viewModel::setGuideFilter,
                    onRefreshMandi = { viewModel.refreshMandiRates(forceRefresh = true) },
                    onEnsureSiteIntel = viewModel::ensureSiteIntel,
                    onEnsureGbifIntel = viewModel::ensureGbifIntel,
                    onScrollMinimize = { isTabBarMinimized = it },
                    hazeState = hazeState,
                    contentPadding = innerPadding,
                )

                AppTab.AUDIT -> AuditScreen(
                    nasaBaseline = state.agriIntel.hqNasaBaseline,
                    isNasaLoading = state.agriIntel.isHqNasaLoading,
                    onRefreshNasa = { viewModel.refreshHqNasaBaseline(forceRefresh = true) },
                    onScrollMinimize = { isTabBarMinimized = it },
                    hazeState = hazeState,
                    contentPadding = innerPadding,
                )
            }

            // Soft bottom edge scrim preserves content contrast while allowing real Haze refraction behind the dock
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(104.dp)
                    .align(Alignment.BottomCenter)
                    .background(
                        Brush.verticalGradient(
                            0.0f to Color.Transparent,
                            0.55f to c.bgGrouped.copy(alpha = 0.56f),
                            1.0f to c.bgGrouped.copy(alpha = 0.86f),
                        ),
                    ),
            )

            // iOS 26 Liquid Glass Capsule + Detached Trailing Search Circle (21pt inset!)
            LiquidGlassBottomDock(
                activeTab = state.activeTab,
                minimized = isTabBarMinimized,
                hazeState = hazeState,
                onSelectTab = { tab ->
                    isTabBarMinimized = false
                    viewModel.selectTab(tab)
                },
                onExpand = { isTabBarMinimized = false },
                onSearchClick = { showSearchSheet = true },
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .navigationBarsPadding()
                    .padding(start = 21.dp, end = 21.dp, bottom = 21.dp),
            )
        }
    }

    if (showSearchSheet) {
        GlobalSearchSheet(
            mandiRows = state.agriIntel.mandiSnapshot.rows,
            gbifByClass = state.agriIntel.gbifByClass,
            onDismiss = { showSearchSheet = false },
            onSelectDisease = { info ->
                showSearchSheet = false
                activeDiseaseSheet = info
            },
            onSelectSite = { site ->
                showSearchSheet = false
                activeSiteSheet = site
            },
        )
    }

    if (showModelInfoSheet) {
        ModalBottomSheet(
            onDismissRequest = { showModelInfoSheet = false },
            sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = false),
            containerColor = c.bgGrouped,
            dragHandle = { BottomSheetDefaults.DragHandle() },
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 16.dp)
                    .padding(bottom = 32.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "On-Device Models",
                        style = MaterialTheme.typography.headlineMedium,
                        color = c.label,
                    )
                    TextButton(onClick = { showModelInfoSheet = false }) {
                        Text("Done", color = c.accentText, fontWeight = FontWeight.SemiBold)
                    }
                }
                InsetGroupCard {
                    DiagnosticModel.entries.forEachIndexed { idx, m ->
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = 16.dp, vertical = 12.dp),
                            verticalArrangement = Arrangement.spacedBy(2.dp),
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                            ) {
                                Text(m.displayName, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.SemiBold, color = c.label)
                                Text(m.taskBadge, style = MaterialTheme.typography.labelSmall, color = c.accentText)
                            }
                            Text(m.paramsLabel, style = MaterialTheme.typography.bodySmall, color = c.labelSecondary)
                            Text(
                                text = if (m.isUav) {
                                    "Aerial canopy test: 99.47% Acc (3 errors / 567 frames)."
                                } else {
                                    "Date-blocked 5-diseased F1: ${m.cvDateBlocked5DisF1} · Group: ${m.cvGroup5DisF1} · Temp T = ${String.format(Locale.US, "%.2f", m.temperatureScale)}"
                                },
                                style = MaterialTheme.typography.bodySmall,
                                color = c.labelSecondary,
                            )
                        }
                        if (idx < DiagnosticModel.entries.lastIndex) InsetDivider()
                    }
                }
                InsetSectionFooter("All four FP32 ONNX models (including the 448×448 MobileViT-v2 Residual-HNSR specialist) run offline on your phone. Only one session resides in memory at a time.")
            }
        }
    }

    if (showProbabilitiesSheet && state.result != null) {
        val result = state.result!!
        ModalBottomSheet(
            onDismissRequest = { showProbabilitiesSheet = false },
            sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
            containerColor = c.bgGrouped,
            dragHandle = { BottomSheetDefaults.DragHandle() },
        ) {
            val activeList = if (state.showRawProbs) result.rawProbabilities else result.probabilities
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 16.dp)
                    .padding(bottom = 32.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "Class Probabilities",
                        style = MaterialTheme.typography.headlineMedium,
                        color = c.label,
                    )
                    TextButton(onClick = { showProbabilitiesSheet = false }) {
                        Text("Done", color = c.accentText, fontWeight = FontWeight.SemiBold)
                    }
                }

                if (!result.model.isUav) {
                    AppleSegmentedControl(
                        items = listOf(
                            if (result.hnsrApplied) "Fused (HNSR)" else "Calibrated",
                            "Raw Softmax",
                        ),
                        selectedIndex = if (state.showRawProbs) 1 else 0,
                        onSelected = { idx -> viewModel.toggleShowRawProbs(idx == 1) },
                    )
                }

                InsetGroupCard {
                    activeList.forEachIndexed { idx, item ->
                        ProbabilityRow(item = item, isTop = idx == 0)
                        if (idx < activeList.lastIndex) InsetDivider()
                    }
                }

                InsetSectionFooter(
                    if (!result.model.isUav) {
                        "Temperature scaling T = ${String.format(Locale.US, "%.2f", result.model.temperatureScale)} fitted on validation fold. Residual-HNSR preserves total necrotic mass while re-weighting rust, frog-eye, and septoria."
                    } else {
                        "Four-class aerial canopy softmax output."
                    },
                )
            }
        }
    }

    activeDiseaseSheet?.let { info ->
        DiseaseDetailSheet(
            info = info,
            gbifIntel = state.agriIntel.gbifByClass[info.key],
            isGbifLoading = state.agriIntel.gbifLoading.contains(info.key),
            onEnsureGbif = { force -> viewModel.ensureGbifIntel(info.key, force) },
            onDismiss = { activeDiseaseSheet = null },
        )
    }

    activeSiteSheet?.let { site ->
        GanjamSiteDetailSheet(
            site = site,
            weather = state.agriIntel.siteWeather[site.name],
            isWeatherLoading = state.agriIntel.siteWeatherLoading.contains(site.name),
            nasaBaseline = state.agriIntel.siteNasa[site.name],
            isNasaLoading = state.agriIntel.siteNasaLoading.contains(site.name),
            onEnsureIntel = { force -> viewModel.ensureSiteIntel(site, force) },
            onDismiss = { activeSiteSheet = null },
        )
    }

    val activeBitmap = if (state.showHeatmap && state.result != null) {
        state.result!!.heatmapBitmap
    } else {
        state.selectedBitmap
    }
    if (showZoomDialog && activeBitmap != null) {
        ZoomableSpecimenDialog(
            bitmap = activeBitmap,
            onDismiss = { showZoomDialog = false },
        )
    }
}

@Composable
private fun ZoomableSpecimenDialog(
    bitmap: Bitmap,
    onDismiss: () -> Unit,
) {
    val reducedMotion = AppleTheme.reducedMotion
    val density = LocalDensity.current
    val dismissThresholdPx = with(density) { 120.dp.toPx() }
    var targetScale by remember { mutableFloatStateOf(1f) }
    var targetOffset by remember { mutableStateOf(Offset.Zero) }
    var dragDismissY by remember { mutableFloatStateOf(0f) }

    val scaleSpec = if (reducedMotion) {
        snap()
    } else {
        spring<Float>(dampingRatio = Spring.DampingRatioNoBouncy, stiffness = Spring.StiffnessMediumLow)
    }
    val animScale by animateFloatAsState(targetValue = targetScale, animationSpec = scaleSpec, label = "zoom_scale")
    val animOffsetX by animateFloatAsState(targetValue = targetOffset.x, animationSpec = scaleSpec, label = "zoom_ox")
    val animOffsetY by animateFloatAsState(targetValue = targetOffset.y, animationSpec = scaleSpec, label = "zoom_oy")
    val animDismissY by animateFloatAsState(targetValue = dragDismissY, animationSpec = scaleSpec, label = "zoom_dismiss")

    val bgAlpha = (1f - (animDismissY.coerceAtLeast(0f) / (dismissThresholdPx * 3f))).coerceIn(0.25f, 1f)

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false),
    ) {
        Surface(
            modifier = Modifier.fillMaxSize(),
            color = Color.Black.copy(alpha = bgAlpha),
        ) {
            BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
                val widthPx = constraints.maxWidth.toFloat()
                val heightPx = constraints.maxHeight.toFloat()

                val clampOffset: (Offset, Float) -> Offset = { raw, scale ->
                    val maxX = ((widthPx * (scale - 1f)) / 2f).coerceAtLeast(0f)
                    val maxY = ((heightPx * (scale - 1f)) / 2f).coerceAtLeast(0f)
                    Offset(raw.x.coerceIn(-maxX, maxX), raw.y.coerceIn(-maxY, maxY))
                }

                val transformState = rememberTransformableState { zoomChange, panChange, _ ->
                    val nextScale = (targetScale * zoomChange).coerceIn(1f, 4f)
                    val nextOffset = if (nextScale > 1.01f) {
                        clampOffset(targetOffset + panChange, nextScale)
                    } else {
                        Offset.Zero
                    }
                    targetScale = nextScale
                    targetOffset = nextOffset
                    if (nextScale > 1.01f) {
                        dragDismissY = 0f
                    }
                }

                val draggableState = rememberDraggableState { delta ->
                    if (targetScale <= 1.01f) {
                        dragDismissY = (dragDismissY + delta).coerceAtLeast(0f)
                    }
                }

                Image(
                    bitmap = bitmap.asImageBitmap(),
                    contentDescription = "Fullscreen leaf inspection",
                    contentScale = ContentScale.Fit,
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(12.dp)
                        .graphicsLayer {
                            scaleX = animScale
                            scaleY = animScale
                            translationX = animOffsetX
                            translationY = animOffsetY + animDismissY
                        }
                        .pointerInput(Unit) {
                            detectTapGestures(
                                onDoubleTap = {
                                    if (targetScale > 1.1f) {
                                        targetScale = 1f
                                        targetOffset = Offset.Zero
                                    } else {
                                        targetScale = 2.5f
                                        dragDismissY = 0f
                                    }
                                },
                            )
                        }
                        .transformable(
                            state = transformState,
                            canPan = { targetScale > 1.01f },
                        )
                        .draggable(
                            orientation = Orientation.Vertical,
                            enabled = targetScale <= 1.01f,
                            state = draggableState,
                            onDragStopped = {
                                if (dragDismissY > dismissThresholdPx) {
                                    onDismiss()
                                } else {
                                    dragDismissY = 0f
                                }
                            },
                        ),
                )

                IconButton(
                    onClick = onDismiss,
                    modifier = Modifier
                        .align(Alignment.TopEnd)
                        .statusBarsPadding()
                        .padding(16.dp)
                        .size(44.dp)
                        .background(Color.Black.copy(alpha = 0.55f), CircleShape),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Close,
                        contentDescription = "Close Preview",
                        tint = Color.White,
                    )
                }
            }
        }
    }
}

/**
 * iOS 26 Liquid Glass Floating Dock:
 * - Single continuous capsule morphing smoothly between expanded (62dp) and minimized (50dp)
 * - Real Haze backdrop blur (API 31+, high-contrast fallback otherwise / reduced motion)
 * - Detached trailing Search circular button (10dp gap)
 * - Explicit TypeTokens + Role.Tab / Role.Button semantics + tactile haptics
 */
@Composable
private fun LiquidGlassBottomDock(
    activeTab: AppTab,
    minimized: Boolean,
    hazeState: HazeState,
    onSelectTab: (AppTab) -> Unit,
    onExpand: () -> Unit,
    onSearchClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val c = AppleTheme.colors
    val reducedMotion = AppleTheme.reducedMotion
    val haptic = LocalHapticFeedback.current
    val dpSpec = if (reducedMotion) {
        snap<Dp>()
    } else {
        spring<Dp>(dampingRatio = Spring.DampingRatioNoBouncy, stiffness = Spring.StiffnessMediumLow)
    }
    val floatSpec = if (reducedMotion) {
        snap<Float>()
    } else {
        spring<Float>(dampingRatio = Spring.DampingRatioNoBouncy, stiffness = Spring.StiffnessMediumLow)
    }
    val dockHeight by animateDpAsState(
        targetValue = if (minimized) 50.dp else 62.dp,
        animationSpec = dpSpec,
        label = "dock_h",
    )
    val morphProgress by animateFloatAsState(
        targetValue = if (minimized) 1f else 0f,
        animationSpec = floatSpec,
        label = "dock_morph",
    )
    val searchSrc = remember { MutableInteractionSource() }

    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        BoxWithConstraints(
            modifier = Modifier.weight(1f),
            contentAlignment = Alignment.CenterStart,
        ) {
            val expandedWidth = maxWidth
            val collapsedWidth = 136.dp.coerceAtMost(expandedWidth)
            val capsuleWidth = lerp(expandedWidth, collapsedWidth, morphProgress)
            val horizontalPad = lerp(5.dp, 8.dp, morphProgress)

            Row(
                modifier = Modifier
                    .width(capsuleWidth)
                    .height(dockHeight)
                    .liquidGlassChrome(CircleShape, hazeState)
                    .padding(horizontal = horizontalPad, vertical = 4.dp),
                horizontalArrangement = Arrangement.spacedBy(if (morphProgress > 0.85f) 0.dp else 2.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                AppTab.entries.forEach { tab ->
                    val isSelected = activeTab == tab
                    if (!isSelected && morphProgress >= 0.995f) return@forEach

                    val slotWeight = if (isSelected) 1f else (1f - morphProgress).coerceAtLeast(0.001f)
                    val inactiveAlpha = (1f - morphProgress * 1.6f).coerceIn(0f, 1f)
                    val fg = if (isSelected) c.accentText else c.labelSecondary
                    val itemSrc = remember(tab) { MutableInteractionSource() }

                    Box(
                        modifier = Modifier
                            .weight(slotWeight)
                            .height(dockHeight - 8.dp)
                            .applePressScale(itemSrc)
                            .clip(CircleShape)
                            .background(
                                if (isSelected) c.accentTint.copy(alpha = c.accentTint.alpha * (1f - morphProgress))
                                else Color.Transparent,
                            )
                            .semantics {
                                if (minimized && isSelected) {
                                    role = Role.Button
                                    contentDescription = "Expand navigation, current tab ${activeTab.label}"
                                } else {
                                    role = Role.Tab
                                    selected = isSelected
                                }
                            }
                            .clickable(
                                enabled = isSelected || !minimized,
                                interactionSource = itemSrc,
                                indication = null,
                            ) {
                                if (minimized && isSelected) {
                                    haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                                    onExpand()
                                } else {
                                    if (!isSelected) {
                                        haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                                    }
                                    onSelectTab(tab)
                                }
                            },
                        contentAlignment = Alignment.Center,
                    ) {
                        if (isSelected) {
                            // Expanded vertical icon + 10sp TabLabel fading out smoothly into horizontal 13sp DockPillLabel
                            val expandedAlpha = (1f - morphProgress * 1.8f).coerceIn(0f, 1f)
                            val collapsedAlpha = ((morphProgress - 0.35f) / 0.65f).coerceIn(0f, 1f)
                            if (expandedAlpha > 0.01f) {
                                Column(
                                    modifier = Modifier.graphicsLayer { alpha = expandedAlpha },
                                    horizontalAlignment = Alignment.CenterHorizontally,
                                    verticalArrangement = Arrangement.Center,
                                ) {
                                    Icon(
                                        imageVector = tabIcon(tab, selected = true),
                                        contentDescription = null,
                                        tint = c.accentText,
                                        modifier = Modifier.size(21.dp),
                                    )
                                    Spacer(modifier = Modifier.height(2.dp))
                                    Text(
                                        text = tab.label,
                                        style = AppleTheme.typography.TabLabel.copy(fontWeight = FontWeight.SemiBold),
                                        color = c.accentText,
                                        maxLines = 1,
                                    )
                                }
                            }
                            if (collapsedAlpha > 0.01f) {
                                Row(
                                    modifier = Modifier.graphicsLayer { alpha = collapsedAlpha },
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                                ) {
                                    Icon(
                                        imageVector = tabIcon(tab, selected = true),
                                        contentDescription = null,
                                        tint = c.accentText,
                                        modifier = Modifier.size(19.dp),
                                    )
                                    Text(
                                        text = tab.label,
                                        style = AppleTheme.typography.DockPillLabel,
                                        color = c.label,
                                        maxLines = 1,
                                    )
                                }
                            }
                        } else {
                            Column(
                                modifier = Modifier.graphicsLayer { alpha = inactiveAlpha },
                                horizontalAlignment = Alignment.CenterHorizontally,
                                verticalArrangement = Arrangement.Center,
                            ) {
                                Icon(
                                    imageVector = tabIcon(tab, selected = false),
                                    contentDescription = null,
                                    tint = fg,
                                    modifier = Modifier.size(21.dp),
                                )
                                Spacer(modifier = Modifier.height(2.dp))
                                Text(
                                    text = tab.label,
                                    style = AppleTheme.typography.TabLabel,
                                    color = fg,
                                    maxLines = 1,
                                )
                            }
                        }
                    }
                }
            }
        }

        Spacer(modifier = Modifier.width(10.dp))

        // Detached trailing Search Circle (apple-ios26 §3: 8pt-12pt gap)
        Box(
            modifier = Modifier
                .size(dockHeight)
                .applePressScale(searchSrc)
                .liquidGlassChrome(CircleShape, hazeState)
                .semantics { role = Role.Button }
                .clickable(interactionSource = searchSrc, indication = null, onClick = onSearchClick),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                imageVector = Icons.Rounded.Search,
                contentDescription = "Search",
                tint = c.label,
                modifier = Modifier.size(22.dp),
            )
        }
    }
}

private fun tabIcon(tab: AppTab, selected: Boolean): ImageVector = when (tab) {
    AppTab.DIAGNOSE -> if (selected) Icons.Rounded.CenterFocusStrong else Icons.Outlined.CenterFocusStrong
    AppTab.GUIDE -> if (selected) Icons.AutoMirrored.Rounded.MenuBook else Icons.AutoMirrored.Outlined.MenuBook
    AppTab.AUDIT -> if (selected) Icons.Rounded.Assessment else Icons.Outlined.Assessment
}

@Composable
private fun DiagnoseTabContent(
    state: DiagnoseUiState,
    contentPadding: PaddingValues,
    hazeState: HazeState,
    onScrollMinimize: (Boolean) -> Unit,
    onShowInfo: () -> Unit,
    onSelectModel: (DiagnosticModel) -> Unit,
    onToggleHnsr: () -> Unit,
    onToggleHeatmap: (Boolean) -> Unit,
    onOpenZoom: () -> Unit,
    onSampleClick: (SamplePreset) -> Unit,
    onTakePhoto: () -> Unit,
    onUploadPhoto: () -> Unit,
    onAnalyze: () -> Unit,
    onOpenProbabilities: () -> Unit,
    onOpenDiseaseDetail: (DiseaseInfo) -> Unit,
    onSelectGanjamHq: () -> Unit,
    onRequestCoarseGps: () -> Unit,
    onRefreshWeather: () -> Unit,
) {
    val c = AppleTheme.colors
    val reducedMotion = AppleTheme.reducedMotion
    val scrollState = rememberScrollState()
    val inlineThresholdPx = with(LocalDensity.current) { 44.dp.roundToPx() }
    val showInlineHeader by remember(inlineThresholdPx) { derivedStateOf { scrollState.value > inlineThresholdPx } }
    val modelLabels = listOf("ConvNeXt-T", "MobileViT-v2", "UAV")

    rememberDockMinimizeObserver(
        scrollState = scrollState,
        onMinimizedChange = onScrollMinimize,
    )

    Box(modifier = Modifier.fillMaxSize().background(c.bgGrouped)) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .hazeSource(state = hazeState)
                .background(c.bgGrouped)
                .verticalScroll(scrollState)
                .padding(
                    start = 16.dp,
                    end = 16.dp,
                    top = contentPadding.calculateTopPadding(),
                    bottom = contentPadding.calculateBottomPadding() + 112.dp,
                ),
        ) {
            Spacer(modifier = Modifier.height(8.dp))

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = "Diagnose",
                    style = MaterialTheme.typography.displayLarge,
                    color = c.label,
                )
                IconButton(
                    onClick = onShowInfo,
                    modifier = Modifier.size(44.dp),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Info,
                        contentDescription = "Model Information",
                        tint = c.labelSecondary,
                        modifier = Modifier.size(24.dp),
                    )
                }
            }

            Spacer(modifier = Modifier.height(10.dp))

            AppleSegmentedControl(
                items = modelLabels,
                selectedIndex = state.selectedModel.ordinal,
                onSelected = { idx -> onSelectModel(DiagnosticModel.entries[idx]) },
                enabled = !state.isAnalyzing,
            )

            Spacer(modifier = Modifier.height(16.dp))

            SpecimenMediaCard(
                selectedBitmap = state.selectedBitmap,
                imageLabel = state.imageLabel,
                result = state.result,
                showHeatmap = state.showHeatmap,
                isAnalyzing = state.isAnalyzing,
                onToggleHeatmap = onToggleHeatmap,
                onOpenZoom = onOpenZoom,
            )

            Spacer(modifier = Modifier.height(14.dp))

            if (state.selectedBitmap == null) {
                val primarySrc = remember { MutableInteractionSource() }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    Button(
                        onClick = onTakePhoto,
                        enabled = !state.isAnalyzing,
                        interactionSource = primarySrc,
                        shape = RoundedCornerShape(14.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = c.accentFill,
                            contentColor = c.onAccentFill,
                        ),
                        modifier = Modifier
                            .weight(1f)
                            .height(50.dp)
                            .applePressScale(primarySrc),
                    ) {
                        Icon(
                            imageVector = Icons.Rounded.CameraAlt,
                            contentDescription = null,
                            modifier = Modifier.size(18.dp),
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Take Photo", style = MaterialTheme.typography.titleMedium)
                    }
                    SecondaryFilledButton(
                        icon = Icons.Rounded.PhotoLibrary,
                        label = "Library",
                        enabled = !state.isAnalyzing,
                        onClick = onUploadPhoto,
                        modifier = Modifier.weight(1f).height(50.dp),
                    )
                }
            } else {
                val analyzeSrc = remember { MutableInteractionSource() }
                Button(
                    onClick = onAnalyze,
                    enabled = !state.isAnalyzing,
                    interactionSource = analyzeSrc,
                    shape = RoundedCornerShape(14.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = c.accentFill,
                        contentColor = c.onAccentFill,
                        disabledContainerColor = c.fillControl,
                        disabledContentColor = c.labelTertiary,
                    ),
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(50.dp)
                        .applePressScale(analyzeSrc),
                ) {
                    if (state.isAnalyzing) {
                        CircularProgressIndicator(
                            strokeWidth = 2.dp,
                            color = c.onAccentFill,
                            modifier = Modifier.size(18.dp),
                        )
                        Spacer(modifier = Modifier.width(10.dp))
                        Text("Analyzing Leaf…", style = MaterialTheme.typography.labelLarge)
                    } else {
                        Text("Analyze Leaf", style = MaterialTheme.typography.labelLarge)
                    }
                }

                Spacer(modifier = Modifier.height(10.dp))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    SecondaryFilledButton(
                        icon = Icons.Rounded.CameraAlt,
                        label = "Camera",
                        enabled = !state.isAnalyzing,
                        onClick = onTakePhoto,
                        modifier = Modifier.weight(1f),
                    )
                    SecondaryFilledButton(
                        icon = Icons.Rounded.PhotoLibrary,
                        label = "Library",
                        enabled = !state.isAnalyzing,
                        onClick = onUploadPhoto,
                        modifier = Modifier.weight(1f),
                    )
                }
            }

            val revealFloatSpec = if (reducedMotion) {
                snap()
            } else {
                spring<Float>(dampingRatio = Spring.DampingRatioNoBouncy, stiffness = Spring.StiffnessMediumLow)
            }
            val revealSizeSpec = if (reducedMotion) {
                snap()
            } else {
                spring<IntSize>(dampingRatio = Spring.DampingRatioNoBouncy, stiffness = Spring.StiffnessMediumLow)
            }
            AnimatedVisibility(
                visible = state.result != null,
                enter = fadeIn(revealFloatSpec) + expandVertically(revealSizeSpec),
                exit = fadeOut(revealFloatSpec) + shrinkVertically(revealSizeSpec),
            ) {
                state.result?.let { result ->
                    Column(modifier = Modifier.fillMaxWidth()) {
                        Spacer(modifier = Modifier.height(28.dp))
                        DiagnosisResultGroup(
                            result = result,
                            onOpenProbabilities = onOpenProbabilities,
                            onOpenDiseaseDetail = { onOpenDiseaseDetail(result.diseaseInfo) },
                        )
                        Spacer(modifier = Modifier.height(28.dp))
                        FieldMicroclimateCard(
                            weather = state.agriIntel.fieldWeather,
                            isLoading = state.agriIntel.isWeatherLoading,
                            errorMessage = state.agriIntel.weatherError,
                            activeLocation = state.agriIntel.activeFieldLocation,
                            onSelectGanjamHq = onSelectGanjamHq,
                            onRequestCoarseGps = onRequestCoarseGps,
                            onRefresh = onRefreshWeather,
                        )
                    }
                }
            }

            if (state.result == null) {
                Spacer(modifier = Modifier.height(28.dp))
                FieldMicroclimateCard(
                    weather = state.agriIntel.fieldWeather,
                    isLoading = state.agriIntel.isWeatherLoading,
                    errorMessage = state.agriIntel.weatherError,
                    activeLocation = state.agriIntel.activeFieldLocation,
                    onSelectGanjamHq = onSelectGanjamHq,
                    onRequestCoarseGps = onRequestCoarseGps,
                    onRefresh = onRefreshWeather,
                )
            }

            Spacer(modifier = Modifier.height(28.dp))
            InsetSectionHeader("Reference Samples")
            LazyRow(
                horizontalArrangement = Arrangement.spacedBy(10.dp),
                contentPadding = PaddingValues(horizontal = 2.dp),
            ) {
                items(DiseaseCatalog.SAMPLES, key = { it.id }) { sample ->
                    SampleTile(
                        sample = sample,
                        thumbnail = state.sampleThumbnails[sample.id],
                        selected = state.activeSampleId == sample.id,
                        enabled = !state.isAnalyzing,
                        onClick = { onSampleClick(sample) },
                    )
                }
            }

            if (!state.selectedModel.isUav) {
                Spacer(modifier = Modifier.height(28.dp))
                InsetGroupCard {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 12.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = "448px Spot Refinement",
                                style = MaterialTheme.typography.bodyLarge,
                                color = c.label,
                            )
                            Text(
                                text = if (state.isModelPreparing) {
                                    "Preparing ${state.selectedModel.shortLabel}…"
                                } else {
                                    "Offline · ${state.selectedModel.shortLabel}"
                                },
                                style = MaterialTheme.typography.bodySmall,
                                color = c.labelSecondary,
                            )
                        }
                        Spacer(modifier = Modifier.width(12.dp))
                        Switch(
                            checked = state.useHnsrRefine,
                            onCheckedChange = { onToggleHnsr() },
                            enabled = !state.isAnalyzing,
                            colors = SwitchDefaults.colors(
                                checkedTrackColor = c.accentFill,
                                checkedThumbColor = Color.White,
                            ),
                        )
                    }
                }
                InsetSectionFooter("Runs the 448×448 Residual-HNSR specialist on rust, frog-eye, and septoria when combined necrotic probability is at least 5%.")
            }
        }

        CollapsingInlineHeader(
            title = "Diagnose",
            visible = showInlineHeader,
            hazeState = hazeState,
            trailing = {
                IconButton(onClick = onShowInfo, modifier = Modifier.size(44.dp)) {
                    Icon(
                        imageVector = Icons.Outlined.Info,
                        contentDescription = "Model Information",
                        tint = c.labelSecondary,
                        modifier = Modifier.size(22.dp),
                    )
                }
            },
            modifier = Modifier.align(Alignment.TopCenter),
        )
    }
}

@Composable
private fun SecondaryFilledButton(
    icon: ImageVector,
    label: String,
    enabled: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val c = AppleTheme.colors
    val src = remember { MutableInteractionSource() }
    Row(
        modifier = modifier
            .height(44.dp)
            .applePressScale(src)
            .clip(RoundedCornerShape(12.dp))
            .background(c.bgCell)
            .clickable(enabled = enabled, interactionSource = src, indication = null, onClick = onClick),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(
            imageVector = icon,
            contentDescription = null,
            tint = if (enabled) c.accentText else c.labelTertiary,
            modifier = Modifier.size(18.dp),
        )
        Spacer(modifier = Modifier.width(6.dp))
        Text(
            text = label,
            style = MaterialTheme.typography.titleSmall,
            color = if (enabled) c.label else c.labelTertiary,
        )
    }
}

@Composable
private fun SpecimenMediaCard(
    selectedBitmap: Bitmap?,
    imageLabel: String?,
    result: DiagnosisResult?,
    showHeatmap: Boolean,
    isAnalyzing: Boolean,
    onToggleHeatmap: (Boolean) -> Unit,
    onOpenZoom: () -> Unit,
) {
    val c = AppleTheme.colors
    val displayBitmap = if (showHeatmap && result != null) result.heatmapBitmap else selectedBitmap
    val src = remember { MutableInteractionSource() }

    Box(
        modifier = Modifier
            .fillMaxWidth()
            .aspectRatio(4f / 3f)
            .applePressScale(src, targetScale = 0.985f)
            .clip(RoundedCornerShape(22.dp))
            .background(if (displayBitmap != null) Color(0xFF111214) else c.bgCell)
            .clickable(enabled = displayBitmap != null, interactionSource = src, indication = null) { onOpenZoom() },
        contentAlignment = Alignment.Center,
    ) {
        if (displayBitmap != null) {
            Image(
                bitmap = displayBitmap.asImageBitmap(),
                contentDescription = "Soybean Leaf Specimen",
                contentScale = ContentScale.Crop,
                modifier = Modifier.fillMaxSize(),
            )

            if (imageLabel != null) {
                Box(
                    modifier = Modifier
                        .align(Alignment.TopStart)
                        .padding(12.dp)
                        .clip(CircleShape)
                        .background(Color.Black.copy(alpha = 0.42f))
                        .border(0.5.dp, Color.White.copy(alpha = 0.24f), CircleShape)
                        .padding(horizontal = 11.dp, vertical = 5.dp),
                ) {
                    Text(imageLabel, style = MaterialTheme.typography.labelSmall, color = Color.White)
                }
            }

            Box(
                modifier = Modifier
                    .align(Alignment.TopEnd)
                    .padding(12.dp)
                    .size(36.dp)
                    .clip(CircleShape)
                    .background(Color.Black.copy(alpha = 0.42f))
                    .border(0.5.dp, Color.White.copy(alpha = 0.24f), CircleShape),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    imageVector = Icons.Rounded.OpenInFull,
                    contentDescription = "Fullscreen Preview",
                    tint = Color.White,
                    modifier = Modifier.size(16.dp),
                )
            }

            if (result != null && !isAnalyzing) {
                Row(
                    modifier = Modifier
                        .align(Alignment.BottomCenter)
                        .padding(bottom = 7.dp)
                        .drawBehind {
                            // Draw sleek 34dp visual pill centered inside the 44dp touch-height row
                            val pillHeight = 34.dp.toPx()
                            val top = (size.height - pillHeight) / 2f
                            val radius = pillHeight / 2f
                            drawRoundRect(
                                color = Color.Black.copy(alpha = 0.48f),
                                topLeft = Offset(0f, top),
                                size = Size(size.width, pillHeight),
                                cornerRadius = CornerRadius(radius, radius),
                            )
                            drawRoundRect(
                                color = Color.White.copy(alpha = 0.26f),
                                topLeft = Offset(0f, top),
                                size = Size(size.width, pillHeight),
                                cornerRadius = CornerRadius(radius, radius),
                                style = Stroke(width = 0.5.dp.toPx()),
                            )
                        }
                        .padding(horizontal = 3.dp),
                    horizontalArrangement = Arrangement.spacedBy(2.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    MediaPillToggle("Photo", !showHeatmap) { onToggleHeatmap(false) }
                    MediaPillToggle(
                        if (result.hnsrApplied && result.predictedClass in DiseaseCatalog.HNSR_CLASSES) "448px CAM" else "CAM Map",
                        showHeatmap,
                    ) { onToggleHeatmap(true) }
                }
            }
        } else {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(8.dp),
                modifier = Modifier.padding(28.dp),
            ) {
                Box(
                    modifier = Modifier
                        .size(56.dp)
                        .clip(CircleShape)
                        .background(c.accentTint),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(
                        imageVector = Icons.Outlined.CameraAlt,
                        contentDescription = null,
                        tint = c.accentText,
                        modifier = Modifier.size(26.dp),
                    )
                }
                Text("Ready to Scan", style = MaterialTheme.typography.titleLarge, color = c.label)
                Text(
                    text = "Photograph one leaflet in even daylight, or tap a reference sample below.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = c.labelSecondary,
                    textAlign = TextAlign.Center,
                )
            }
        }
    }
}

@Composable
private fun MediaPillToggle(
    label: String,
    selected: Boolean,
    onClick: () -> Unit,
) {
    val src = remember { MutableInteractionSource() }
    Box(
        modifier = Modifier
            .heightIn(min = 44.dp)
            .applePressScale(src, targetScale = 0.96f)
            .semantics {
                role = Role.Tab
                this.selected = selected
            }
            .clickable(interactionSource = src, indication = null, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Box(
            modifier = Modifier
                .clip(CircleShape)
                .background(if (selected) Color.White else Color.Transparent)
                .padding(horizontal = 14.dp, vertical = 6.dp),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.labelSmall,
                fontWeight = FontWeight.SemiBold,
                color = if (selected) Color.Black else Color.White,
            )
        }
    }
}

@Composable
private fun SampleTile(
    sample: SamplePreset,
    thumbnail: Bitmap?,
    selected: Boolean,
    enabled: Boolean,
    onClick: () -> Unit,
) {
    val c = AppleTheme.colors
    val src = remember { MutableInteractionSource() }
    Column(
        modifier = Modifier
            .width(72.dp)
            .applePressScale(src, targetScale = 0.94f)
            .clickable(enabled = enabled, interactionSource = src, indication = null, onClick = onClick),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Box(
            modifier = Modifier
                .size(68.dp)
                .clip(RoundedCornerShape(14.dp))
                .background(c.bgCell)
                .then(
                    if (selected) Modifier.border(2.5.dp, c.accent, RoundedCornerShape(14.dp)) else Modifier,
                ),
            contentAlignment = Alignment.Center,
        ) {
            if (thumbnail != null) {
                Image(
                    bitmap = thumbnail.asImageBitmap(),
                    contentDescription = sample.label,
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.fillMaxSize(),
                )
            }
        }
        Spacer(modifier = Modifier.height(6.dp))
        Text(
            text = sample.label,
            style = MaterialTheme.typography.labelSmall,
            fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
            color = if (selected) c.accentText else c.labelSecondary,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
private fun DiagnosisResultGroup(
    result: DiagnosisResult,
    onOpenProbabilities: () -> Unit,
    onOpenDiseaseDetail: () -> Unit,
) {
    val c = AppleTheme.colors
    val (sevBg, sevFg) = severityColors(result.diseaseInfo.severityLevel)
    val runnerUp = result.probabilities.getOrNull(1)
    val marginPp = if (runnerUp != null) {
        (result.probabilities[0].probability - runnerUp.probability) * 100f
    } else {
        100f
    }
    val showHealthyBiasAlert = result.predictedClass == "healthy" && result.isUserPhoto && !result.model.isUav
    val showSpotConfusionAlert = result.predictedClass in DiseaseCatalog.HNSR_CLASSES && marginPp < 25f
    val confBand = confidenceBandLabel(result.confidence)

    Column(verticalArrangement = Arrangement.spacedBy(20.dp)) {
        Column {
            InsetSectionHeader("Result")
            InsetGroupCard {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 14.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.Top,
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = result.diseaseInfo.displayName,
                                style = MaterialTheme.typography.headlineMedium,
                                color = c.label,
                            )
                            Text(
                                text = result.diseaseInfo.pathogen,
                                style = MaterialTheme.typography.bodySmall,
                                fontStyle = FontStyle.Italic,
                                color = c.labelSecondary,
                            )
                        }
                        Spacer(modifier = Modifier.width(8.dp))
                        CategoryIconBadge(result.diseaseInfo.causeGroup, result.diseaseInfo.severityLevel)
                    }

                    Row(
                        modifier = Modifier
                            .clip(CircleShape)
                            .background(sevBg)
                            .padding(horizontal = 10.dp, vertical = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(5.dp),
                    ) {
                        Icon(
                            imageVector = if (result.diseaseInfo.severityLevel == SeverityLevel.NONE) {
                                Icons.Rounded.CheckCircle
                            } else {
                                Icons.Rounded.WarningAmber
                            },
                            contentDescription = null,
                            tint = sevFg,
                            modifier = Modifier.size(14.dp),
                        )
                        Text(
                            text = result.diseaseInfo.severityLabel,
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = FontWeight.SemiBold,
                            color = sevFg,
                        )
                    }
                }
                InsetDivider()
                InsetKeyValueRow(
                    label = "Confidence",
                    value = "$confBand · ${String.format(Locale.US, "%.1f%%", result.confidence * 100f)}",
                    valueColor = c.accentText,
                    valueBold = true,
                )
                InsetDivider()
                if (runnerUp != null) {
                    InsetKeyValueRow(
                        label = "Runner-Up",
                        value = "${runnerUp.label} · ${String.format(Locale.US, "%.1f%%", runnerUp.probability * 100f)}",
                        valueColor = c.labelSecondary,
                    )
                    InsetDivider()
                }
                InsetKeyValueRow(
                    label = "Pipeline",
                    value = if (result.hnsrApplied) {
                        "${result.model.shortLabel} (${result.latencyMs}ms)\n+ 448px (${result.hnsrLatencyMs}ms)"
                    } else {
                        "${result.model.shortLabel} · ${result.latencyMs} ms"
                    },
                    valueColor = c.labelSecondary,
                )
                InsetDivider()
                InsetDisclosureRow(
                    title = "View All Class Probabilities",
                    subtitle = if (result.hnsrApplied) {
                        val baseLbl = DiseaseCatalog.infoFor(result.basePredictedClass).shortLabel
                        if (result.hnsrChangedPrediction) "448px revised $baseLbl → ${result.diseaseInfo.shortLabel}"
                        else "448px checked spot mass (${(result.hnsrNecroticMass * 100f).toInt()}%)"
                    } else {
                        "Temperature-scaled distribution"
                    },
                    onClick = onOpenProbabilities,
                )
            }
        }

        if (showHealthyBiasAlert) {
            val (warnBg, warnFg) = severityColors(SeverityLevel.MODERATE)
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(14.dp))
                    .background(warnBg)
                    .padding(14.dp),
            ) {
                Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text("Verify Manually — Camera Bias Risk", style = MaterialTheme.typography.titleSmall, color = warnFg)
                    Text(
                        text = "All 204 Healthy training photos came from one SM-A135F (2023). On external Motorola/Canon cameras, Healthy recall fell to 19.8–32.3%.",
                        style = MaterialTheme.typography.bodySmall,
                        color = warnFg,
                    )
                }
            }
        }

        if (showSpotConfusionAlert) {
            val (warnBg, warnFg) = severityColors(SeverityLevel.MODERATE)
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(14.dp))
                    .background(warnBg)
                    .padding(14.dp),
            ) {
                Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text("Close Spot Margin (${String.format(Locale.US, "%.1f", marginPp)} pp)", style = MaterialTheme.typography.titleSmall, color = warnFg)
                    Text(
                        text = "Check leaf undersides for raised rust pustules to distinguish from ${runnerUp?.label ?: "other spot classes"}.",
                        style = MaterialTheme.typography.bodySmall,
                        color = warnFg,
                    )
                }
            }
        }

        Column {
            InsetSectionHeader("Recommended Action")
            InsetGroupCard {
                val primaryOpt = result.diseaseInfo.options.first()
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 12.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                    Text(
                        text = primaryOpt.formulation,
                        style = MaterialTheme.typography.bodyLarge,
                        fontWeight = FontWeight.SemiBold,
                        color = c.label,
                    )
                    Text(primaryOpt.rate, style = MaterialTheme.typography.bodyMedium, color = c.label)
                    val phiText = if (primaryOpt.phi == "—" || primaryOpt.phi == "Check label" || primaryOpt.phi == "Seed stage") {
                        primaryOpt.phi
                    } else {
                        "PHI ${primaryOpt.phi}"
                    }
                    Text("${primaryOpt.source} · $phiText", style = MaterialTheme.typography.labelSmall, color = c.labelSecondary)
                }
                InsetDivider()
                InsetDisclosureRow(
                    title = "Full Management & Prevention",
                    subtitle = "${result.diseaseInfo.options.size} CIBRC / ICAR-IISR option(s) · Symptoms & IPM",
                    onClick = onOpenDiseaseDetail,
                )
            }
            InsetSectionFooter(DiseaseCatalog.STATUTORY_DISCLAIMER)
        }
    }
}

@Composable
private fun ProbabilityRow(
    item: ClassProbability,
    isTop: Boolean,
) {
    val c = AppleTheme.colors
    val reducedMotion = AppleTheme.reducedMotion
    val animated by animateFloatAsState(
        targetValue = item.probability.coerceIn(0f, 1f),
        animationSpec = if (reducedMotion) {
            snap()
        } else {
            spring(dampingRatio = Spring.DampingRatioNoBouncy, stiffness = Spring.StiffnessLow)
        },
        label = "prob_${item.classKey}",
    )
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(
                text = item.label,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = if (isTop) FontWeight.SemiBold else FontWeight.Normal,
                color = c.label,
            )
            Text(
                text = String.format(Locale.US, "%.1f%%", item.probability * 100f),
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = if (isTop) FontWeight.SemiBold else FontWeight.Normal,
                color = if (isTop) c.accentText else c.labelSecondary,
            )
        }
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(6.dp)
                .clip(CircleShape)
                .background(c.fillControl),
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth(animated)
                    .height(6.dp)
                    .clip(CircleShape)
                    .background(if (isTop) c.accent else c.labelTertiary),
            )
        }
    }
}

private fun createCaptureUri(context: Context): Uri {
    val dir = File(context.cacheDir, "captures").apply { mkdirs() }
    val file = File(dir, "leaf_capture_${System.currentTimeMillis()}.jpg")
    return FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
}
