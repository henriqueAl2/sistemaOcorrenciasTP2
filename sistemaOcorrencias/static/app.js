/* Vue home page for the AlertaDF map and occurrence form. */
(() => {
  const { createApp } = Vue;
  let map;
  let markerLayer;
  let alertLayer;
  const markersById = new Map();
  const CPF_STORAGE_KEY = "alertadf.cpf";
  const UNREAD_REFRESH_MS = 30000;

  /* The database keeps legacy lowercase statuses ("aberta"); show them capitalized. */
  function statusLabel(status) {
    const text = String(status || "").trim();
    if (!text) return "Aberta";
    return text.charAt(0).toUpperCase() + text.slice(1);
  }

  function maskCpf(value) {
    const digits = String(value || "").replace(/\D/g, "").slice(0, 11);
    if (digits.length > 9) return `${digits.slice(0, 3)}.${digits.slice(3, 6)}.${digits.slice(6, 9)}-${digits.slice(9)}`;
    if (digits.length > 6) return `${digits.slice(0, 3)}.${digits.slice(3, 6)}.${digits.slice(6)}`;
    if (digits.length > 3) return `${digits.slice(0, 3)}.${digits.slice(3)}`;
    return digits;
  }

  function readSavedCpf() {
    try { return window.localStorage.getItem(CPF_STORAGE_KEY) || ""; } catch (_) { return ""; }
  }

  function saveCpf(cpf) {
    try {
      if (cpf) window.localStorage.setItem(CPF_STORAGE_KEY, cpf);
      else window.localStorage.removeItem(CPF_STORAGE_KEY);
    } catch (_) { /* Storage may be unavailable; the CPF then lasts until the page reloads. */ }
  }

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
    details.textContent = `${occurrence.endereco || "Endereço não informado"} · ${date} · ${statusLabel(occurrence.status)}`;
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
        isAdmin: document.getElementById("app")?.dataset.admin === "true",
        user: { cpf: "", cpfInput: "", checking: false, message: "", error: false },
        notifications: [],
        unreadCount: 0,
        notificationsMessage: "",
        notificationsError: false,
        following: [],
        followingMessage: "",
        followingError: false,
        alerts: [],
        alertForm: { latitude: null, longitude: null, radius: 2, typeId: "" },
        picking: false,
        savingAlert: false,
        alertMessage: "",
        alertError: false,
        selected: null,
        selectedStatus: null,
        selectedFollowing: null,
        nextStatus: "",
        workingSelected: false,
        selectedMessage: "",
        selectedError: false,
      };
    },
    computed: {
      visibleCount() {
        return this.occurrences.filter((item) => this.hasCoordinates(item)).length;
      },
      nextOptions() {
        return this.selectedStatus ? this.selectedStatus.proximos_status : [];
      },
      currentStatus() {
        if (this.selectedStatus) return this.selectedStatus.status;
        return this.selected ? this.selected.status : "";
      },
    },
    mounted() {
      map = L.map("occurrence-map", { scrollWheelZoom: false }).setView([-15.7939, -47.8828], 12);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap contributors",
      }).addTo(map);
      markerLayer = L.layerGroup().addTo(map);
      alertLayer = L.layerGroup().addTo(map);
      map.on("click", (event) => this.onMapClick(event));
      this.loadTypes();
      this.loadOccurrences();
      const savedCpf = readSavedCpf();
      if (savedCpf) {
        this.user.cpfInput = savedCpf;
        this.identify();
      }
      window.setInterval(() => this.refreshUnread(), UNREAD_REFRESH_MS);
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
        if (!response.ok) {
          const error = new Error(body.erro || `Falha na solicitação (${response.status}).`);
          error.status = response.status;
          throw error;
        }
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
        markersById.clear();
        const mapped = this.occurrences.filter((item) => this.hasCoordinates(item));
        for (const occurrence of mapped) {
          const marker = L.marker([Number(occurrence.latitude), Number(occurrence.longitude)]);
          marker.bindPopup(safePopup(occurrence));
          marker.on("click", () => this.selectOccurrence(occurrence.id));
          marker.addTo(markerLayer);
          markersById.set(Number(occurrence.id), marker);
        }
        if (this.selected) {
          const updated = this.occurrences.find((item) => Number(item.id) === Number(this.selected.id));
          if (updated) this.selected = updated;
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
        this.form.cpf = maskCpf(event.target.value);
      },
      formatUserCpf(event) {
        this.user.cpfInput = maskCpf(event.target.value);
      },
      statusLabel,
      statusClass(status) {
        const label = statusLabel(status).toLowerCase();
        if (label === "resolvida") return "is-done";
        if (label === "cancelada") return "is-cancelled";
        if (label === "aberta") return "is-open";
        return "is-progress";
      },
      typeName(id) {
        if (id === null || id === undefined) return "Todos os tipos";
        const type = this.types.find((item) => Number(item.id) === Number(id));
        return type ? type.nome : `Tipo ${id}`;
      },
      formatDateTime(value) {
        if (!value) return "";
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return value;
        return date.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
      },
      formatDate(value) {
        if (!value) return "";
        const date = new Date(`${value}T00:00:00`);
        return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString("pt-BR");
      },
      userHeaders(extra) {
        return { ...(extra || {}), "X-Usuario-CPF": this.user.cpf };
      },
      showMap() {
        document.getElementById("occurrence-map").scrollIntoView({ behavior: "smooth", block: "center" });
      },

      /* ---- Identificação provisória (sem login de usuário comum) ---- */
      async identify() {
        const cpf = maskCpf(this.user.cpfInput);
        this.user.error = false;
        this.user.message = "";
        if (cpf.length !== 14) {
          this.user.error = true;
          this.user.message = "Informe os 11 dígitos do CPF.";
          return;
        }
        this.user.checking = true;
        try {
          const response = await this.fetchJson("/api/notificacoes/nao-lidas/total", {
            headers: { "X-Usuario-CPF": cpf },
          });
          this.user.cpf = cpf;
          this.unreadCount = Number(response.total) || 0;
          saveCpf(cpf);
          if (!this.form.cpf) this.form.cpf = cpf;
          await this.loadUserData();
        } catch (error) {
          this.user.error = true;
          this.user.message = error.status === 401
            ? "CPF não encontrado. Confira o número ou use um usuário cadastrado."
            : `Não foi possível identificar: ${error.message}`;
        } finally {
          this.user.checking = false;
        }
      },
      changeUser() {
        this.user.cpf = "";
        this.user.message = "";
        this.user.error = false;
        this.notifications = [];
        this.unreadCount = 0;
        this.following = [];
        this.alerts = [];
        this.selectedFollowing = null;
        this.picking = false;
        this.alertForm.latitude = null;
        this.alertForm.longitude = null;
        saveCpf("");
        this.drawAlerts();
      },
      async loadUserData() {
        await Promise.all([this.loadNotifications(), this.loadFollowing(), this.loadAlerts()]);
        if (this.selected) await this.loadSelectedFollowing(this.selected.id);
      },

      /* ---- Notificações ---- */
      async loadNotifications() {
        if (!this.user.cpf) return;
        this.notificationsError = false;
        try {
          const list = await this.fetchJson("/api/notificacoes", { headers: this.userHeaders() });
          this.notifications = Array.isArray(list) ? list : [];
          this.unreadCount = this.notifications.filter((item) => !item.lida).length;
          this.notificationsMessage = "";
        } catch (error) {
          this.notificationsError = true;
          this.notificationsMessage = `Não foi possível carregar as notificações: ${error.message}`;
        }
      },
      async refreshUnread() {
        if (!this.user.cpf) return;
        try {
          const response = await this.fetchJson("/api/notificacoes/nao-lidas/total", { headers: this.userHeaders() });
          if (Number(response.total) !== this.unreadCount) await this.loadNotifications();
        } catch (_) { /* Background refresh: the next attempt or a manual update will try again. */ }
      },
      async markRead(notification) {
        try {
          const updated = await this.fetchJson(`/api/notificacoes/${notification.id}/lida`, {
            method: "PATCH",
            headers: this.userHeaders(),
          });
          notification.lida = Boolean(updated.lida);
          this.unreadCount = this.notifications.filter((item) => !item.lida).length;
        } catch (error) {
          this.notificationsError = true;
          this.notificationsMessage = `Não foi possível marcar como lida: ${error.message}`;
        }
      },
      async markAllRead() {
        try {
          await this.fetchJson("/api/notificacoes/lidas", { method: "PATCH", headers: this.userHeaders() });
          await this.loadNotifications();
        } catch (error) {
          this.notificationsError = true;
          this.notificationsMessage = `Não foi possível marcar todas como lidas: ${error.message}`;
        }
      },
      async openNotification(notification) {
        if (!notification.lida) await this.markRead(notification);
        if (notification.id_ocorrencia) await this.selectOccurrence(notification.id_ocorrencia, { pan: true });
      },

      /* ---- Ocorrência selecionada: acompanhar e status ---- */
      async selectOccurrence(id, options) {
        const occurrenceId = Number(id);
        const occurrence = this.occurrences.find((item) => Number(item.id) === occurrenceId);
        this.selected = occurrence || { id: occurrenceId };
        this.selectedStatus = null;
        this.selectedFollowing = null;
        this.nextStatus = "";
        this.selectedError = false;
        this.selectedMessage = occurrence ? "" : "Esta ocorrência não está no mapa com os filtros atuais.";
        if (options && options.pan) {
          const marker = markersById.get(occurrenceId);
          if (marker) {
            map.setView(marker.getLatLng(), Math.max(map.getZoom(), 16));
            marker.openPopup();
          }
          this.showMap();
        }
        await Promise.all([this.loadSelectedStatus(occurrenceId), this.loadSelectedFollowing(occurrenceId)]);
      },
      clearSelection() {
        this.selected = null;
        this.selectedStatus = null;
        this.selectedFollowing = null;
        this.selectedMessage = "";
      },
      async loadSelectedStatus(id) {
        try {
          const info = await this.fetchJson(`/api/ocorrencias/${id}/status`);
          if (!this.selected || Number(this.selected.id) !== Number(id)) return;
          this.selectedStatus = info;
          this.nextStatus = info.proximos_status[0] || "";
        } catch (error) {
          if (!this.selected || Number(this.selected.id) !== Number(id)) return;
          this.selectedError = true;
          this.selectedMessage = `Não foi possível consultar o status: ${error.message}`;
        }
      },
      async loadSelectedFollowing(id) {
        if (!this.user.cpf) return;
        try {
          const info = await this.fetchJson(`/api/ocorrencias/${id}/acompanhamento`, { headers: this.userHeaders() });
          if (!this.selected || Number(this.selected.id) !== Number(id)) return;
          this.selectedFollowing = Boolean(info.acompanhando);
        } catch (error) {
          if (!this.selected || Number(this.selected.id) !== Number(id)) return;
          this.selectedError = true;
          this.selectedMessage = `Não foi possível consultar o acompanhamento: ${error.message}`;
        }
      },
      async toggleFollow() {
        if (!this.selected || !this.user.cpf) return;
        const id = this.selected.id;
        const following = this.selectedFollowing;
        this.workingSelected = true;
        this.selectedError = false;
        try {
          await this.fetchJson(`/api/ocorrencias/${id}/acompanhamento`, {
            method: following ? "DELETE" : "POST",
            headers: this.userHeaders(),
          });
          this.selectedFollowing = !following;
          this.selectedMessage = following
            ? "Você deixou de acompanhar esta ocorrência."
            : "Você passou a acompanhar esta ocorrência e será avisado quando o status mudar.";
          await this.loadFollowing();
        } catch (error) {
          this.selectedError = true;
          this.selectedMessage = error.message;
        } finally {
          this.workingSelected = false;
        }
      },
      async changeStatus() {
        if (!this.selected || !this.nextStatus) return;
        const id = this.selected.id;
        this.workingSelected = true;
        this.selectedError = false;
        try {
          const result = await this.fetchJson(`/api/ocorrencias/${id}/status`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ status: this.nextStatus }),
          });
          this.selectedMessage = `Status alterado de ${result.status_anterior} para ${result.status}. Quem acompanha foi notificado.`;
          await this.loadOccurrences();
          await this.loadSelectedStatus(id);
          await Promise.all([this.loadNotifications(), this.loadFollowing()]);
        } catch (error) {
          this.selectedError = true;
          this.selectedMessage = error.status === 403
            ? "Sua sessão de administrador expirou. Entre de novo para mudar o status."
            : error.message;
        } finally {
          this.workingSelected = false;
        }
      },

      /* ---- Ocorrências acompanhadas ---- */
      async loadFollowing() {
        if (!this.user.cpf) return;
        this.followingError = false;
        try {
          const list = await this.fetchJson("/api/acompanhamentos", { headers: this.userHeaders() });
          this.following = Array.isArray(list) ? list : [];
          this.followingMessage = "";
        } catch (error) {
          this.followingError = true;
          this.followingMessage = `Não foi possível carregar os acompanhamentos: ${error.message}`;
        }
      },
      async unfollow(item) {
        try {
          await this.fetchJson(`/api/ocorrencias/${item.id_ocorrencia}/acompanhamento`, {
            method: "DELETE",
            headers: this.userHeaders(),
          });
          if (this.selected && Number(this.selected.id) === Number(item.id_ocorrencia)) this.selectedFollowing = false;
          await this.loadFollowing();
        } catch (error) {
          this.followingError = true;
          this.followingMessage = `Não foi possível deixar de acompanhar: ${error.message}`;
        }
      },

      /* ---- Alertas por região ---- */
      async loadAlerts() {
        if (!this.user.cpf) return;
        try {
          const list = await this.fetchJson("/api/alertas-regiao", { headers: this.userHeaders() });
          this.alerts = Array.isArray(list) ? list : [];
        } catch (error) {
          this.alertError = true;
          this.alertMessage = `Não foi possível carregar os alertas: ${error.message}`;
        }
        this.drawAlerts();
      },
      drawAlerts() {
        if (!alertLayer) return;
        alertLayer.clearLayers();
        for (const alert of this.alerts) {
          if (alert.latitude === null || alert.longitude === null) continue;
          L.circle([alert.latitude, alert.longitude], {
            radius: alert.raio_km * 1000,
            color: "#b7791f",
            weight: 2,
            fillOpacity: 0.06,
            interactive: false,
          }).addTo(alertLayer);
        }
        const { latitude, longitude, radius } = this.alertForm;
        if (latitude !== null && longitude !== null) {
          const radiusKm = Number(radius) >= 1 && Number(radius) <= 50 ? Number(radius) : 1;
          L.circle([latitude, longitude], {
            radius: radiusKm * 1000,
            color: "#0d7882",
            weight: 2,
            dashArray: "6 6",
            fillOpacity: 0.05,
            interactive: false,
          }).addTo(alertLayer);
        }
      },
      useLocationForAlert() {
        this.alertError = false;
        this.picking = false;
        if (!navigator.geolocation) {
          this.alertError = true;
          this.alertMessage = "Este navegador não oferece localização GPS.";
          return;
        }
        this.alertMessage = "Aguardando autorização de localização…";
        navigator.geolocation.getCurrentPosition(
          (position) => {
            this.setAlertCenter(position.coords.latitude, position.coords.longitude);
            this.alertMessage = "Centro do alerta definido pela sua localização.";
          },
          () => {
            this.alertError = true;
            this.alertMessage = "Não foi possível obter a localização. Use \"Escolher no mapa\".";
          },
          { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 },
        );
      },
      startPicking() {
        this.picking = true;
        this.alertError = false;
        this.alertMessage = "Clique no mapa para escolher o centro do alerta.";
        this.showMap();
      },
      onMapClick(event) {
        if (!this.picking) return;
        this.picking = false;
        this.setAlertCenter(event.latlng.lat, event.latlng.lng);
        this.alertMessage = "Centro do alerta escolhido no mapa.";
      },
      setAlertCenter(latitude, longitude) {
        this.alertForm.latitude = Number(latitude.toFixed(6));
        this.alertForm.longitude = Number(longitude.toFixed(6));
        this.drawAlerts();
      },
      async saveAlert() {
        this.alertError = false;
        const { latitude, longitude, typeId } = this.alertForm;
        const radius = Number(this.alertForm.radius);
        if (latitude === null || longitude === null) {
          this.alertError = true;
          this.alertMessage = "Escolha o centro do alerta pela localização ou no mapa.";
          return;
        }
        if (!Number.isInteger(radius) || radius < 1 || radius > 50) {
          this.alertError = true;
          this.alertMessage = "O raio deve ser um número inteiro de 1 a 50 km.";
          return;
        }
        this.savingAlert = true;
        try {
          await this.fetchJson("/api/alertas-regiao", {
            method: "POST",
            headers: this.userHeaders({ "Content-Type": "application/json" }),
            body: JSON.stringify({
              latitude,
              longitude,
              raio_km: radius,
              id_tipo: typeId === "" ? null : Number(typeId),
            }),
          });
          this.alertMessage = "Alerta criado. Você será avisado de novas ocorrências nessa região.";
          this.alertForm.latitude = null;
          this.alertForm.longitude = null;
          await this.loadAlerts();
        } catch (error) {
          this.alertError = true;
          this.alertMessage = error.message;
        } finally {
          this.savingAlert = false;
        }
      },
      async deleteAlert(alert) {
        try {
          await this.fetchJson(`/api/alertas-regiao/${alert.id}`, { method: "DELETE", headers: this.userHeaders() });
          await this.loadAlerts();
          this.alertError = false;
          this.alertMessage = "Alerta excluído.";
        } catch (error) {
          this.alertError = true;
          this.alertMessage = `Não foi possível excluir: ${error.message}`;
        }
      },
      showAlert(alert) {
        if (alert.latitude === null || alert.longitude === null) return;
        map.fitBounds(L.latLng(alert.latitude, alert.longitude).toBounds(alert.raio_km * 2000));
        this.showMap();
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
