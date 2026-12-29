import com.android.build.api.dsl.ApplicationExtension
import org.gradle.api.Plugin
import org.gradle.api.Project
import org.gradle.kotlin.dsl.configure
import org.jetbrains.kotlin.gradle.dsl.KotlinAndroidProjectExtension

/** The Android host: same JDK toolchain and SDK levels as the shared layers. */
class AndroidApplicationConventionPlugin : Plugin<Project> {
    override fun apply(target: Project) = with(target) {
        pluginManager.apply("com.android.application")
        applyQualityChecks()

        extensions.configure<ApplicationExtension> {
            compileSdk = libs.number("androidCompileSdk")
            defaultConfig {
                minSdk = libs.number("androidMinSdk")
                targetSdk = libs.number("androidTargetSdk")
            }
            lint { applyLintRules(target) }
        }
        extensions.configure<KotlinAndroidProjectExtension> {
            jvmToolchain(libs.number("jdk"))
        }
    }
}
