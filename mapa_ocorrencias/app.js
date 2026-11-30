const map = L.map("map").setView([-15.793889, -47.882778], 13);

L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap contributors"
}).addTo(map);

const markersLayer = L.layerGroup().addTo(map);

const OCCURRENCES_URL = "http://127.0.0.1:8001/api/occurrences";

let currentLatitude = null;
let currentLongitude = null;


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


document
    .getElementById("gpsButton")
    .addEventListener("click", () => {
        const gpsStatus = document.getElementById("gpsStatus");

        if (!navigator.geolocation) {
            gpsStatus.textContent =
                "Geolocation is not supported by this browser.";
            return;
        }

        gpsStatus.textContent = "Getting current location...";

        navigator.geolocation.getCurrentPosition(
            (position) => {
                currentLatitude = position.coords.latitude;
                currentLongitude = position.coords.longitude;

                gpsStatus.textContent =
                    `Location obtained: ${currentLatitude.toFixed(6)}, ${currentLongitude.toFixed(6)}`;
            },
            (error) => {
                console.error("GPS error:", error);

                gpsStatus.textContent =
                    "Could not obtain current location.";
            }
        );
    });


document
    .getElementById("submitOccurrence")
    .addEventListener("click", async () => {
        const registerMessage =
            document.getElementById("registerMessage");

        const cpf =
            document.getElementById("cpf").value.trim();

        const type =
            document.getElementById("type").value.trim();

        const description =
            document.getElementById("description").value.trim();

        const address =
            document.getElementById("address").value.trim();

        const typeId =
            Number(document.getElementById("typeId").value);

        if (
            !cpf ||
            !type ||
            !description ||
            !address ||
            !currentLatitude ||
            !currentLongitude
        ) {
            registerMessage.textContent =
                "Preencha todos os campos e obtenha a localização GPS.";
            return;
        }

        const occurrence = {
            usuario_cpf: cpf,
            tipo: type,
            descricao: description,
            endereco: address,
            data: new Date().toISOString().split("T")[0],
            latitude: currentLatitude,
            longitude: currentLongitude,
            tipo_ocorrencia_id: typeId
        };

        try {
            registerMessage.textContent =
                "Registrando ocorrência...";

            const response = await fetch(OCCURRENCES_URL, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(occurrence)
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(
                    result.erro || "Erro ao registrar ocorrência"
                );
            }

            registerMessage.textContent =
                `Ocorrência registrada com sucesso! ID: ${result.id}`;

            document.getElementById("description").value = "";

            await loadOccurrences();

        } catch (error) {
            registerMessage.textContent =
                "Erro ao registrar ocorrência.";

            console.error("Registration error:", error);
        }
    });


loadOccurrences();