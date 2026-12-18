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
import kotlin.io.path.isDirectory
import kotlin.io.path.listDirectoryEntries
import kotlin.io.path.name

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
