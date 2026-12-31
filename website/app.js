"use strict";

const routeColors = {
  "301": "#166f86",
  "302": "#80529d",
  "303": "#b34250",
  "304": "#1a7554",
  "304A": "#805327",
  "305": "#b14c22",
  "305A": "#9c3d76",
  "306": "#3e5eab",
  "310": "#117779",
  "313": "#536927",
};

const byId = (id) => document.getElementById(id);
const collator = new Intl.Collator("en-IE", { numeric: true, sensitivity: "base" });
const ui = {
  title: byId("map-title"),
  count: byId("map-count"),
  notice: byId("map-notice"),
  zoomIn: byId("zoom-in"),
  zoomOut: byId("zoom-out"),
  fit: byId("fit-map"),
  routes: byId("routes-view"),
  stops: byId("stops-view"),
  search: byId("stop-search"),
  searchPanel: byId("search-panel"),
  clear: byId("clear-route"),
  list: byId("results"),
  listTitle: byId("list-title"),
  message: byId("list-message"),
};

function element(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value !== undefined) node.textContent = value;
  return node;
}

function routeColor(route) {
  return routeColors[route.label] || "#455d54";
}

function routeChip(route) {
  const chip = element("span", "route-chip", route.label);
  chip.style.setProperty("--route-color", routeColor(route));
  return chip;
}

function normalize(text) {
  return text.toLowerCase().normalize("NFD").replace(/\p{Diacritic}/gu, "");
}

function makePopup(stop, routes) {
  const content = element("div", "popup");
  const heading = element("h3", "popup-name", stop.name);
  const reference = element("div", "popup-id", `Stop ${stop.code || stop.id}`);
  const services = element("ul", "popup-routes");
  services.setAttribute("aria-label", "Serving city routes");
  for (const [id, pickup] of Object.entries(stop.pickup_by_route)) {
    const row = element("li");
    row.append(
      routeChip(routes.get(id)),
      element("span", pickup ? undefined : "popup-warning", pickup ? "Boarding available" : "Drop-off only"),
    );
    services.append(row);
  }
  content.append(heading, reference, services);
  return content;
}

function indicateDate(snapshot) {
  const { start, end_inclusive: end } = snapshot.service_window;
  const formatter = new Intl.DateTimeFormat("en-IE", {
    day: "numeric", month: "short", year: "numeric", timeZone: "UTC",
  });
  const date = byId("service-date");
  date.dateTime = start;
  date.textContent = formatter.formatRange(new Date(start), new Date(end));
  if (/^\d{8}$/.test(snapshot.feed_start_date)) {
    const feedDate = snapshot.feed_start_date.replace(/^(\d{4})(\d{2})(\d{2})$/, "$1-$2-$3");
    const sourceDate = byId("feed-date");
    sourceDate.textContent = `Feed dated ${formatter.format(new Date(feedDate))}`;
    sourceDate.hidden = false;
  }
  byId("snapshot").hidden = false;
}

