package es.davidnavarro.androidcleanarchitecture.build

import org.jetbrains.amper.plugins.ExecutionAvoidance
import org.jetbrains.amper.plugins.Input
import org.jetbrains.amper.plugins.Output
import org.jetbrains.amper.plugins.TaskAction
import java.nio.file.AtomicMoveNotSupportedException
import java.nio.file.Files
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import java.nio.file.attribute.PosixFilePermission
import java.util.EnumSet
import java.util.Properties
import kotlin.io.path.createDirectories
import kotlin.io.path.deleteIfExists
import kotlin.io.path.div
import kotlin.io.path.exists
import kotlin.io.path.inputStream
import kotlin.io.path.outputStream
import kotlin.io.path.writeText

private const val BASE_URL_NAME = "RICK_AND_MORTY_BASE_URL"
private const val DEFAULT_BASE_URL = "https://rickandmortyapi.com/api/"
private val credentialNames = listOf(
    "RICK_AND_MORTY_API_KEY",
    "DEMO_CLIENT_ID",
    "DEMO_TENANT_ID",
    "DEMO_ACCESS_TOKEN",
)

private fun String?.hasText(): Boolean = !this.isNullOrBlank()

private fun loadSecrets(file: Path): Properties = Properties().apply {
    if (file.exists()) file.inputStream().use { load(it) }
}

private fun credential(name: String, secrets: Properties): String =
    System.getenv(name).takeIf { it.hasText() } ?: secrets.getProperty(name, "")

private fun sourceOf(name: String, secrets: Properties): String = when {
    System.getenv(name).hasText() -> "environment"
    secrets.getProperty(name).hasText() -> "secrets.properties"
    else -> "missing"
}

private fun kotlinString(value: String): String = buildString {
    append('"')
    value.forEach { char ->
        when (char) {
            '\\' -> append("\\\\")
            '"' -> append("\\\"")
            '\n' -> append("\\n")
            '\r' -> append("\\r")
            '$' -> append("\\$")
            else -> append(char)
        }
    }
    append('"')
}

/** Writes `GeneratedCatalogConfiguration`; always reruns so credentials never enter the build history. */
@TaskAction(executionAvoidance = ExecutionAvoidance.Disabled)
fun generateCatalogConfiguration(
    @Input secretsFile: Path,
    @Output generatedSourceDir: Path,
) {
    val secrets = loadSecrets(secretsFile)
    val baseUrl = System.getenv(BASE_URL_NAME).takeIf { it.hasText() } ?: DEFAULT_BASE_URL
    val packageDir = generatedSourceDir / "es/davidnavarro/androidcleanarchitecture/config"
    packageDir.createDirectories()
    (packageDir / "GeneratedCatalogConfiguration.kt").writeText(
        """
        |package es.davidnavarro.androidcleanarchitecture.config
        |
        |internal object GeneratedCatalogConfiguration {
        |    const val BASE_URL: String = ${kotlinString(baseUrl)}
        |    const val API_KEY: String = ${kotlinString(credential("RICK_AND_MORTY_API_KEY", secrets))}
        |    const val CLIENT_ID: String = ${kotlinString(credential("DEMO_CLIENT_ID", secrets))}
        |    const val TENANT_ID: String = ${kotlinString(credential("DEMO_TENANT_ID", secrets))}
        |    const val ACCESS_TOKEN: String = ${kotlinString(credential("DEMO_ACCESS_TOKEN", secrets))}
        |}
        |
        """.trimMargin(),
    )
}

/** Reports where each value comes from, never the value itself. */
@TaskAction(executionAvoidance = ExecutionAvoidance.Disabled)
fun secretsStatus(@Input secretsFile: Path) {
    val secrets = loadSecrets(secretsFile)
    val baseUrlSource = if (System.getenv(BASE_URL_NAME).hasText()) "environment" else "safe default"
    println("$BASE_URL_NAME: $baseUrlSource")
    credentialNames.forEach { println("$it: ${sourceOf(it, secrets)}") }
}

/** Fails when a demo credential is not configured; never prints values. */
@TaskAction(executionAvoidance = ExecutionAvoidance.Disabled)
fun verifyEnvironmentVariables(@Input secretsFile: Path) {
    val secrets = loadSecrets(secretsFile)
    val missing = credentialNames.filter { sourceOf(it, secrets) == "missing" }
    check(missing.isEmpty()) {
        "Missing configuration: ${missing.joinToString()}. " +
            "Provide environment variables or run `./kotlin do importSecretsFromEnvironment`."
    }
    println("Verified ${credentialNames.size} credential names; values were not printed.")
}

/** Copies the credential environment variables into the ignored `secrets.properties` (owner-only permissions). */
@TaskAction(executionAvoidance = ExecutionAvoidance.Disabled)
fun importSecretsFromEnvironment(@Input secretsFile: Path) {
    val secrets = loadSecrets(secretsFile)
    val imported = credentialNames.filter { name ->
        System.getenv(name).takeIf { it.hasText() }?.let { secrets.setProperty(name, it) } != null
    }
    check(imported.isNotEmpty()) {
        "No supported credential variables were found. Expected: ${credentialNames.joinToString()}"
    }
    val temporary = Files.createTempFile(secretsFile.parent, ".secrets-", ".properties")
    try {
        temporary.outputStream().use { secrets.store(it, "Local credentials. Never commit this file.") }
        try {
            Files.setPosixFilePermissions(
                temporary,
                EnumSet.of(PosixFilePermission.OWNER_READ, PosixFilePermission.OWNER_WRITE),
            )
        } catch (_: UnsupportedOperationException) {
            // POSIX permissions are unavailable on some development platforms.
        }
        try {
            Files.move(temporary, secretsFile, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING)
        } catch (_: AtomicMoveNotSupportedException) {
            Files.move(temporary, secretsFile, StandardCopyOption.REPLACE_EXISTING)
        }
    } finally {
        temporary.deleteIfExists()
    }
    println("Imported ${imported.size} values into secrets.properties; values were not printed.")
}
