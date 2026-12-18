package es.davidnavarro.androidcleanarchitecture

import androidx.compose.ui.window.ComposeUIViewController
import es.davidnavarro.androidcleanarchitecture.di.initKoin
import platform.UIKit.UIViewController

@Suppress("FunctionNaming", "ktlint:standard:function-naming")
fun MainViewController(): UIViewController {
    initKoin()
    return ComposeUIViewController { RickAndMortyApp() }
}
