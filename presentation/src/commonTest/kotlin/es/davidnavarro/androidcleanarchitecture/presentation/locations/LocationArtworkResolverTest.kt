package es.davidnavarro.androidcleanarchitecture.presentation.locations

import es.davidnavarro.androidcleanarchitecture.domain.model.Location
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotEquals
import kotlin.test.assertTrue

class LocationArtworkResolverTest {
    private val backendLocations = (1..BACKEND_LOCATION_COUNT).map(::location)

    @Test
    fun `every backend location has its own catalog artwork`() {
        // AC-016
        val artwork = backendLocations.map(::locationArtwork)

        assertEquals(BACKEND_LOCATION_COUNT, artwork.toSet().size)
    }

    @Test
    fun `every backend location has its own detail artwork`() {
        // AC-019
        val artwork = backendLocations.map(::locationDetailArtwork)

        assertEquals(BACKEND_LOCATION_COUNT, artwork.toSet().size)
    }

    @Test
    fun `detail prefers its dedicated portrait over the catalog artwork`() {
        // AC-019
        backendLocations.forEach { location ->
            assertNotEquals(locationArtwork(location), locationDetailArtwork(location), "location ${location.id}")
        }
    }

    @Test
    fun `locations added after the known catalog still resolve artwork`() {
        val newLocation = location(BACKEND_LOCATION_COUNT + 1)

        assertTrue(locationArtwork(newLocation) in backendLocations.map(::locationArtwork))
        assertTrue(locationDetailArtwork(newLocation) in backendLocations.map(::locationDetailArtwork))
    }

    private fun location(id: Int) = Location(
        id = id,
        name = "Location $id",
        type = "Planet",
        dimension = "Dimension C-137",
        residentCount = 0
    )

    private companion object {
        const val BACKEND_LOCATION_COUNT = 126
    }
}
