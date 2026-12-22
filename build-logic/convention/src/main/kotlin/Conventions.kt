import com.android.build.api.dsl.Lint
import org.gradle.api.Project
import org.gradle.api.artifacts.VersionCatalog
import org.gradle.api.artifacts.VersionCatalogsExtension
import org.gradle.kotlin.dsl.configure
import org.gradle.kotlin.dsl.getByType
import org.jlleitschuh.gradle.ktlint.KtlintExtension

internal val Project.libs: VersionCatalog
    get() = extensions.getByType<VersionCatalogsExtension>().named("libs")

internal fun VersionCatalog.number(name: String): Int = findVersion(name).get().requiredVersion.toInt()

/** Every module, also the Android host: same formatting rules and its share of the coverage report. */
internal fun Project.applyQualityChecks() {
    pluginManager.apply("org.jlleitschuh.gradle.ktlint")
    pluginManager.apply("org.jetbrains.kotlinx.kover")
    extensions.configure<KtlintExtension> {
        android.set(true)
        outputToConsole.set(true)
        ignoreFailures.set(false)
        filter {
            exclude("**/build/**")
            exclude("**/generated/**")
        }
    }
}

/** Android Lint with every check on and warnings as errors. Accepted debt: `config/lint-baseline/<module>-baseline.xml`. */
internal fun Lint.applyLintRules(project: Project) {
    checkAllWarnings = true
    warningsAsErrors = true
    // Each module is analysed once, with its own baseline.
    checkDependencies = false
    lintConfig = project.rootProject.file("config/lint.xml")
    baseline = project.rootProject.file("config/lint-baseline/${project.name}-baseline.xml")
}
