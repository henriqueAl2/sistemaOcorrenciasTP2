/* Vue home page for the AlertaDF map and occurrence form. */
(() => {
  const { createApp } = Vue;
  let map;
  let markerLayer;

  function safePopup(occurrence) {
    const content = document.createElement("div");
    content.className = "occurrence-popup";

    const title = document.createElement("strong");
    title.textContent = occurrence.categoria_nome || occurrence.tipo || "Ocorrência";
    content.append(title);

    if (occurrence.descricao) {
      const description = document.createElement("p");
      description.textContent = occurrence.descricao;
      content.append(description);
    }

    const details = document.createElement("p");
    const date = occurrence.data ? new Date(`${occurrence.data}T00:00:00`).toLocaleDateString("pt-BR") : "Data não informada";
    details.textContent = `${occurrence.endereco || "Endereço não informado"} · ${date}${occurrence.status ? ` · ${occurrence.status}` : ""}`;
    content.append(details);
    return content;
  }

  const vueApp = createApp({
    data() {
      return {
        occurrences: [],
        types: [],
        loadingOccurrences: false,
        loadingTypes: false,
        occurrenceError: false,
        occurrenceMessage: "Carregando ocorrências…",
        typeError: "",
        searchTerm: "",
        regionFilter: "",
        locating: false,
        gpsError: false,
        gpsMessage: "A localização GPS é necessária para registrar o ponto no mapa.",
        submitting: false,
        submitError: false,
        submitMessage: "",
        form: {
          cpf: "",
          typeId: "",
          description: "",
          address: "",
          latitude: null,
          longitude: null,
        },
      };
    },
    computed: {
      visibleCount() {
        return this.occurrences.filter((item) => this.hasCoordinates(item)).length;
      },
    },
    mounted() {
      map = L.map("occurrence-map", { scrollWheelZoom: false }).setView([-15.7939, -47.8828], 12);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap contributors",
      }).addTo(map);
      markerLayer = L.layerGroup().addTo(map);
      this.loadTypes();
      this.loadOccurrences();
    },
    methods: {
      hasCoordinates(item) {
        if (item.latitude === null || item.latitude === undefined || item.longitude === null || item.longitude === undefined) return false;
        const latitude = Number(item.latitude);
        const longitude = Number(item.longitude);
        return Number.isFinite(latitude) && Number.isFinite(longitude)
          && latitude >= -90 && latitude <= 90 && longitude >= -180 && longitude <= 180;
      },
      async fetchJson(url, options) {
        const response = await fetch(url, options);
        let body = {};
        try { body = await response.json(); } catch (_) { /* The status still explains non-JSON errors. */ }
        if (!response.ok) throw new Error(body.erro || `Falha na solicitação (${response.status}).`);
        return body;
      },
      async loadTypes() {
        this.loadingTypes = true;
        this.typeError = "";
        try {
          const response = await this.fetchJson("/api/occurrence-types");
          this.types = Array.isArray(response) ? response : [];
          if (this.types.length && !this.form.typeId) this.form.typeId = this.types[0].id;
          if (!this.types.length) this.typeError = "Nenhum tipo cadastrado.";
        } catch (error) {
          this.typeError = `Não foi possível carregar os tipos: ${error.message}`;
        } finally {
          this.loadingTypes = false;
        }
      },
      async loadOccurrences() {
        this.loadingOccurrences = true;
        this.occurrenceError = false;
        this.occurrenceMessage = "Carregando ocorrências…";
        const query = new URLSearchParams();
        if (this.searchTerm) query.set("q", this.searchTerm);
        if (this.regionFilter) query.set("regiao", this.regionFilter);
        try {
          const suffix = query.toString() ? `?${query.toString()}` : "";
          const response = await this.fetchJson(`/api/occurrences${suffix}`);
          this.occurrences = Array.isArray(response) ? response : [];
          const mappedCount = this.occurrences.filter((item) => this.hasCoordinates(item)).length;
          this.occurrenceMessage = mappedCount
            ? `${mappedCount} ${mappedCount === 1 ? "ocorrência localizada" : "ocorrências localizadas"}.`
            : "Nenhuma ocorrência com coordenadas corresponde aos filtros.";
          this.renderMarkers();
        } catch (error) {
          this.occurrences = [];
          markerLayer.clearLayers();
          this.occurrenceError = true;
          this.occurrenceMessage = `Não foi possível carregar o mapa: ${error.message}`;
        } finally {
          this.loadingOccurrences = false;
        }
      },
      renderMarkers() {
        markerLayer.clearLayers();
        const mapped = this.occurrences.filter((item) => this.hasCoordinates(item));
        for (const occurrence of mapped) {
          const marker = L.marker([Number(occurrence.latitude), Number(occurrence.longitude)]);
          marker.bindPopup(safePopup(occurrence));
          marker.addTo(markerLayer);
        }
        if (mapped.length === 1) {
          map.setView([Number(mapped[0].latitude), Number(mapped[0].longitude)], 15);
        } else if (mapped.length > 1) {
          map.fitBounds(L.featureGroup(markerLayer.getLayers()).getBounds().pad(0.15), { maxZoom: 15 });
        }
      },
      getLocation() {
        this.gpsError = false;
        this.submitMessage = "";
        if (!navigator.geolocation) {
          this.gpsError = true;
          this.gpsMessage = "Este navegador não oferece localização GPS.";
          return;
        }
        this.locating = true;
        this.gpsMessage = "Aguardando autorização de localização…";
        navigator.geolocation.getCurrentPosition(
          (position) => {
            this.form.latitude = position.coords.latitude;
            this.form.longitude = position.coords.longitude;
            this.gpsMessage = "Localização obtida com sucesso.";
            this.locating = false;
          },
          (error) => {
            this.gpsError = true;
            this.gpsMessage = error.code === error.PERMISSION_DENIED
              ? "Permita o acesso à localização para usar o GPS."
              : "Não foi possível obter a localização. Tente novamente.";
            this.locating = false;
          },
          { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 },
        );
      },
      formatCpf(event) {
        const digits = event.target.value.replace(/\D/g, "").slice(0, 11);
        let formatted = digits;
        if (digits.length > 9) {
          formatted = `${digits.slice(0, 3)}.${digits.slice(3, 6)}.${digits.slice(6, 9)}-${digits.slice(9)}`;
        } else if (digits.length > 6) {
          formatted = `${digits.slice(0, 3)}.${digits.slice(3, 6)}.${digits.slice(6)}`;
        } else if (digits.length > 3) {
          formatted = `${digits.slice(0, 3)}.${digits.slice(3)}`;
        }
        this.form.cpf = formatted;
      },
      localDate() {
        const now = new Date();
        const offset = now.getTimezoneOffset() * 60000;
        return new Date(now.getTime() - offset).toISOString().slice(0, 10);
      },
      async submitOccurrence() {
        this.submitError = false;
        this.submitMessage = "";
        if (this.form.latitude === null || this.form.longitude === null) {
          this.submitError = true;
          this.submitMessage = "Obtenha a localização GPS antes de enviar.";
          return;
        }
        const selectedType = this.types.find((item) => Number(item.id) === Number(this.form.typeId));
        if (!selectedType) {
          this.submitError = true;
          this.submitMessage = "Selecione um tipo de ocorrência válido.";
          return;
        }
        this.submitting = true;
        try {
          const response = await this.fetchJson("/api/occurrences", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              usuario_cpf: this.form.cpf,
              tipo: selectedType.nome,
              descricao: this.form.description,
              endereco: this.form.address,
              data: this.localDate(),
              latitude: this.form.latitude,
              longitude: this.form.longitude,
              tipo_ocorrencia_id: selectedType.id,
            }),
          });
          this.submitMessage = `Ocorrência registrada. Código ${response.id}.`;
          this.submitError = false;
          this.form.description = "";
          await this.loadOccurrences();
        } catch (error) {
          this.submitError = true;
          this.submitMessage = `Não foi possível registrar: ${error.message}`;
        } finally {
          this.submitting = false;
        }
      },
    },
  });
  vueApp.config.compilerOptions.delimiters = ["[[", "]]"];
  vueApp.mount("#app");
})();
