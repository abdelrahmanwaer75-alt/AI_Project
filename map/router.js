/* Street routing for the Alamein map.
 *
 * Plain JavaScript, no libraries. It builds a graph from the OpenStreetMap
 * street data (window.ALAMEIN_NETWORK) once per travel mode and finds the
 * shortest path between two points the user clicked on the map.
 *
 * A car and a pedestrian do not see the same streets: motorways and their links
 * are car only, footways, steps and paths are walking only, and one-way streets
 * are one-way for the car but two-way for a walker. That is why the same two
 * points can give two different routes.
 */
(function (root) {
  "use strict";

  var EARTH_RADIUS = 6371008.8;

  function radians(degrees) {
    return degrees * Math.PI / 180;
  }

  /* Great-circle distance in metres between two [lat, lon] points. */
  function distance(a, b) {
    var lat1 = radians(a[0]);
    var lat2 = radians(b[0]);
    var dLat = lat2 - lat1;
    var dLon = radians(b[1] - a[1]);
    var h = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 2 * EARTH_RADIUS * Math.asin(Math.sqrt(h));
  }

  /* Metres per degree of longitude at this latitude. */
  function metresPerLon(lat) {
    return Math.max(1e-6, 111320 * Math.cos(radians(lat)));
  }

  function metresPerLat() {
    return 110540;
  }

  /* Closest point on the segment a-b to p, in a local flat projection. */
  function projectOnSegment(p, a, b) {
    var scaleLon = metresPerLon(p[0]);
    var scaleLat = metresPerLat();
    var ax = (a[1] - p[1]) * scaleLon;
    var ay = (a[0] - p[0]) * scaleLat;
    var bx = (b[1] - p[1]) * scaleLon;
    var by = (b[0] - p[0]) * scaleLat;
    var dx = bx - ax;
    var dy = by - ay;
    var lengthSquared = dx * dx + dy * dy;
    var t = 0;
    if (lengthSquared > 0) {
      t = -(ax * dx + ay * dy) / lengthSquared;
      if (t < 0) { t = 0; }
      if (t > 1) { t = 1; }
    }
    var lat = a[0] + (b[0] - a[0]) * t;
    var lon = a[1] + (b[1] - a[1]) * t;
    var offset = Math.sqrt(Math.pow((lon - p[1]) * scaleLon, 2) +
      Math.pow((lat - p[0]) * scaleLat, 2));
    return { t: t, lat: lat, lon: lon, distance: offset };
  }

  /* A small binary heap keyed by cost. */
  function Heap() {
    this.costs = [];
    this.items = [];
  }

  Heap.prototype.push = function (cost, item) {
    var costs = this.costs;
    var items = this.items;
    var index = costs.length;
    costs.push(cost);
    items.push(item);
    while (index > 0) {
      var parent = (index - 1) >> 1;
      if (costs[parent] <= costs[index]) { break; }
      var swapCost = costs[parent];
      costs[parent] = costs[index];
      costs[index] = swapCost;
      var swapItem = items[parent];
      items[parent] = items[index];
      items[index] = swapItem;
      index = parent;
    }
  };

  Heap.prototype.pop = function () {
    var costs = this.costs;
    var items = this.items;
    var top = items[0];
    var lastCost = costs.pop();
    var lastItem = items.pop();
    if (costs.length > 0) {
      costs[0] = lastCost;
      items[0] = lastItem;
      var index = 0;
      var size = costs.length;
      for (;;) {
        var left = index * 2 + 1;
        var right = left + 1;
        var smallest = index;
        if (left < size && costs[left] < costs[smallest]) { smallest = left; }
        if (right < size && costs[right] < costs[smallest]) { smallest = right; }
        if (smallest === index) { break; }
        var swapCost = costs[index];
        costs[index] = costs[smallest];
        costs[smallest] = swapCost;
        var swapItem = items[index];
        items[index] = items[smallest];
        items[smallest] = swapItem;
        index = smallest;
      }
    }
    return top;
  };

  Heap.prototype.size = function () {
    return this.items.length;
  };

  function create(network) {
    var nodes = network.nodes;
    var ways = network.ways;
    var count = nodes.length;
    var graphs = {};

    function addEdge(adjacency, from, to, weight, wayIndex) {
      var list = adjacency[from];
      if (!list) {
        list = [];
        adjacency[from] = list;
      }
      list.push(to, weight, wayIndex);
    }

    /* Adjacency for one mode, built once and kept. */
    function graph(mode) {
      if (graphs[mode]) { return graphs[mode]; }
      var key = mode === "car" ? "c" : "f";
      var adjacency = new Array(count);
      var segments = 0;
      for (var w = 0; w < ways.length; w += 1) {
        var way = ways[w];
        if (!way[key]) { continue; }
        var sequence = way.n;
        for (var i = 0; i + 1 < sequence.length; i += 1) {
          var a = sequence[i];
          var b = sequence[i + 1];
          if (a === b) { continue; }
          var weight = distance(nodes[a], nodes[b]);
          if (way.o !== -1) {
            addEdge(adjacency, a, b, weight, w);
            segments += 1;
          }
          if (way.o !== 1) {
            addEdge(adjacency, b, a, weight, w);
            segments += 1;
          }
        }
      }
      graphs[mode] = { adjacency: adjacency, segments: segments };
      return graphs[mode];
    }

    /* Nearest drivable/walkable point to a clicked location. */
    function snap(mode, point, maxDistance) {
      var key = mode === "car" ? "c" : "f";
      var limit = maxDistance || 2000;
      var best = null;
      for (var w = 0; w < ways.length; w += 1) {
        var way = ways[w];
        if (!way[key]) { continue; }
        var sequence = way.n;
        for (var i = 0; i + 1 < sequence.length; i += 1) {
          var a = sequence[i];
          var b = sequence[i + 1];
          if (a === b) { continue; }
          var result = projectOnSegment(point, nodes[a], nodes[b]);
          if (result.distance < limit && (!best || result.distance < best.distance)) {
            best = {
              distance: result.distance,
              lat: result.lat,
              lon: result.lon,
              t: result.t,
              way: w,
              a: a,
              b: b,
              oneway: way.o
            };
          }
        }
      }
      if (!best) { return null; }
      best.point = [best.lat, best.lon];
      return best;
    }

    function shortestPath(adjacency, startPoint, startNodes, endSnap) {
      var dist = new Float64Array(count);
      var prev = new Int32Array(count);
      var prevWay = new Int32Array(count);
      var done = new Uint8Array(count);
      for (var i = 0; i < count; i += 1) {
        dist[i] = Infinity;
        prev[i] = -1;
        prevWay[i] = -1;
      }
      var heap = new Heap();
      for (var s = 0; s < startNodes.length; s += 1) {
        var node = startNodes[s].node;
        var cost = startNodes[s].cost;
        if (cost < dist[node]) {
          dist[node] = cost;
          prev[node] = -2; /* -2: reached straight from the clicked start */
          heap.push(cost, node);
        }
      }
      var targets = [];
      if (endSnap.oneway >= 0) { targets.push({ node: endSnap.a, cost: distance(nodes[endSnap.a], endSnap.point) }); }
      if (endSnap.oneway <= 0) { targets.push({ node: endSnap.b, cost: distance(nodes[endSnap.b], endSnap.point) }); }

      var bestCost = Infinity;
      var bestNode = -1;
      var bestLink = 0;
      var targetCost = {};
      for (var t = 0; t < targets.length; t += 1) {
        targetCost[targets[t].node] = targets[t].cost;
      }

      while (heap.size() > 0) {
        var current = heap.pop();
        if (done[current]) { continue; }
        done[current] = 1;
        var currentCost = dist[current];
        if (currentCost >= bestCost) { break; }
        if (targetCost[current] !== undefined) {
          var total = currentCost + targetCost[current];
          if (total < bestCost) {
            bestCost = total;
            bestNode = current;
            bestLink = targetCost[current];
          }
        }
        var list = adjacency[current];
        if (!list) { continue; }
        for (var e = 0; e < list.length; e += 3) {
          var next = list[e];
          if (done[next]) { continue; }
          var candidate = currentCost + list[e + 1];
          if (candidate < dist[next]) {
            dist[next] = candidate;
            prev[next] = current;
            prevWay[next] = list[e + 2];
            heap.push(candidate, next);
          }
        }
      }
      if (bestNode < 0) { return null; }
      var chain = [];
      var walker = bestNode;
      while (walker >= 0) {
        chain.push(walker);
        if (prev[walker] === -2) { break; }
        walker = prev[walker];
      }
      chain.reverse();
      var usedWays = [];
      var cursor = bestNode;
      while (cursor >= 0 && prevWay[cursor] >= 0) {
        usedWays.push(prevWay[cursor]);
        if (prev[cursor] === -2) { break; }
        cursor = prev[cursor];
      }
      usedWays.reverse();
      return { cost: bestCost, chain: chain, ways: usedWays, linkCost: bestLink };
    }

    /* Shortest route for one mode between two [lat, lon] points. */
    function route(mode, from, to) {
      var startSnap = snap(mode, from);
      var endSnap = snap(mode, to);
      if (!startSnap) {
        return { ok: false, reason: "The start point is not near a street for this mode." };
      }
      if (!endSnap) {
        return { ok: false, reason: "The end point is not near a street for this mode." };
      }
      var startNodes = [];
      if (startSnap.oneway >= 0) {
        startNodes.push({ node: startSnap.b, cost: distance(startSnap.point, nodes[startSnap.b]) });
      }
      if (startSnap.oneway <= 0) {
        startNodes.push({ node: startSnap.a, cost: distance(startSnap.point, nodes[startSnap.a]) });
      }

      var direct = null;
      if (startSnap.way === endSnap.way) {
        var sameSegment = startSnap.a === endSnap.a && startSnap.b === endSnap.b;
        if (sameSegment) {
          var forward = endSnap.t >= startSnap.t;
          var allowed = (forward && startSnap.oneway >= 0) || (!forward && startSnap.oneway <= 0);
          if (allowed) {
            direct = {
              ok: true,
              distance: distance(startSnap.point, endSnap.point),
              points: [startSnap.point, endSnap.point],
              ways: [startSnap.way],
              start: startSnap.point,
              end: endSnap.point,
              snapDistance: { start: startSnap.distance, end: endSnap.distance }
            };
          }
        }
      }

      var found = shortestPath(graph(mode).adjacency, startSnap.point, startNodes, endSnap);
      if (!found && !direct) {
        return {
          ok: false,
          reason: mode === "car"
            ? "No car route between these points: the street network does not connect them."
            : "No walking route between these points: the street network does not connect them."
        };
      }
      if (direct && (!found || direct.distance <= found.cost)) {
        return direct;
      }

      var points = [startSnap.point];
      for (var i = 0; i < found.chain.length; i += 1) {
        points.push(nodes[found.chain[i]]);
      }
      points.push(endSnap.point);

      var names = [];
      var bridges = 0;
      var onBridge = false;
      var seen = {};
      for (var w = 0; w < found.ways.length; w += 1) {
        var way = ways[found.ways[w]];
        /* A bridge is a run of bridge segments, not one per segment: a long
           flyover is one bridge however many segments it is drawn with. */
        if (way.b && !onBridge) { bridges += 1; }
        onBridge = !!way.b;
        var label = way.nm || "";
        if (label && !seen[label]) {
          seen[label] = true;
          names.push(label);
        }
      }
      var kinds = {};
      for (var k = 0; k < found.ways.length; k += 1) {
        var kind = ways[found.ways[k]].k;
        kinds[kind] = (kinds[kind] || 0) + 1;
      }

      return {
        ok: true,
        distance: found.cost,
        points: points,
        ways: found.ways,
        names: names,
        bridges: bridges,
        kinds: kinds,
        start: startSnap.point,
        end: endSnap.point,
        snapDistance: { start: startSnap.distance, end: endSnap.distance }
      };
    }

    return {
      route: route,
      snap: snap,
      graph: graph,
      nodes: nodes,
      ways: ways
    };
  }

  root.AlameinRouter = { create: create, distance: distance };
})(typeof window !== "undefined" ? window : globalThis);
