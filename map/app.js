/* Interactive map: pick two points, draw the route on the real streets. */
(function () {
  "use strict";

  var panel = document.getElementById("panel");

  function fail(message) {
    var status = document.getElementById("status");
    if (status) { status.textContent = message; }
    var result = document.getElementById("result");
    if (result) { result.setAttribute("data-state", "error"); }
    if (panel) { panel.setAttribute("data-error", message); }
  }

  function start(network) {
  if (!network || !network.nodes || !network.nodes.length) {
    fail("The street data (network.js) did not load, so there is nothing to draw yet.");
    return;
  }
  if (!window.L || !window.AlameinRouter) {
    fail("The map library or the routing code did not load. Check the internet connection.");
    return;
  }

  var router = window.AlameinRouter.create(network);

  var map = L.map("map", {
    zoomControl: true,
    scrollWheelZoom: true,
    zoomSnap: 0.5
  }).setView(network.center, 13);

  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).addTo(map);

  var state = {
    mode: "car",
    start: null,
    end: null,
    armed: "start",
    routes: [],
    selected: 0
  };

  var routeLayer = L.layerGroup().addTo(map);
  var startMarker = null;
  var endMarker = null;

  var COLORS = { car: "#1c6fd0", foot: "#158a5b" };
  var ALT_COLOR = "#78838f"; /* the dashed alternative routes */
  var SPEEDS = { car: 40, foot: 4.8 }; /* km/h, rough city speeds */

  /* One decimal in kilometres, so two options of 13.1 and 13.5 km do not both
     read as 13 km. */
  function formatDistance(metres) {
    if (metres < 950) { return Math.round(metres / 10) * 10 + " m"; }
    var kilometres = metres / 1000;
    var text = kilometres >= 100 ? String(Math.round(kilometres)) : kilometres.toFixed(1);
    return text.replace(/\.0$/, "") + " km";
  }

  function formatDuration(seconds) {
    var minutes = Math.round(seconds / 60);
    if (minutes < 1) { return "under a minute"; }
    if (minutes < 60) { return "about " + minutes + " min"; }
    var hours = Math.floor(minutes / 60);
    var rest = minutes % 60;
    return "about " + hours + " h" + (rest ? " " + rest + " min" : "");
  }

  var KIND_WORDS = {
    motorway: "motorway", motorway_link: "motorway slip road",
    trunk: "main road", trunk_link: "main road", primary: "main road",
    primary_link: "main road", secondary: "main road", secondary_link: "main road",
    tertiary: "street", tertiary_link: "street", unclassified: "street",
    residential: "residential street", living_street: "residential street",
    service: "service road", road: "street", footway: "footpath",
    pedestrian: "pedestrian area", path: "path", steps: "steps",
    track: "track", cycleway: "cycleway", bridleway: "bridleway",
    corridor: "corridor"
  };

  /* Most streets in the new city have no name in OpenStreetMap yet, so fall
     back to what kind of road the route used. */
  function describeKinds(kinds) {
    if (!kinds) { return "streets"; }
    var parts = [];
    Object.keys(kinds).forEach(function (kind) {
      var word = KIND_WORDS[kind] || "street";
      if (parts.indexOf(word) === -1) { parts.push(word); }
    });
    if (!parts.length) { return "streets"; }
    if (parts.length === 1) { return parts[0]; }
    return parts.slice(0, 3).join(", ");
  }

  function formatPoint(point) {
    return point[0].toFixed(5) + ", " + point[1].toFixed(5);
  }

  function setMarker(kind, point) {
    var colour = kind === "start" ? "#1f9d55" : "#d64545";
    var marker = L.circleMarker(point, {
      radius: 8,
      color: "#ffffff",
      weight: 2,
      fillColor: colour,
      fillOpacity: 1
    }).addTo(map);
    marker.on("click", function (event) {
      L.DomEvent.stopPropagation(event);
    });
    return marker;
  }

  function updatePoints() {
    var startValue = document.getElementById("start-value");
    var endValue = document.getElementById("end-value");
    if (state.start) {
      startValue.textContent = formatPoint(state.start);
      startValue.classList.add("is-set");
    } else {
      startValue.textContent = "Click the map to set the start";
      startValue.classList.remove("is-set");
    }
    if (state.end) {
      endValue.textContent = formatPoint(state.end);
      endValue.classList.add("is-set");
    } else {
      endValue.textContent = "Then click again for the end";
      endValue.classList.remove("is-set");
    }
  }

  function clearRoute() {
    routeLayer.clearLayers();
    state.routes = [];
    state.selected = 0;
  }

  function routeSeconds(route) {
    return route.distance / 1000 / SPEEDS[state.mode] * 3600;
  }

  /* One row per option. The chosen route is the solid one on the map, the
     other rows are the dashed alternatives. Clicking a row chooses it. */
  function renderOptions() {
    var box = document.getElementById("options");
    if (!box) { return; }
    if (!state.routes.length) {
      box.innerHTML = "";
      box.hidden = true;
      return;
    }
    var rows = [];
    for (var i = 0; i < state.routes.length; i += 1) {
      var route = state.routes[i];
      var chosen = i === state.selected;
      rows.push(
        '<button type="button" class="option' + (chosen ? " is-selected" : "") +
        '" data-index="' + i + '" aria-pressed="' + (chosen ? "true" : "false") + '">' +
        '<span class="swatch ' + (chosen ? "solid" : "dashed") + '"></span>' +
        '<span class="option-text">' +
        '<span class="option-main">' + formatDistance(route.distance) + "</span>" +
        '<span class="option-time">' + formatDuration(routeSeconds(route)) + "</span>" +
        "</span>" +
        '<span class="option-tag">' + (i === 0 ? "Fastest" : "Alternative") + "</span>" +
        "</button>"
      );
    }
    box.innerHTML = rows.join("");
    box.hidden = false;
  }

  /* The chosen route is solid and coloured, the other ones are dashed and
     grey, the way the other options are drawn on Google Maps. */
  function paintRoutes() {
    routeLayer.clearLayers();
    for (var i = state.routes.length - 1; i >= 0; i -= 1) {
      var route = state.routes[i];
      var chosen = i === state.selected;
      var line = L.polyline(route.points, {
        color: chosen ? COLORS[state.mode] : ALT_COLOR,
        weight: chosen ? (state.mode === "car" ? 5 : 4) : 3,
        opacity: chosen ? 0.94 : 0.75,
        dashArray: chosen ? null : "9 7",
        lineJoin: "round",
        lineCap: "round"
      });
      line.routeIndex = i;
      line.on("click", function (event) {
        L.DomEvent.stopPropagation(event);
        selectRoute(this.routeIndex);
      });
      line.addTo(routeLayer);
    }
    if (startMarker) { startMarker.bringToFront(); }
    if (endMarker) { endMarker.bringToFront(); }
  }

  function selectRoute(index) {
    if (index < 0 || index >= state.routes.length || index === state.selected) { return; }
    state.selected = index;
    paintRoutes();
    showRoute({ ok: true });
  }

  function showRoute(result) {
    var box = document.getElementById("result");
    var distanceEl = document.getElementById("distance");
    var durationEl = document.getElementById("duration");
    var statusEl = document.getElementById("status");
    var detailsEl = document.getElementById("details");

    if (!result || !result.ok) {
      box.setAttribute("data-state", "error");
      box.removeAttribute("data-routes");
      box.removeAttribute("data-selected");
      distanceEl.textContent = "No route";
      durationEl.textContent = "";
      statusEl.textContent = (result && result.reason) || "No route found.";
      detailsEl.innerHTML = "";
      renderOptions();
      return;
    }

    var route = state.routes[state.selected];
    box.setAttribute("data-state", "route");
    box.setAttribute("data-mode", state.mode);
    box.setAttribute("data-routes", String(state.routes.length));
    box.setAttribute("data-selected", String(state.selected));
    box.setAttribute("data-distance", String(Math.round(route.distance)));
    box.setAttribute("data-points", String(route.points.length));

    distanceEl.textContent = formatDistance(route.distance);
    durationEl.textContent = formatDuration(routeSeconds(route));
    statusEl.textContent = (state.mode === "car" ? "Driving" : "Walking") +
      " route " + (state.selected + 1) + " of " + state.routes.length +
      (state.routes.length > 1
        ? ": the solid line is this one, the dashed lines are the other options."
        : ".");

    var names = route.names && route.names.length
      ? route.names.join(" &rarr; ")
      : describeKinds(route.kinds);
    var rows = [];
    rows.push('<div class="row"><span class="label">Streets</span>' +
      '<span class="streets">' + names + "</span></div>");
    rows.push('<div class="row"><span class="label">Bridges</span><span>' +
      (route.bridges ? route.bridges + (route.bridges === 1 ? " bridge" : " bridges") + " crossed" : "none on this route") +
      "</span></div>");
    rows.push('<div class="row"><span class="label">Points</span><span>' +
      formatPoint(route.start) + " to " + formatPoint(route.end) + "</span></div>");
    detailsEl.innerHTML = rows.join("");
    renderOptions();
  }

  /* The shortest route plus up to two different ones, then draw them all. */
  function drawRoutes() {
    clearRoute();
    if (!state.start || !state.end) {
      showRoute({ ok: false, reason: "Set both a start and an end point on the map." });
      return;
    }
    var result = router.routes(state.mode, state.start, state.end, 3);
    if (!result.ok) {
      showRoute(result);
      return;
    }
    state.routes = result.routes;
    state.selected = 0;
    paintRoutes();
    showRoute(result);
  }

  function setPoint(kind, point) {
    state[kind] = point;
    if (kind === "start") {
      if (startMarker) { map.removeLayer(startMarker); }
      startMarker = setMarker("start", point);
    } else {
      if (endMarker) { map.removeLayer(endMarker); }
      endMarker = setMarker("end", point);
    }
    updatePoints();
    drawRoutes();
  }

  function setMode(mode) {
    state.mode = mode;
    document.getElementById("mode-car").classList.toggle("is-on", mode === "car");
    document.getElementById("mode-foot").classList.toggle("is-on", mode === "foot");
    document.getElementById("mode-car").setAttribute("aria-pressed", mode === "car" ? "true" : "false");
    document.getElementById("mode-foot").setAttribute("aria-pressed", mode === "foot" ? "true" : "false");
    drawRoutes();
  }

  map.on("click", function (event) {
    var point = [event.latlng.lat, event.latlng.lng];
    if (state.armed === "start" || !state.start) {
      setPoint("start", point);
      state.armed = "end";
      if (state.end) { drawRoutes(); }
    } else {
      setPoint("end", point);
    }
  });

  document.getElementById("options").addEventListener("click", function (event) {
    var button = event.target.closest(".option");
    if (!button) { return; }
    selectRoute(parseInt(button.getAttribute("data-index"), 10));
  });

  document.getElementById("mode-car").addEventListener("click", function () { setMode("car"); });
  document.getElementById("mode-foot").addEventListener("click", function () { setMode("foot"); });

  document.getElementById("arm-start").addEventListener("click", function () {
    state.armed = "start";
    document.getElementById("status").textContent = "Click the map to set the start point.";
  });
  document.getElementById("arm-end").addEventListener("click", function () {
    state.armed = "end";
    document.getElementById("status").textContent = "Click the map to set the end point.";
  });

  document.getElementById("swap").addEventListener("click", function () {
    var start = state.start;
    state.start = state.end;
    state.end = start;
    if (startMarker) { map.removeLayer(startMarker); startMarker = null; }
    if (endMarker) { map.removeLayer(endMarker); endMarker = null; }
    if (state.start) { startMarker = setMarker("start", state.start); }
    if (state.end) { endMarker = setMarker("end", state.end); }
    updatePoints();
    drawRoutes();
  });

  document.getElementById("clear").addEventListener("click", function () {
    state.start = null;
    state.end = null;
    state.armed = "start";
    if (startMarker) { map.removeLayer(startMarker); startMarker = null; }
    if (endMarker) { map.removeLayer(endMarker); endMarker = null; }
    clearRoute();
    updatePoints();
    showRoute({ ok: false, reason: "Choose a travel mode, then click two points on the map." });
  });

  /* PowerBank stations from the project, so a route can start at one of them. */
  var stations = network.stations || [];
  var select = document.getElementById("station-select");
  stations.forEach(function (station) {
    var option = document.createElement("option");
    option.value = station.id;
    option.textContent = station.id + " - " + station.name;
    select.appendChild(option);
  });
  function stationPoint() {
    var id = select.value;
    for (var i = 0; i < stations.length; i += 1) {
      if (stations[i].id === id) { return [stations[i].lat, stations[i].lon]; }
    }
    return null;
  }
  document.getElementById("station-start").addEventListener("click", function () {
    var point = stationPoint();
    if (point) { setPoint("start", point); }
  });
  document.getElementById("station-end").addEventListener("click", function () {
    var point = stationPoint();
    if (point) { setPoint("end", point); }
  });

  /* #car/30.8141,28.9298/30.8339,28.9493 opens straight on a route. */
  function applyHash() {
    var hash = (window.location.hash || "").replace(/^#/, "");
    if (!hash) { return false; }
    var parts = hash.split("/");
    if (parts.length !== 3) { return false; }
    var mode = parts[0] === "foot" ? "foot" : "car";
    var parse = function (text) {
      var pair = text.split(",");
      if (pair.length !== 2) { return null; }
      var lat = parseFloat(pair[0]);
      var lon = parseFloat(pair[1]);
      if (isNaN(lat) || isNaN(lon)) { return null; }
      return [lat, lon];
    };
    var from = parse(parts[1]);
    var to = parse(parts[2]);
    if (!from || !to) { return false; }
    state.mode = mode;
    document.getElementById("mode-car").classList.toggle("is-on", mode === "car");
    document.getElementById("mode-foot").classList.toggle("is-on", mode === "foot");
    setPoint("start", from);
    setPoint("end", to);
    if (state.routes.length && state.routes[0].points.length) {
      var corners = [];
      for (var r = 0; r < state.routes.length; r += 1) {
        for (var p = 0; p < state.routes[r].points.length; p += 1) {
          corners.push(state.routes[r].points[p]);
        }
      }
      map.fitBounds(L.latLngBounds(corners), { padding: [60, 60] });
    }
    return true;
  }

  updatePoints();
  showRoute({ ok: false, reason: "Choose a travel mode, then click two points on the map." });
  if (!applyHash()) {
    map.setView(network.center, 13);
  }
  }

  /* The street data ships gzip-compressed and base64 encoded, so the file in
     the repository stays small. */
  function unpack(packed) {
    var binary = atob(packed);
    var bytes = new Uint8Array(binary.length);
    for (var i = 0; i < binary.length; i += 1) {
      bytes[i] = binary.charCodeAt(i);
    }
    var stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    return new Response(stream).text().then(function (text) {
      return JSON.parse(text);
    });
  }

  if (window.ALAMEIN_NETWORK) {
    start(window.ALAMEIN_NETWORK);
  } else if (window.ALAMEIN_NETWORK_PACKED && typeof DecompressionStream !== "undefined") {
    unpack(window.ALAMEIN_NETWORK_PACKED).then(start).catch(function () {
      fail("The street data could not be unpacked in this browser.");
    });
  } else {
    fail("The street data (network.js) did not load, so there is nothing to draw yet.");
  }
})();
