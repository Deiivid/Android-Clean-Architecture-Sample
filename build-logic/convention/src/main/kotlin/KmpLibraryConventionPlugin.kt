import com.android.build.api.dsl.KotlinMultiplatformAndroidLibraryTarget
import org.gradle.api.Plugin
import org.gradle.api.Project
import org.gradle.api.plugins.ExtensionAware
import org.gradle.kotlin.dsl.configure
import org.jetbrains.kotlin.gradle.dsl.KotlinMultiplatformExtension

/**
 * A shared Kotlin Multiplatform layer for Android and iOS: JDK toolchain, Android SDK levels, iOS targets,
 * host tests and quality checks, all in one place. The namespace comes from the module name.
 */
class KmpLibraryConventionPlugin : Plugin<Project> {
    override fun apply(target: Project) = with(target) {
        pluginManager.apply("org.jetbrains.kotlin.multiplatform")
        pluginManager.apply("com.android.kotlin.multiplatform.library")
        // The multiplatform library plugin has no Lint report task of its own.
        pluginManager.apply("com.android.lint")
        applyQualityChecks()

        extensions.configure<KotlinMultiplatformExtension> {
            // The JDK that compiles everything; the JVM bytecode target follows it.
            jvmToolchain(libs.number("jdk"))
            (this as ExtensionAware).extensions.configure<KotlinMultiplatformAndroidLibraryTarget>("android") {
                namespace = "es.davidnavarro.androidcleanarchitecture.${project.name}"
                compileSdk = libs.number("androidCompileSdk")
                minSdk = libs.number("androidMinSdk")
                withHostTestBuilder {}.configure {}
                lint { applyLintRules(target) }
            }
            iosArm64()
            iosSimulatorArm64()
        }
    }
}
