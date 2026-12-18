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
    route: null
  };

  var routeLayer = L.layerGroup().addTo(map);
  var startMarker = null;
  var endMarker = null;

  var COLORS = { car: "#1c6fd0", foot: "#158a5b" };
  var SPEEDS = { car: 40, foot: 4.8 }; /* km/h, rough city speeds */

  function formatDistance(metres) {
    if (metres < 950) { return Math.round(metres / 10) * 10 + " m"; }
    return (metres / 1000).toFixed(metres < 10000 ? 1 : 0) + " km";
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
    state.route = null;
  }

  function showRoute(result) {
    var box = document.getElementById("result");
    var distanceEl = document.getElementById("distance");
    var durationEl = document.getElementById("duration");
    var statusEl = document.getElementById("status");
    var detailsEl = document.getElementById("details");

    if (!result.ok) {
      box.setAttribute("data-state", "error");
      distanceEl.textContent = "No route";
      durationEl.textContent = "";
      statusEl.textContent = result.reason || "No route found.";
      detailsEl.innerHTML = "";
      return;
    }

    box.setAttribute("data-state", "route");
    box.setAttribute("data-distance", String(Math.round(result.distance)));
    box.setAttribute("data-points", String(result.points.length));
    box.setAttribute("data-mode", state.mode);

    var seconds = result.distance / 1000 / SPEEDS[state.mode] * 3600;
    distanceEl.textContent = formatDistance(result.distance);
    durationEl.textContent = formatDuration(seconds);
    statusEl.textContent = state.mode === "car"
      ? "Driving route on the car network."
      : "Walking route on the foot network.";

    var rows = [];
    var names = result.names && result.names.length
      ? result.names.join(" &rarr; ")
      : describeKinds(result.kinds);
    rows.push('<div class="row"><span class="label">Streets</span>' +
      '<span class="streets">' + names + "</span></div>");
    rows.push('<div class="row"><span class="label">Bridges</span><span>' +
      (result.bridges ? result.bridges + (result.bridges === 1 ? " bridge" : " bridges") + " crossed" : "none on this route") +
      "</span></div>");
    rows.push('<div class="row"><span class="label">Points</span><span>' +
      formatPoint(result.start) + " to " + formatPoint(result.end) + "</span></div>");
    detailsEl.innerHTML = rows.join("");
  }

  function drawRoute() {
    clearRoute();
    if (!state.start || !state.end) {
      showRoute({ ok: false, reason: "Set both a start and an end point on the map." });
      return;
    }
    var result = router.route(state.mode, state.start, state.end);
    state.route = result;
    if (!result.ok) {
      showRoute(result);
      return;
    }
    var line = L.polyline(result.points, {
      color: COLORS[state.mode],
      weight: state.mode === "car" ? 5 : 4,
      opacity: 0.92,
      dashArray: state.mode === "foot" ? "7 6" : null,
      lineJoin: "round"
    }).addTo(routeLayer);
    line.bringToFront();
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
    drawRoute();
  }

  function setMode(mode) {
    state.mode = mode;
    document.getElementById("mode-car").classList.toggle("is-on", mode === "car");
    document.getElementById("mode-foot").classList.toggle("is-on", mode === "foot");
    document.getElementById("mode-car").setAttribute("aria-pressed", mode === "car" ? "true" : "false");
    document.getElementById("mode-foot").setAttribute("aria-pressed", mode === "foot" ? "true" : "false");
    drawRoute();
  }

  map.on("click", function (event) {
    var point = [event.latlng.lat, event.latlng.lng];
    if (state.armed === "start" || !state.start) {
      setPoint("start", point);
      state.armed = "end";
      if (state.end) { drawRoute(); }
    } else {
      setPoint("end", point);
    }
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
    drawRoute();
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
    if (state.route && state.route.ok && state.route.points.length) {
      map.fitBounds(L.latLngBounds(state.route.points.map(function (point) {
        return [point[0], point[1]];
      })), { padding: [60, 60] });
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
