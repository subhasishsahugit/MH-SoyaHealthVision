package com.mhsoy2.diagnose

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Surface
import androidx.compose.ui.Modifier
import com.mhsoy2.diagnose.ui.diagnose.DiagnoseScreen
import com.mhsoy2.diagnose.ui.theme.AppleTheme
import com.mhsoy2.diagnose.ui.theme.MHsoy2DiagnoseTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MHsoy2DiagnoseTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = AppleTheme.colors.bgGrouped,
                ) {
                    DiagnoseScreen()
                }
            }
        }
    }
}