function addWalkingAccess(map, snapshot) {
  const button = byId("walking-toggle");
  const key = byId("walking-key");
  const status = byId("walking-status");
  const pane = map.createPane("walking");
  pane.style.zIndex = "300";
  pane.style.pointerEvents = "none";
  let layer;

  function show(visible) {
    button.setAttribute("aria-pressed", visible);
    key.hidden = !visible;
    byId("map").classList.toggle("show-walking", visible);
    if (visible) layer.addTo(map);
    else layer.remove();
  }

  async function toggle() {
    if (layer) {
      show(!map.hasLayer(layer));
      return;
    }
    button.disabled = true;
    status.textContent = "Loading walking estimates…";
    status.hidden = false;
    try {
      const response = await fetch("data/accessibility.json");
      if (!response.ok) throw new Error(`Walking data HTTP ${response.status}`);
      const grid = await response.json();
      const bounds = grid.web_overlay.bounds_latlon;
      const colors = grid.web_overlay.colors_by_code;
      const bands = grid.band_upper_minutes;
      if (grid.provenance.gtfs.sha256 !== snapshot.archive.sha256 ||
          grid.provenance.gtfs.service_window.start !== snapshot.service_window.start ||
          grid.provenance.gtfs.service_window.end_inclusive !== snapshot.service_window.end_inclusive ||
          colors.length !== bands.length + 2 || !L.latLngBounds(bounds).isValid()) {
        throw new Error("Walking data and transit map are out of sync");
      }
      const image = new Image();
      image.src = "data/walking.png";
      await image.decode();
      image.alt = "";
      const labels = bands.map((upper, index) => `${bands[index - 1] ?? 0}–${upper} min`);
      labels.push(`Over ${bands.at(-1)} min`, "No estimate");
      const codes = [...bands.keys()].map((index) => index + 1).concat(bands.length + 1, 0);
      byId("walking-bands").replaceChildren(...labels.map((label, index) => {
        const row = element("li");
        const swatch = element("i", "walking-swatch");
        swatch.style.backgroundColor = colors[codes[index]];
        swatch.style.opacity = codes[index] ? ".72" : ".45";
        row.append(swatch, label);
        return row;
      }));
      const formatter = new Intl.DateTimeFormat("en-IE", {
        day: "numeric", month: "short", year: "numeric", timeZone: "UTC",
      });
      const mappedAt = grid.provenance.osm.osm_timestamp;
      byId("walking-date").textContent = mappedAt ? `Paths mapped ${formatter.format(new Date(mappedAt))}` : "OSM pedestrian data";
      layer = L.imageOverlay(image, bounds, { pane: "walking", opacity: .52 });
      show(true);
      status.hidden = true;
    } catch (error) {
      console.error(error);
      status.textContent = "Walking estimates unavailable. Tap to retry.";
    } finally {
      button.disabled = false;
    }
  }

  button.disabled = false;
  button.addEventListener("click", toggle);
  if (new URLSearchParams(location.search).get("walking") === "1") toggle();
}

function addMapDisplayControls(map) {
  const region = byId("map-region");
  const key = byId("map-key");
  const keyButton = byId("key-toggle");
  const expand = byId("expand-map");
  const surrounding = document.querySelectorAll(".masthead, .sidebar");
  let previousScroll = 0;

  keyButton.addEventListener("click", () => {
    key.hidden = !key.hidden;
    keyButton.setAttribute("aria-expanded", !key.hidden);
  });

  function setExpanded(expanded) {
    if (expanded) previousScroll = window.scrollY;
    region.classList.toggle("map-expanded", expanded);
    document.body.classList.toggle("map-is-expanded", expanded);
    for (const section of surrounding) section.inert = expanded;
    expand.textContent = expanded ? "Done" : "Expand";
    expand.setAttribute("aria-label", expanded ? "Close expanded map" : "Expand map");
    if (!expanded) window.scrollTo(0, previousScroll);
  }

  expand.disabled = false;
  expand.addEventListener("click", () => setExpanded(!region.classList.contains("map-expanded")));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && region.classList.contains("map-expanded")) {
      setExpanded(false);
      expand.focus({ preventScroll: true });
    }
  });

  const resize = new ResizeObserver(() => map.invalidateSize({ debounceMoveend: true }));
  resize.observe(map.getContainer());
}

