package es.davidnavarro.androidcleanarchitecture.build

import org.jetbrains.amper.plugins.Classpath
import org.jetbrains.amper.plugins.ExecutionAvoidance
import org.jetbrains.amper.plugins.Input
import org.jetbrains.amper.plugins.Output
import org.jetbrains.amper.plugins.TaskAction
import java.io.File
import java.nio.file.Path
import kotlin.io.path.absolutePathString
import kotlin.io.path.createDirectories
import kotlin.io.path.div
import kotlin.io.path.exists
import kotlin.io.path.extension
import kotlin.io.path.isDirectory
import kotlin.io.path.listDirectoryEntries
import kotlin.io.path.name
import kotlin.io.path.readLines
import kotlin.io.path.walk
import kotlin.io.path.writeText

/** Source and test directories of a module: `src`, `src@android`, `test`, `test@ios`... */
private fun Path.kotlinDirectories(): List<Path> = listDirectoryEntries()
    .filter { it.isDirectory() && (it.name.substringBefore('@') in setOf("src", "test")) }
    .sortedBy { it.name }

/** Runs a tool in a separate JVM so its own Kotlin compiler never clashes with the build. */
private fun runTool(classpath: Classpath, mainClass: String, workingDir: Path, arguments: List<String>): Int {
    val java = Path.of(System.getProperty("java.home"), "bin", "java").absolutePathString()
    // The tools embed an older Kotlin compiler that still uses sun.misc.Unsafe; newer JDKs only warn about it.
    val quietUnsafe = if (Runtime.version().feature() >= 24) listOf("--sun-misc-unsafe-memory-access=allow") else emptyList()
    val command = listOf(java) + quietUnsafe +
        listOf("-cp", classpath.resolvedFiles.joinToString(File.pathSeparator), mainClass) + arguments
    return ProcessBuilder(command)
        .directory(workingDir.toFile())
        .inheritIO()
        .start()
        .waitFor()
}

@TaskAction
fun detekt(
    @Input moduleDir: Path,
    @Input config: Path,
    @Output reportDir: Path,
    @Input toolClasspath: Classpath,
) {
    val sources = moduleDir.kotlinDirectories()
    if (sources.isEmpty()) return
    reportDir.createDirectories()
    val exitCode = runTool(
        toolClasspath,
        "io.gitlab.arturbosch.detekt.cli.Main",
        moduleDir,
        listOf(
            "--input", sources.joinToString(",") { it.absolutePathString() },
            "--config", config.absolutePathString(),
            "--build-upon-default-config",
            "--parallel",
            "--report", "html:${reportDir / "detekt.html"}",
            "--report", "sarif:${reportDir / "detekt.sarif"}",
        ),
    )
    check(exitCode == 0) { "Detekt found issues in ${moduleDir.name}. Report: ${reportDir / "detekt.html"}" }
}

private fun runKtlint(moduleDir: Path, editorConfig: Path, toolClasspath: Classpath, format: Boolean): Int {
    val patterns = moduleDir.kotlinDirectories().map { "${it.name}/**/*.kt" }
    if (patterns.isEmpty()) return 0
    val formatFlag = if (format) listOf("--format") else emptyList()
    return runTool(
        toolClasspath,
        "com.pinterest.ktlint.Main",
        moduleDir,
        listOf("--relative", "--editorconfig=${editorConfig.absolutePathString()}") + formatFlag + patterns,
    )
}

@TaskAction
fun ktlint(
    @Input moduleDir: Path,
    @Input editorConfig: Path,
    @Input toolClasspath: Classpath,
) {
    val exitCode = runKtlint(moduleDir, editorConfig, toolClasspath, format = false)
    check(exitCode == 0) { "ktlint found style issues in ${moduleDir.name}. Fix them with `./kotlin do ktlintFormat`." }
}

/** Rewrites the module sources with ktlint's automatic fixes. */
@TaskAction(executionAvoidance = ExecutionAvoidance.Disabled)
fun ktlintFormat(
    @Input(inferTaskDependency = false) moduleDir: Path,
    @Input editorConfig: Path,
    @Input toolClasspath: Classpath,
) {
    val exitCode = runKtlint(moduleDir, editorConfig, toolClasspath, format = true)
    check(exitCode == 0) { "ktlint could not fix every issue in ${moduleDir.name}." }
}

/** Android SDK used by Lint: ANDROID_HOME, then ANDROID_SDK_ROOT, then `sdk.dir` in the ignored `local.properties`. */
private fun androidSdk(localProperties: String): Path {
    val fromEnvironment = listOf("ANDROID_HOME", "ANDROID_SDK_ROOT")
        .firstNotNullOfOrNull { System.getenv(it)?.takeIf(String::isNotBlank) }
    val fromLocalProperties = Path.of(localProperties).takeIf { it.exists() }
        ?.readLines()
        ?.firstOrNull { it.startsWith("sdk.dir=") }
        ?.substringAfter('=')
    val sdk = (fromEnvironment ?: fromLocalProperties)?.let(Path::of)
    checkNotNull(sdk?.takeIf { it.isDirectory() }) {
        "Android Lint needs the Android SDK: set ANDROID_HOME or sdk.dir in local.properties."
    }
    return sdk
}

/** Android namespace and API levels from the module settings, which the toolchain only injects when it merges the manifest. */
private data class AndroidLevels(val namespace: String, val minSdk: Int, val targetSdk: Int)

/**
 * Manifest that Lint reads. The app keeps its own manifest; libraries get a minimal one. Both carry the API levels
 * from `templates/common.module-template.yaml`, which the Kotlin Toolchain adds only when it builds.
 */
