(function () {
  var form = document.getElementById("crm-ficha-form");
  if (!form) return;
  var cliente = form.querySelector("[name=cliente]");
  var grupo = form.querySelector("[name=grupo]");
  var curso = form.querySelector("[name=curso]");
  if (cliente) {
    cliente.addEventListener("change", function () {
      if (grupo) grupo.value = "";
      if (curso) curso.value = "";
      form.submit();
    });
  }
  if (grupo) {
    grupo.addEventListener("change", function () {
      form.submit();
    });
  }
  if (curso) {
    curso.addEventListener("change", function () {
      form.submit();
    });
  }

  var el = document.getElementById("crm-mapa");
  var raw = document.getElementById("crm-marcadores");
  if (!el || !raw || typeof L === "undefined") return;
  var marcas = [];
  try {
    marcas = JSON.parse(raw.textContent);
  } catch (e) {
    return;
  }
  var map = L.map(el, { scrollWheelZoom: false }).setView([4.57, -74.29], 5);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 14,
    attribution: "&copy; OSM",
  }).addTo(map);
  var bounds = [];
  marcas.forEach(function (m) {
    if (m.lat == null || m.lng == null) return;
    L.circleMarker([m.lat, m.lng], {
      radius: 7,
      color: "#5F3A6E",
      fillColor: "#9A6CAC",
      fillOpacity: 0.95,
      weight: 2,
    })
      .addTo(map)
      .bindPopup(
        "<strong>" +
          (m.municipio || "") +
          "</strong><br>" +
          (m.cantidad || 0) +
          " participante(s)"
      );
    bounds.push([m.lat, m.lng]);
  });
  if (bounds.length) {
    try {
      map.fitBounds(bounds, { padding: [24, 24] });
    } catch (e) {}
  }
  setTimeout(function () {
    map.invalidateSize();
  }, 200);
})();