function initialise(network) {
  const routes = new Map(network.routes.map((route) => [route.id, route]));
  const lines = new Map(network.lines.features.map((line) => [line.properties.route_id, line]));
  const stops = network.stops.features.sort((a, b) =>
    collator.compare(a.properties.name, b.properties.name) ||
    collator.compare(a.properties.id, b.properties.id),
  );
  const byRoute = new Map(network.routes.map((route) => [route.id, []]));
  for (const stop of stops) {
    for (const id of Object.keys(stop.properties.pickup_by_route)) {
      byRoute.get(id).push(stop);
    }
  }

  let selectedRoute = null;
  let activeView = "routes";
  let visibleBounds;
  let markers = new Map();
  const map = L.map("map", {
    zoomControl: false,
    minZoom: 10,
    maxZoom: 19,
    zoomSnap: 0.25,
    scrollWheelZoom: false,
  });
  map.attributionControl.setPrefix(false);
  const lineLayer = L.featureGroup().addTo(map);
  const stopLayer = L.featureGroup().addTo(map);
  const stopPane = map.createPane("stops");
  stopPane.style.zIndex = "420";
  const renderer = L.canvas({ pane: "stops", tolerance: 4 });

  const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
    maxNativeZoom: 19,
    keepBuffer: 1,
  });
  let tileFailures = 0;
  let tileSuccesses = 0;
  tiles.on("loading", () => { tileFailures = 0; tileSuccesses = 0; });
  tiles.on("tileerror", () => { tileFailures++; });
  tiles.on("tileload", () => { tileSuccesses++; });
  tiles.on("load", () => {
    if (tileSuccesses > 0) ui.notice.hidden = true;
    if (tileFailures > 0 && tileSuccesses === 0) {
      ui.notice.textContent = "Street map tiles are unavailable. Routes and stops are still visible.";
      ui.notice.hidden = false;
    }
  });
  tiles.addTo(map);
  map.on("focus", () => map.scrollWheelZoom.enable());
  map.on("blur", () => map.scrollWheelZoom.disable());

  function fit() {
    if (!visibleBounds.isValid()) return;
    const narrow = map.getSize().x <= 720;
    map.fitBounds(visibleBounds, {
      paddingTopLeft: narrow ? [18, 20] : [32, 30],
      paddingBottomRight: narrow ? [24, 28] : [48, 36],
      maxZoom: 16,
      animate: false,
    });
  }

  function visibleStops() {
    return selectedRoute ? byRoute.get(selectedRoute) : stops;
  }

  function allowsPickup(stop) {
    return selectedRoute
      ? stop.pickup_by_route[selectedRoute]
      : Object.values(stop.pickup_by_route).some(Boolean);
  }

  function markerRadius() {
    return map.getZoom() < 13 ? 3.2 : map.getZoom() < 15 ? 4.1 : 5;
  }

  function renderMap() {
    map.closePopup();
    lineLayer.clearLayers();
    stopLayer.clearLayers();
    markers = new Map();
    const displayedRoutes = selectedRoute ? [routes.get(selectedRoute)] : network.routes;
    const features = displayedRoutes.map((route) => lines.get(route.id)).filter(Boolean);
    L.geoJSON(features, {
      interactive: false,
      style: { color: "#fff", opacity: .84, weight: selectedRoute ? 8 : 6 },
    }).addTo(lineLayer);
    L.geoJSON(features, {
      interactive: false,
      style: (line) => ({
        color: routeColor(routes.get(line.properties.route_id)),
        opacity: .92,
        weight: selectedRoute ? 4.5 : 3.3,
      }),
    }).addTo(lineLayer);

    const displayedStops = visibleStops();
    for (const feature of displayedStops) {
      const stop = feature.properties;
      const [lon, lat] = feature.geometry.coordinates;
      const pickup = allowsPickup(stop);
      const marker = L.circleMarker([lat, lon], {
        renderer, radius: markerRadius(), weight: 1.6,
        color: pickup ? "#214438" : "#9c4a26", fillColor: "#fff",
        fillOpacity: 1, dashArray: pickup ? null : "2 2",
      });
      marker.bindPopup(() => makePopup(stop, routes), { maxWidth: 250 });
      marker.addTo(stopLayer);
      markers.set(stop.id, marker);
    }
    visibleBounds = L.latLngBounds([]);
    visibleBounds.extend(lineLayer.getBounds());
    visibleBounds.extend(stopLayer.getBounds());

    const pickupCount = displayedStops.filter((feature) => allowsPickup(feature.properties)).length;
    ui.title.textContent = selectedRoute ? `Route ${routes.get(selectedRoute).label}` : "Limerick city network";
    ui.count.textContent = selectedRoute
      ? `${displayedStops.length} stops · ${pickupCount} with boarding`
      : `${displayedRoutes.length} routes · ${displayedStops.length} stops`;
    fit();
  }

  function renderResults() {
    const routesView = activeView === "routes";
    const route = selectedRoute ? routes.get(selectedRoute) : null;
    ui.routes.setAttribute("aria-pressed", routesView);
    ui.stops.setAttribute("aria-pressed", !routesView);
    ui.searchPanel.hidden = routesView;
    ui.clear.hidden = !selectedRoute;
    ui.listTitle.textContent = routesView ? "City routes" : route ? `Stops on route ${route.label}` : "City stops";
    const headsigns = byId("route-headsigns");
    headsigns.hidden = !route?.headsigns.length;
    headsigns.textContent = route?.headsigns.length ? `Bus displays · ${route.headsigns.join(" · ")}` : "";
    ui.list.setAttribute("aria-label", ui.listTitle.textContent);
    ui.list.replaceChildren();
    ui.message.hidden = true;

    if (routesView) {
      for (const item of network.routes) {
        const row = element("li");
        const button = element("button", "result");
        button.type = "button";
        button.setAttribute("aria-pressed", item.id === selectedRoute);
        button.append(
          routeChip(item),
          element("span", "result-name", item.name.replaceAll(" - ", " – ")),
          element("span", "result-count", byRoute.get(item.id).length),
        );
        button.lastChild.setAttribute("aria-label", `${byRoute.get(item.id).length} stops`);
        button.addEventListener("click", () => {
          selectRoute(selectedRoute === item.id ? null : item.id);
          ui.list.children[network.routes.indexOf(item)].firstChild.focus();
        });
        row.append(button);
        ui.list.append(row);
      }
      return;
    }

    const query = normalize(ui.search.value.trim());
    const results = visibleStops().filter(({ properties: stop }) =>
      normalize(`${stop.name} ${stop.code} ${stop.id}`).includes(query),
    );
    ui.listTitle.textContent += ` · ${results.length}`;
    for (const { properties: stop } of results) {
      const row = element("li");
      const button = element("button", "result stop-result");
      button.type = "button";
      const title = element("span", "result-name", stop.name);
      const labels = Object.keys(stop.pickup_by_route).map((id) => routes.get(id).label).join(", ");
      title.append(element("small", undefined, `${stop.code || stop.id} · Routes ${labels}`));
      const symbol = element("span", "stop-symbol");
      symbol.setAttribute("aria-hidden", "true");
      symbol.append(element("i", allowsPickup(stop) ? "legend-stop" : "legend-stop legend-dropoff"));
      button.append(symbol, title);
      button.addEventListener("click", () => {
        const marker = markers.get(stop.id);
        map.setView(marker.getLatLng(), Math.max(map.getZoom(), 16), { animate: false });
        marker.openPopup();
        if (window.matchMedia("(max-width: 720px)").matches) {
          byId("map").scrollIntoView({ block: "start" });
        }
      });
      row.append(button);
      ui.list.append(row);
    }
    if (results.length === 0) {
      ui.message.textContent = "No matching stops in the current selection.";
      ui.message.hidden = false;
    }
  }

  function selectRoute(id) {
    selectedRoute = id;
    renderMap();
    renderResults();
  }

  function updateZoom() {
    ui.zoomIn.disabled = map.getZoom() >= map.getMaxZoom();
    ui.zoomOut.disabled = map.getZoom() <= map.getMinZoom();
    for (const marker of markers.values()) marker.setRadius(markerRadius());
  }

  ui.zoomIn.addEventListener("click", () => map.zoomIn());
  ui.zoomOut.addEventListener("click", () => map.zoomOut());
  ui.fit.addEventListener("click", fit);
  map.on("zoomend", updateZoom);
  ui.fit.disabled = false;
  ui.routes.disabled = false;
  ui.stops.disabled = false;
  ui.routes.addEventListener("click", () => { activeView = "routes"; renderResults(); });
  ui.stops.addEventListener("click", () => { activeView = "stops"; renderResults(); });
  ui.search.addEventListener("input", renderResults);
  ui.clear.addEventListener("click", () => {
    selectRoute(null);
    (activeView === "routes" ? ui.routes : ui.search).focus();
  });
  byId("route-total").textContent = network.routes.length;
  byId("stop-total").textContent = stops.length;
  indicateDate(network.snapshot);

  renderMap();
  renderResults();
  updateZoom();
  addMapDisplayControls(map);
  addWalkingAccess(map, network.snapshot);
}

async function start() {
  try {
    const response = await fetch("data/network.json");
    if (!response.ok) throw new Error(`Map data HTTP ${response.status}`);
    initialise(await response.json());
  } catch (error) {
    console.error(error);
    ui.count.textContent = "Map data is unavailable";
    ui.message.textContent = "The routes and stops could not be loaded. Reload the page to try again.";
    ui.message.hidden = false;
  }
}

start();
