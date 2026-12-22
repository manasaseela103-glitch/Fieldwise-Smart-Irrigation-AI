(() => {
  const translate = (text) => window.fieldwiseTranslate ? window.fieldwiseTranslate(text) : text;
  const menuButton = document.querySelector(".mobile-menu");
  const sidebar = document.querySelector(".sidebar");
  if (menuButton && sidebar) {
    menuButton.addEventListener("click", () => {
      const isOpen = sidebar.classList.toggle("open");
      menuButton.setAttribute("aria-expanded", String(isOpen));
    });
    document.addEventListener("click", (event) => {
      if (sidebar.classList.contains("open") && !sidebar.contains(event.target) && !menuButton.contains(event.target)) {
        sidebar.classList.remove("open");
        menuButton.setAttribute("aria-expanded", "false");
      }
    });
  }

  document.addEventListener("invalid", (event) => {
    const field = event.target;
    if (!(field instanceof HTMLInputElement || field instanceof HTMLSelectElement || field instanceof HTMLTextAreaElement)) return;
    let messageType = "invalid";
    if (field.validity.valueMissing) messageType = "required";
    else if (field.validity.typeMismatch && field.type === "email") messageType = "email";
    else if (field.validity.rangeUnderflow || field.validity.tooShort) messageType = "min";
    else if (field.validity.rangeOverflow || field.validity.tooLong) messageType = "max";
    field.setCustomValidity(window.fieldwiseValidation ? window.fieldwiseValidation(messageType) : "");
  }, true);
  document.addEventListener("input", (event) => {
    if (event.target && typeof event.target.setCustomValidity === "function") {
      event.target.setCustomValidity("");
    }
  });
  document.addEventListener("change", (event) => {
    if (event.target && typeof event.target.setCustomValidity === "function") {
      event.target.setCustomValidity("");
    }
  });

  const cropSelect = document.getElementById("health_crop");
  if (cropSelect && window.cropHealthSymptoms) {
    const options = Array.from(document.querySelectorAll(".symptom-option"));
    const emptyMessage = document.getElementById("symptoms-empty");
    const updateSymptoms = () => {
      const crop = cropSelect.value;
      let shown = 0;
      options.forEach((option) => {
        const applicable = crop && (option.dataset.crops || "").split(",").includes(crop);
        option.hidden = !applicable;
        if (!applicable) {
          const checkbox = option.querySelector('input[type="checkbox"]');
          checkbox.checked = false;
        } else {
          shown += 1;
        }
      });
      if (emptyMessage) emptyMessage.hidden = shown > 0;
    };
    cropSelect.addEventListener("change", updateSymptoms);
    updateSymptoms();
  }

  const search = document.getElementById("workspace-search");
  if (search) {
    const searchable = Array.from(document.querySelectorAll("[data-searchable]"));
    search.addEventListener("input", () => {
      const query = search.value.trim().toLocaleLowerCase();
      searchable.forEach((item) => {
        item.hidden = Boolean(query) && !item.textContent.toLocaleLowerCase().includes(query);
      });
    });
    search.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        search.value = "";
        search.dispatchEvent(new Event("input", { bubbles: true }));
      }
    });
  }

  const forecast = Array.isArray(window.dashboardData) ? window.dashboardData : [];
  const history = Array.isArray(window.dashboardHistory) ? window.dashboardHistory : [];
  if (typeof Chart === "undefined") return;
  const cropPalette = ["#287A50", "#5E9A72", "#8BB69A", "#B6D2C0", "#A6C94A", "#D1DFD5"];
  const statusPalette = { severe: "#CF6257", moderate: "#E8AD28", mild: "#287A50" };
  const statusForMoisture = (value) => value < 20 ? "severe" : value < 30 ? "moderate" : "mild";
  const statusColor = (value) => statusPalette[statusForMoisture(value)];
  const charts = [];
  const legendRenderers = [];

  const addDoughnut = (canvasId, legendId, entries, palette, centerCount) => {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !entries.length) return;
    const labels = entries.map((entry) => entry.label);
    const values = entries.map((entry) => entry.value);
    const colors = entries.map((_, index) => palette[index % palette.length]);
    const chart = new Chart(canvas, {
      type: "doughnut",
      data: { labels, datasets: [{ data: values, backgroundColor: colors, borderColor: "#fff", borderWidth: 3, hoverOffset: 4 }] },
      options: { maintainAspectRatio: false, cutout: "72%", plugins: { legend: { display: false }, tooltip: { callbacks: { label: (context) => `${context.label}: ${context.parsed}` } } } },
    });
    const legend = document.getElementById(legendId);
    if (legend) {
      const renderLegend = () => {
        legend.replaceChildren();
        entries.forEach((entry, index) => {
          const item = document.createElement("li");
          const dot = document.createElement("span");
          const text = document.createElement("span");
          const count = document.createElement("strong");
          dot.className = "legend-dot";
          dot.style.backgroundColor = colors[index];
          const label = entry.label.charAt(0).toUpperCase() + entry.label.slice(1);
          text.textContent = translate(label);
          count.textContent = String(entry.value);
          item.append(dot, text, count);
          legend.append(item);
        });
      };
      renderLegend();
      legendRenderers.push(renderLegend);
    }
    const center = canvas.parentElement.querySelector(".doughnut-center strong");
    if (center) center.textContent = String(centerCount);
  };

  if (history.length) {
    const cropCounts = new Map();
    const conditionCounts = { severe: 0, moderate: 0, mild: 0 };
    history.forEach((item) => {
      cropCounts.set(item.crop, (cropCounts.get(item.crop) || 0) + 1);
      conditionCounts[statusForMoisture(item.moisture)] += 1;
    });
    const cropEntries = Array.from(cropCounts, ([label, value]) => ({ label, value }));
    const conditionEntries = [
      { label: "Severe", value: conditionCounts.severe },
      { label: "Moderate", value: conditionCounts.moderate },
      { label: "Mild", value: conditionCounts.mild },
    ].filter((entry) => entry.value > 0);
    addDoughnut("cropMixChart", "cropMixLegend", cropEntries, cropPalette, history.length);
    addDoughnut("cropHealthChart", "cropHealthLegend", conditionEntries, [statusPalette.severe, statusPalette.moderate, statusPalette.mild], history.length);
  }

  const historyPoints = history.slice().reverse().map((item) => ({
    label: item.label,
    moisture: item.moisture,
    actual: true,
  }));
  const forecastPoints = historyPoints.length && forecast[0] && forecast[0].actual ? forecast.slice(1) : forecast;
  const moisturePoints = historyPoints.concat(forecastPoints);
  const labels = moisturePoints.map((point) => point.label === "Latest" ? translate("Latest") : translate(point.label));
  const moisture = moisturePoints.map((point) => point.moisture);
  const thresholdPlugin = {
    id: "moistureThreshold",
    afterDraw(chart) {
      const scale = chart.scales.y;
      if (!scale) return;
      const y = scale.getPixelForValue(30);
      const { ctx, chartArea } = chart;
      ctx.save();
      ctx.setLineDash([5, 5]);
      ctx.strokeStyle = "#E8AD28";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(chartArea.left, y);
      ctx.lineTo(chartArea.right, y);
      ctx.stroke();
      ctx.restore();
    },
  };
  const moistureCanvas = document.getElementById("moistureChart");
  if (moistureCanvas) {
    const moistureChart = new Chart(moistureCanvas, {
      type: "line",
      data: {
        labels,
        datasets: [{
          label: translate("Soil moisture"),
          data: moisture,
          borderColor: "#245b32",
          backgroundColor: "rgba(40, 122, 80, .08)",
          fill: true,
          tension: 0.32,
          borderWidth: 2.5,
          pointRadius: moisturePoints.map((point) => point.actual ? 3.5 : 3),
          pointBackgroundColor: moisturePoints.map((point, index) => point.actual ? statusColor(point.moisture) : "#fff"),
          pointBorderColor: moisturePoints.map((point) => statusColor(point.moisture)),
          pointBorderWidth: 2,
          segment: {
            borderColor: (context) => statusColor(context.p1.parsed.y),
            borderDash: (context) => context.p1DataIndex >= historyPoints.length ? [6, 4] : undefined,
          },
        }],
      },
      plugins: [thresholdPlugin],
      options: {
        maintainAspectRatio: false,
        responsive: true,
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: { label: (context) => `${context.parsed.y}% ${translate(moisturePoints[context.dataIndex].actual ? "measured" : "simulated estimate")}` } },
        },
        scales: {
          x: { grid: { display: false }, border: { display: false }, ticks: { color: "#858D89", font: { size: 9 }, maxRotation: 0, autoSkip: true, maxTicksLimit: 9 } },
          y: { min: 0, max: 100, grid: { color: "#E5EBE7" }, border: { display: false }, ticks: { color: "#858D89", font: { size: 9 }, callback: (value) => `${value}%` } },
        },
      },
    });
    charts.push({ chart: moistureChart, label: "Soil moisture", sourceLabels: moisturePoints.map((point) => point.label) });
  }

  const stressCanvas = document.getElementById("stressChart");
  if (stressCanvas) {
    const stress = forecast.map((day) => Math.max(0, 30 - day.moisture));
    const stressChart = new Chart(stressCanvas, {
      type: "bar",
      data: {
        labels,
        datasets: [{
          label: translate("Moisture deficit"),
          data: stress,
          backgroundColor: forecast.map((day) => statusColor(day.moisture)),
          borderRadius: 4,
          maxBarThickness: 22,
        }],
      },
      options: {
        maintainAspectRatio: false,
        responsive: true,
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: (context) => `${context.parsed.y}% ${translate("below 30% reference")}` } } },
        scales: {
          x: { grid: { display: false }, border: { display: false }, ticks: { color: "#858D89", font: { size: 8 } } },
          y: { beginAtZero: true, suggestedMax: 15, grid: { color: "#E5EBE7" }, border: { display: false }, ticks: { color: "#858D89", font: { size: 8 }, callback: (value) => `${value}%` } },
        },
      },
    });
    charts.push({ chart: stressChart, label: "Moisture deficit", sourceLabels: forecast.map((day) => day.label) });
  }

  document.addEventListener("change", (event) => {
    if (!event.target || event.target.id !== "language-switcher") return;
    charts.forEach(({ chart, label, sourceLabels }) => {
      chart.data.labels = sourceLabels.map((label) => translate(label === "Latest" ? "Latest" : label));
      chart.data.datasets[0].label = translate(label);
      chart.update();
    });
    legendRenderers.forEach((render) => render());
  });
})();
