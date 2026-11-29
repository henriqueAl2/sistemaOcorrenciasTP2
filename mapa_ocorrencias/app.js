const map = L.map("map").setView([-15.793889, -47.882778], 13);

L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap contributors"
}).addTo(map);

const markersLayer = L.layerGroup().addTo(map);

// For now, keep the local JSON.
// Later, replace it with:
// const OCCURRENCES_URL = "http://127.0.0.1:8000/api/occurrences";

const OCCURRENCES_URL = "http://127.0.0.1:8000/api/occurrences";

function normalizeOccurrence(occurrence) {
    return {
        id: occurrence.id ?? occurrence.idOcorrencia,
        type: occurrence.type ?? occurrence.tipo,
        description: occurrence.description ?? occurrence.descricao,
        date: occurrence.date ?? occurrence.data,
        latitude: Number(occurrence.latitude),
        longitude: Number(occurrence.longitude),
        status: occurrence.status ?? null
    };
}

function isValidOccurrence(occurrence) {
    return (
        Number.isFinite(occurrence.latitude) &&
        Number.isFinite(occurrence.longitude)
    );
}

function renderOccurrences(occurrences) {
    const normalizedOccurrences = occurrences
        .map(normalizeOccurrence)
        .filter(isValidOccurrence);

    normalizedOccurrences.forEach((occurrence) => {
        const marker = L.marker([
            occurrence.latitude,
            occurrence.longitude
        ]).addTo(markersLayer);

        let popupContent = `
            <b>${occurrence.type}</b><br>
            ${occurrence.description}<br><br>
            <strong>Date:</strong> ${occurrence.date}
        `;

        if (occurrence.status) {
            popupContent += `
                <br><strong>Status:</strong> ${occurrence.status}
            `;
        }

        marker.bindPopup(popupContent);
    });

    if (normalizedOccurrences.length > 0) {
        const bounds = normalizedOccurrences.map((occurrence) => [
            occurrence.latitude,
            occurrence.longitude
        ]);

        map.fitBounds(bounds, {
            padding: [50, 50]
        });
    }

    return normalizedOccurrences.length;
}

function loadOccurrences() {
    markersLayer.clearLayers();

    document.getElementById("message").textContent =
        "Loading occurrences...";

    fetch(OCCURRENCES_URL)
        .then((response) => {
            if (!response.ok) {
                throw new Error(
                    `Request failed with status ${response.status}`
                );
            }

            return response.json();
        })
        .then((occurrences) => {
            if (!Array.isArray(occurrences)) {
                throw new Error(
                    "Invalid API response: expected an array"
                );
            }

            const loadedCount = renderOccurrences(occurrences);

            document.getElementById("message").textContent =
                `${loadedCount} occurrences loaded`;
        })
        .catch((error) => {
            document.getElementById("message").textContent =
                "Could not load occurrences";

            console.error("Error loading occurrences:", error);
        });
}

document
    .getElementById("reloadButton")
    .addEventListener("click", loadOccurrences);

loadOccurrences();