private fun lintManifest(moduleDir: Path, levels: AndroidLevels): String {
    val usesSdk = """<uses-sdk android:minSdkVersion="${levels.minSdk}" android:targetSdkVersion="${levels.targetSdk}" />"""
    val manifest = moduleDir / "src" / "AndroidManifest.xml"
    if (!manifest.exists()) {
        return """<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="${levels.namespace}">""" +
            """$usesSdk</manifest>"""
    }
    // The toolchain takes the package from `namespace`, so relative class names such as `.MainActivity` need it.
    val text = manifest.readLines().joinToString("\n")
    val openTagEnd = text.indexOf('>', text.indexOf("<manifest"))
    return text.substring(0, openTagEnd) + """ package="${levels.namespace}">""" + "\n    " + usesSdk +
        text.substring(openTagEnd + 1)
}

/**
 * Lint project descriptor for one module. The Kotlin Toolchain has no Lint integration, so the module is described
 * by hand: production sources (`src`, `src@android`), resources and the manifest.
 */
private fun lintDescriptor(moduleDir: Path, sdk: Path, manifest: Path, isApp: Boolean, levels: AndroidLevels): String {
    // Tests stay out: Lint rejects test roots next to production roots, and Detekt already reads them.
    val directories = moduleDir.kotlinDirectories()
        .filter { it.name.substringBefore('@') == "src" && it.name.substringAfter('@', "android") == "android" }
    val resources = moduleDir / "res"
    val entries = buildList {
        add("""<manifest file="${manifest.absolutePathString()}"/>""")
        // Lint only analyses source files listed one by one; a source directory is silently skipped.
        directories.flatMap { dir -> dir.walk().filter { it.extension in setOf("kt", "java") }.sorted().toList() }
            .forEach { add("""<src file="${it.absolutePathString()}"/>""") }
        if (resources.isDirectory()) add("""<resource file="${resources.absolutePathString()}"/>""")
    }
    return """
        |<project>
        |  <sdk dir="${sdk.absolutePathString()}"/>
        |  <module name="${moduleDir.name}" android="true" library="${!isApp}" compile-sdk-version="android-${levels.targetSdk}">
        |${entries.joinToString("\n") { "    $it" }}
        |  </module>
        |</project>
    """.trimMargin()
}

private fun runLint(
    moduleDir: Path,
    localProperties: String,
    levels: AndroidLevels,
    config: Path,
    baseline: Path,
    reportDir: Path,
    toolClasspath: Classpath,
    updateBaseline: Boolean,
): Int {
    if (moduleDir.kotlinDirectories().isEmpty()) return 0
    reportDir.createDirectories()
    val sdk = androidSdk(localProperties)
    val manifest = reportDir / "AndroidManifest.xml"
    manifest.writeText(lintManifest(moduleDir, levels))
    val isApp = (moduleDir / "src" / "AndroidManifest.xml").exists()
    val descriptor = reportDir / "lint-project.xml"
    descriptor.writeText(lintDescriptor(moduleDir, sdk, manifest, isApp, levels))
    val update = if (updateBaseline) listOf("--update-baseline") else emptyList()
    return runTool(
        toolClasspath,
        "com.android.tools.lint.Main",
        moduleDir,
        listOf(
            "--project", descriptor.absolutePathString(),
            "--sdk-home", sdk.absolutePathString(),
            "--config", config.absolutePathString(),
            "--baseline", baseline.absolutePathString(),
            "--exitcode",
            "--quiet",
            "--text", "stdout",
            "--html", (reportDir / "lint.html").absolutePathString(),
            "--sarif", (reportDir / "lint.sarif").absolutePathString(),
        ) + update,
    )
}

/** Android Lint over the module. Existing debt lives in `config/lint-baseline/<module>-baseline.xml`; new issues fail. */
@TaskAction
fun lint(
    @Input moduleDir: Path,
    localProperties: String,
    namespace: String?,
    minSdk: Int,
    targetSdk: Int,
    @Input config: Path,
    @Input(inferTaskDependency = false) baselineDir: Path,
    @Output reportDir: Path,
    @Input toolClasspath: Classpath,
) {
    val baseline = baselineDir / "${moduleDir.name}-baseline.xml"
    val exitCode = runLint(moduleDir, localProperties, AndroidLevels(checkNotNull(namespace) { "Set settings.android.namespace in ${moduleDir.name}" }, minSdk, targetSdk), config, baseline, reportDir, toolClasspath, updateBaseline = false)
    check(exitCode == 0) { "Android Lint found new issues in ${moduleDir.name}. Report: ${reportDir / "lint.html"}" }
}

/** Rewrites the module Lint baseline. Use it only to record accepted debt, never to hide a new issue. */
@TaskAction(executionAvoidance = ExecutionAvoidance.Disabled)
fun lintBaseline(
    @Input(inferTaskDependency = false) moduleDir: Path,
    localProperties: String,
    namespace: String?,
    minSdk: Int,
    targetSdk: Int,
    @Input config: Path,
    @Input(inferTaskDependency = false) baselineDir: Path,
    @Output reportDir: Path,
    @Input toolClasspath: Classpath,
) {
    baselineDir.createDirectories()
    val baseline = baselineDir / "${moduleDir.name}-baseline.xml"
    runLint(moduleDir, localProperties, AndroidLevels(checkNotNull(namespace) { "Set settings.android.namespace in ${moduleDir.name}" }, minSdk, targetSdk), config, baseline, reportDir, toolClasspath, updateBaseline = true)
}
