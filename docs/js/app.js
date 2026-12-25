/* ppIRIS project page: interactive layer. Vanilla JS, no dependencies. */
(function () {
  "use strict";
  var D = window.PPIRIS;
  var NS = "http://www.w3.org/2000/svg";
  var $ = function (id) { return document.getElementById(id); };

  // ── helpers ────────────────────────────────────────────────────────
  function cv(n) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); }
  function S(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function T(parent, x, y, str, attrs) {
    var t = S("text", Object.assign({ x: x, y: y }, attrs || {}), parent);
    t.textContent = str;
    return t;
  }
  function lin(d0, d1, r0, r1) { return function (v) { return r0 + (v - d0) / (d1 - d0) * (r1 - r0); }; }
  function fmt(v, d) { return v.toFixed(d); }
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function frame(box, H, m) {
    box.innerHTML = "";
    var W = Math.max(280, box.clientWidth);
    var svg = S("svg", { width: W, height: H, viewBox: "0 0 " + W + " " + H, role: "img" }, box);
    var g = S("g", { transform: "translate(" + m.l + "," + m.t + ")" }, svg);
    return { svg: svg, g: g, W: W, H: H, iw: W - m.l - m.r, ih: H - m.t - m.b, m: m };
  }
  function yGrid(f, y, vals, dec, title) {
    vals.forEach(function (v) {
      S("line", { x1: 0, x2: f.iw, y1: y(v), y2: y(v), "class": "gridline" }, f.g);
      T(f.g, -8, y(v) + 4, fmt(v, dec), { "text-anchor": "end" });
    });
    if (title) T(f.g, 0, 0, title, {
      "class": "axis-title", "text-anchor": "middle",
      transform: "translate(" + (-f.m.l + 13) + "," + f.ih / 2 + ") rotate(-90)"
    });
  }
  function xGrid(f, x, vals, dec, title) {
    vals.forEach(function (v) {
      S("line", { x1: x(v), x2: x(v), y1: 0, y2: f.ih, "class": "gridline" }, f.g);
      T(f.g, x(v), f.ih + 17, fmt(v, dec), { "text-anchor": "middle" });
    });
    if (title) T(f.g, f.iw / 2, f.ih + 34, title, { "class": "axis-title", "text-anchor": "middle" });
  }
  function baseline(f, atX) {
    S("line", { x1: atX === undefined ? 0 : atX, x2: atX === undefined ? f.iw : atX,
      y1: atX === undefined ? f.ih : 0, y2: atX === undefined ? f.ih : f.ih, "class": "axisline" }, f.g);
  }
  function legend(box, items) {
    box.innerHTML = items.map(function (it) {
      return '<span><i style="background:' + it.c + '"></i>' + esc(it.t) + "</span>";
    }).join("");
  }

  // tooltip
  var tip = $("tip");
  function showTip(evt, html) {
    tip.innerHTML = html; tip.classList.add("on");
    var r = tip.getBoundingClientRect(), x = evt.clientX + 14, y = evt.clientY + 14;
    if (x + r.width > innerWidth - 8) x = evt.clientX - r.width - 14;
    if (y + r.height > innerHeight - 8) y = evt.clientY - r.height - 14;
    tip.style.left = Math.max(4, x) + "px";
    tip.style.top = Math.max(4, y) + "px";
  }
  function hideTip() { tip.classList.remove("on"); }
  function hoverable(el, html) {
    el.addEventListener("mousemove", function (e) { showTip(e, html); });
    el.addEventListener("mouseleave", hideTip);
  }

  function series() {
    return { ppiris: cv("--accent2"), b1: cv("--b1"), b2: cv("--b2"), b3: cv("--b3"), b4: cv("--b4"),
      coral: cv("--coral"), ink: cv("--ink"), outline: cv("--outline") };
  }

  // ── shared pieces for the charts ───────────────────────────────────
  function pathD(pts) {
    return pts.map(function (p, i) { return (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1); }).join("");
  }
  function ring() { var o = cv("--outline"); return o === "transparent" ? cv("--surface") : o; }
  // table twin of a chart: the same numbers, one click away
  function tview(id, head, rows) {
    var el = $(id); if (!el) return;
    var old = el.querySelector("details"), open = old && old.open;
    el.innerHTML = "<details class='tv'" + (open ? " open" : "") + "><summary>Show the numbers</summary>" +
      "<div class='tablebox'><table class='data'><thead><tr>" +
      head.map(function (h, i) { return "<th" + (i ? " class='r'" : "") + ">" + h + "</th>"; }).join("") +
      "</tr></thead><tbody>" +
      rows.map(function (r) {
        return "<tr style='cursor:default'>" + r.map(function (c, i) {
          return "<td" + (i ? " class='r'" : "") + ">" + c + "</td>";
        }).join("") + "</tr>";
      }).join("") + "</tbody></table></div></details>";
  }

  // ── line chart over an ordered set of groups, one series emphasised ─
  function lineChart(box, o) {
    var narrow = box.clientWidth < 400;
    var m = { l: 40, r: narrow ? 84 : 98, t: 34, b: 34 };
    var f = frame(box, o.height || 280, m);
    var y = lin(o.y0, o.y1, f.ih, 0);
    yGrid(f, y, o.ticks, 1);
    baseline(f);
    T(f.g, -m.l + 2, -18, o.title, { "class": "lab" });
    var G = o.groups.length, pad = narrow ? 22 : 30, step = (f.iw - 2 * pad) / (G - 1);
    var x = function (i) { return pad + i * step; };
    o.groups.forEach(function (gname, i) {
      var label = (o.short && step < 98) ? o.short[i] : gname;
      T(f.g, x(i), f.ih + 19, label, { "text-anchor": "middle", "font-style": "italic" });
    });
    var guide = S("line", { y1: 0, y2: f.ih, "class": "guide", visibility: "hidden" }, f.g);
    var order = o.series.slice().sort(function (a, b) { return (a.hi ? 1 : 0) - (b.hi ? 1 : 0); });
    order.forEach(function (s) {
      var pts = s.values.map(function (v, i) { return [x(i), y(v)]; });
      if (s.hi) S("path", { d: pathD(pts), fill: "none", stroke: cv("--outline"), "stroke-width": 5.5,
        "stroke-linejoin": "round", "stroke-linecap": "round" }, f.g);
      S("path", { d: pathD(pts), fill: "none", stroke: s.colour, "stroke-width": s.hi ? 3 : 2,
        "stroke-linejoin": "round", "stroke-linecap": "round" }, f.g);
      pts.forEach(function (p, i) {
        S("circle", { cx: p[0], cy: p[1], r: s.hi ? 5.5 : 4, fill: s.colour,
          stroke: s.hi ? ring() : cv("--surface"), "stroke-width": s.hi ? 1.25 : 2 }, f.g);
        if (s.hi) T(f.g, p[0], p[1] - 12, s.values[i].toFixed(3), { "class": "val halo", "text-anchor": "middle" });
      });
    });
    // names at the line ends, nudged apart where two ends are close
    var ends = o.series.map(function (s) { return { s: s, y: y(s.values[G - 1]) }; })
      .sort(function (a, b) { return a.y - b.y; });
    for (var k = 1; k < ends.length; k++) if (ends[k].y - ends[k - 1].y < 14) ends[k].y = ends[k - 1].y + 14;
    ends.forEach(function (e) {
      T(f.g, x(G - 1) + 12, e.y + 4, e.s.name, { "class": e.s.hi ? "lab" : "" });
    });
    // one hover band per group: every model's value for that species
    o.groups.forEach(function (gname, i) {
      var r = S("rect", { x: x(i) - step / 2, y: 0, width: step, height: f.ih, fill: "transparent" }, f.g);
      var html = "<b><i>" + esc(gname) + "</i></b>, " + esc(o.title) + "<br>" +
        o.series.slice().sort(function (a, b) { return b.values[i] - a.values[i]; }).map(function (s) {
          return (s.hi ? "<b>" : "") + esc(s.name) + " " + s.values[i].toFixed(3) + (s.hi ? "</b>" : "");
        }).join("<br>");
      r.addEventListener("mousemove", function (e) {
        guide.setAttribute("x1", x(i)); guide.setAttribute("x2", x(i));
        guide.setAttribute("visibility", "visible"); showTip(e, html);
      });
      r.addEventListener("mouseleave", function () { guide.setAttribute("visibility", "hidden"); hideTip(); });
    });
  }

  // ── value-in-cell heat table (the form of the paper's Figure 4D) ────
  function rgb(hex) {
    hex = hex.replace("#", "");
    if (hex.length === 3) hex = hex.replace(/(.)/g, "$1$1");
    return [0, 2, 4].map(function (i) { return parseInt(hex.substr(i, 2), 16); });
  }
  function lum(c) {
    var l = c.map(function (v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
    return 0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2];
  }
  function heatTable(el, o) {
    var hot = rgb(cv("--accent2")), cold = rgb(cv("--surface")), inkL = lum(rgb(cv("--ink")));
    var ext = o.cols.map(function (_, c) {
      var v = o.rows.map(function (r) { return r.vals[c]; });
      return [Math.min.apply(null, v), Math.max.apply(null, v)];
    });
    var h = "<table class='heat'><thead><tr><th></th>" +
      o.cols.map(function (c) { return "<th>" + esc(c) + "</th>"; }).join("") + "</tr></thead><tbody>";
    o.rows.forEach(function (r) {
      h += "<tr" + (r.hi ? " class='me'" : "") + "><th scope='row'>" + esc(r.name) + "</th>";
      r.vals.forEach(function (v, c) {
        var t = ext[c][1] > ext[c][0] ? (v - ext[c][0]) / (ext[c][1] - ext[c][0]) : 1;
        var txt = o.dec[c] ? v.toFixed(o.dec[c]) : String(v), pct = Math.round(8 + 84 * t);
        var cellL = lum(hot.map(function (hv, i) { return hv * pct / 100 + cold[i] * (1 - pct / 100); }));
        var withInk = (Math.max(cellL, inkL) + 0.05) / (Math.min(cellL, inkL) + 0.05), withDark = (cellL + 0.05) / 0.0537;
        h += "<td" + (t === 1 ? " class='best'" : "") + " data-tip='<b>" + esc(r.name) + "</b><br>" + esc(o.cols[c]) + " " + txt +
          "' style='background:color-mix(in srgb, var(--accent2) " + pct + "%, var(--surface));color:" +
          (withDark > withInk ? "#0c0c0d" : "var(--ink)") + "'>" + txt + "</td>";
      });
      h += "</tr>";
    });
    el.innerHTML = h + "</tbody></table>";
    el.querySelectorAll("td[data-tip]").forEach(function (td) { hoverable(td, td.getAttribute("data-tip")); });
  }

  // ── charts ─────────────────────────────────────────────────────────
  function drawSpecies() {
    var C = series(), d = D.species;
    var cols = { "PIPR": C.b1, "D-SCRIPT": C.b2, "Topsy-Turvy": C.b3, "TUnA": C.b4, "ppIRIS": C.ppiris };
    [["auroc", "AUROC", "chSpAuroc", 0.6, 1.0, [0.6, 0.7, 0.8, 0.9, 1.0]],
     ["aupr", "AUPR", "chSpAupr", 0.2, 1.0, [0.2, 0.4, 0.6, 0.8, 1.0]]].forEach(function (cfg) {
      lineChart($(cfg[2]), {
        title: cfg[1], groups: d.species, short: ["D. mel.", "C. ele.", "S. cer.", "E. coli"],
        y0: cfg[3], y1: cfg[4], ticks: cfg[5],
        series: d.models.map(function (mname) {
          return { name: mname, colour: cols[mname], values: d[cfg[0]][mname], hi: mname === "ppIRIS" };
        })
      });
    });
    var sh = ["D. mel.", "C. ele.", "S. cer.", "E. coli"];
    tview("tvSpecies", ["Model"].concat(sh.map(function (x) { return "<i>" + x + "</i> AUROC"; }),
      sh.map(function (x) { return "<i>" + x + "</i> AUPR"; })),
      d.models.slice().reverse().map(function (mname) {
        return [esc(mname)].concat(d.auroc[mname].map(function (v) { return v.toFixed(3); }),
          d.aupr[mname].map(function (v) { return v.toFixed(3); }));
      }));
  }

  function drawBernett() {
    var d = D.bernett;
    heatTable($("chBernett"), {
      cols: d.metrics, dec: [3, 3, 3, 3],
      rows: d.rows.slice().sort(function (a, b) { return b[1] - a[1]; }).map(function (r) {
        return { name: r[0], vals: r.slice(1), hi: r[0] === "ppIRIS" };
      })
    });
  }

  function drawCutoffs() {
    var d = D.cutoffs;
    heatTable($("chCutoffs"), {
      cols: d.cols, dec: [0, 3, 3, 3],
      rows: d.rows.map(function (r) { return { name: r[0], vals: r.slice(1) }; })
    });
  }

  // gap to ppIRIS for each larger single encoder: one lollipop per species and metric
  function drawBigEnc() {
    var C = series(), d = D.bigenc, box = $("chBigEnc");
    var narrow = box.clientWidth < 430;
    var m = { l: narrow ? 62 : 118, r: 20, t: 26, b: 44 };
    var encs = [["ESM-2 3B", C.b4], ["SaProt 1.3B_AF2", C.b2]];
    var metrics = [["auroc", "AUROC"], ["aupr", "AUPR"]];
    var G = d.species.length, rowH = 26, head = 24;
    var f = frame(box, metrics.length * (head + G * rowH) + m.t + m.b, m);
    var x = lin(-0.20, 0.02, 0, f.iw);
    var short = ["D. mel.", "C. ele.", "S. cer.", "E. coli"];
    [-0.20, -0.15, -0.10, -0.05, 0].forEach(function (v) {
      if (v) S("line", { x1: x(v), x2: x(v), y1: 0, y2: f.ih, "class": "gridline" }, f.g);
      T(f.g, x(v), f.ih + 17, v ? "−" + Math.abs(v).toFixed(2) : "0", { "text-anchor": "middle" });
    });
    T(f.g, f.iw / 2, f.ih + 36, "Difference from ppIRIS on the same split", { "class": "axis-title", "text-anchor": "middle" });
    S("line", { x1: x(0), x2: x(0), y1: -6, y2: f.ih, stroke: cv("--ink2"), "stroke-width": 1.5 }, f.g);
    T(f.g, x(0), -12, "ppIRIS", { "class": "lab", "text-anchor": "middle" });
    var worst = { dv: 0 };
    metrics.forEach(function (mt, mi) {
      var top = mi * (head + G * rowH);
      T(f.g, -m.l + 2, top + 15, mt[1], { "class": "lab" });
      d.species.forEach(function (sp, si) {
        var yc = top + head + si * rowH + rowH / 2;
        T(f.g, -10, yc + 4, narrow ? short[si] : sp, { "text-anchor": "end", "font-style": "italic" });
        encs.forEach(function (en, ei) {
          var v = d[mt[0]][en[0]][si], ref = d[mt[0]].ppIRIS[si], dv = v - ref, yy = yc + (ei ? 5 : -5);
          S("line", { x1: x(0), x2: x(dv), y1: yy, y2: yy, stroke: en[1], "stroke-width": 2 }, f.g);
          S("circle", { cx: x(dv), cy: yy, r: 4.5, fill: en[1], stroke: cv("--surface"), "stroke-width": 2 }, f.g);
          var hit = S("line", { x1: x(0), x2: x(dv) - 8, y1: yy, y2: yy, stroke: "transparent", "stroke-width": 11 }, f.g);
          hoverable(hit, "<b>" + esc(en[0]) + "</b><br><i>" + esc(sp) + "</i>, " + mt[1] + "<br>" +
            v.toFixed(3) + " against ppIRIS " + ref.toFixed(3) + " (−" + Math.abs(dv).toFixed(3) + ")");
          if (dv < worst.dv) worst = { dv: dv, x: x(dv), y: yy };
        });
      });
    });
    if (worst.dv < 0) T(f.g, worst.x + 10, worst.y - 9, "−" + Math.abs(worst.dv).toFixed(3), { "class": "val" });
    legend($("lgBigEnc"), encs.map(function (en) { return { t: en[0], c: en[1] }; }));
    tview("tvBigEnc", ["Model"].concat(short.map(function (x) { return "<i>" + x + "</i> AUROC"; }),
      short.map(function (x) { return "<i>" + x + "</i> AUPR"; })),
      ["ppIRIS", "ESM-2 3B", "SaProt 1.3B_AF2"].map(function (n) {
        return [esc(n)].concat(d.auroc[n].map(function (v) { return v.toFixed(3); }),
          d.aupr[n].map(function (v) { return v.toFixed(3); }));
      }));
  }

  // precision against recall, with iso-F1 contours; arrows run from 5:1 to 10:1 training
  function drawEmb() {
    var C = series(), d = D.embAblation, box = $("chEmb");
    var m = { l: 46, r: 18, t: 14, b: 44 };
    var f = frame(box, 300, m);
    var R0 = 0, R1 = 0.8, P0 = 0.3, P1 = 0.8;
    var x = lin(R0, R1, 0, f.iw), y = lin(P0, P1, f.ih, 0);
    var pi = d.cols.indexOf("Precision") + 2, ri = d.cols.indexOf("Recall") + 2;
    yGrid(f, y, [0.3, 0.4, 0.5, 0.6, 0.7, 0.8], 1, "Precision");
    xGrid(f, x, [0, 0.2, 0.4, 0.6, 0.8], 1, "Recall");
    baseline(f);
    [0.2, 0.4, 0.6].forEach(function (F) {
      // sampled along both axes so the steep end of the curve is not cut short
      var raw = [], pts;
      for (var r = F / 2 + 0.002; r <= R1 + 1e-9; r += 0.004) raw.push([r, F * r / (2 * r - F)]);
      for (var p = P1; p >= P0 - 1e-9 && p > F / 2 + 0.002; p -= 0.005) raw.push([F * p / (2 * p - F), p]);
      pts = raw.filter(function (q) { return q[0] <= R1 + 1e-9 && q[1] <= P1 + 1e-9 && q[1] >= P0 - 1e-9; })
        .sort(function (a, b) { return a[0] - b[0]; })
        .map(function (q) { return [x(q[0]), y(q[1])]; });
      if (pts.length < 2) return;
      S("path", { d: pathD(pts), fill: "none", "class": "iso" }, f.g);
      var last = pts[pts.length - 1], atRight = last[0] > f.iw - 6;
      T(f.g, atRight ? last[0] - 4 : last[0] + 5, last[1] - 6, "F1 " + F.toFixed(1),
        { "text-anchor": atRight ? "end" : "start", "class": "isolab" });
    });
    var sets = [["ProstT5 3Di", C.b2, 10, 4, "start"], ["ESM-C", C.b4, 0, -12, "middle"], ["Combined", C.ppiris, 0, 22, "middle"]];
    sets.forEach(function (st) {
      var a = d.rows.find(function (r) { return r[0] === st[0] && r[1] === "5:1"; });
      var b = d.rows.find(function (r) { return r[0] === st[0] && r[1] === "10:1"; });
      var ax = x(a[ri]), ay = y(a[pi]), bx = x(b[ri]), by = y(b[pi]);
      var len = Math.sqrt((bx - ax) * (bx - ax) + (by - ay) * (by - ay)), ux = (bx - ax) / len, uy = (by - ay) / len;
      var ex = bx - ux * 9, ey = by - uy * 9, hi = st[0] === "Combined";
      var lineCol = hi ? cv("--accent") : st[1];
      S("line", { x1: ax + ux * 7, y1: ay + uy * 7, x2: ex - ux * 5, y2: ey - uy * 5, stroke: lineCol, "stroke-width": 1.5 }, f.g);
      S("path", { d: "M" + ex + " " + ey + "L" + (ex - ux * 8 - uy * 4) + " " + (ey - uy * 8 + ux * 4) +
        "L" + (ex - ux * 8 + uy * 4) + " " + (ey - uy * 8 - ux * 4) + "Z", fill: lineCol }, f.g);
      var c10 = S("circle", { cx: bx, cy: by, r: 5, fill: cv("--surface"), stroke: lineCol, "stroke-width": 2 }, f.g);
      var c5 = S("circle", { cx: ax, cy: ay, r: hi ? 6 : 5.5, fill: st[1], stroke: hi ? ring() : cv("--surface"),
        "stroke-width": hi ? 1.25 : 2 }, f.g);
      hoverable(c5, "<b>" + esc(st[0]) + "</b>, trained at 5:1<br>precision " + a[pi].toFixed(3) + "<br>recall " + a[ri].toFixed(3));
      hoverable(c10, "<b>" + esc(st[0]) + "</b>, trained at 10:1<br>precision " + b[pi].toFixed(3) + "<br>recall " + b[ri].toFixed(3));
      T(f.g, ax + st[2], ay + st[3], st[0] === "Combined" ? "ESM-C + ProstT5" : st[0],
        { "text-anchor": st[4], "class": hi ? "lab" : "" });
    });
    $("lgEmb").innerHTML =
      "<span><i class='dotkey' style='background:" + C.b3 + "'></i>trained at 5 negatives per positive</span>" +
      "<span><i class='dotkey hollow' style='border-color:" + C.b3 + "'></i>trained at 10 per positive</span>";
    tview("tvEmb", ["Embedding", "Negatives : positives", "Precision", "Recall"], d.rows.map(function (r) {
      return [esc(r[0] === "Combined" ? "ESM-C + ProstT5" : r[0]), r[1], r[pi].toFixed(3), r[ri].toFixed(3)];
    }));
  }

  // throughput against memory (log–log), then where the seconds go
  function drawCost() {
    var C = series(), d = D.efficiency, box = $("chSpeed");
    var m = { l: 52, r: 22, t: 14, b: 46 };
    var f = frame(box, 262, m);
    var lg = function (v) { return Math.log(v) / Math.LN10; };
    var sx = lin(lg(80), lg(4000), 0, f.iw), sy = lin(lg(0.5), lg(40), f.ih, 0);
    var x = function (v) { return sx(lg(v)); }, y = function (v) { return sy(lg(v)); };
    [100, 300, 1000, 3000].forEach(function (v) {
      S("line", { x1: x(v), x2: x(v), y1: 0, y2: f.ih, "class": "gridline" }, f.g);
      T(f.g, x(v), f.ih + 17, v.toLocaleString(), { "text-anchor": "middle" });
    });
    [0.5, 1, 2, 5, 10, 20, 40].forEach(function (v) {
      S("line", { x1: 0, x2: f.iw, y1: y(v), y2: y(v), "class": "gridline" }, f.g);
      T(f.g, -8, y(v) + 4, String(v), { "text-anchor": "end" });
    });
    T(f.g, f.iw / 2, f.ih + 36, "Scoring throughput (pairs per second, log scale)", { "class": "axis-title", "text-anchor": "middle" });
    T(f.g, 0, 0, "Peak RAM (GB, log scale)", { "class": "axis-title", "text-anchor": "middle",
      transform: "translate(" + (-m.l + 13) + "," + f.ih / 2 + ") rotate(-90)" });
    S("line", { x1: 0, x2: f.iw, y1: f.ih, y2: f.ih, "class": "axisline" }, f.g);
    S("line", { x1: 0, x2: 0, y1: 0, y2: f.ih, "class": "axisline" }, f.g);
    T(f.g, f.iw - 2, f.ih - 7, "faster and lighter ↘", { "text-anchor": "end", "font-style": "italic" });
    // methods that land on the same spot share one label and one tooltip
    var groups = [];
    d.rows.forEach(function (r) {
      var px = x(r[6]), py = y(r[4]);
      var g = groups.find(function (q) { return Math.abs(q.x - px) < 9 && Math.abs(q.y - py) < 9; });
      if (g) g.rows.push(r); else groups.push({ x: px, y: py, rows: [r] });
    });
    groups.forEach(function (g) {
      var hi = g.rows.some(function (r) { return r[0] === "ppIRIS"; });
      g.rows.forEach(function (r) {
        S("circle", { cx: x(r[6]), cy: y(r[4]), r: hi ? 7 : 5.5, fill: hi ? C.ppiris : C.b3,
          stroke: hi ? ring() : cv("--surface"), "stroke-width": hi ? 1.25 : 2 }, f.g);
      });
      var left = g.x > f.iw * 0.6, tx = g.x + (left ? -13 : 13), anchor = left ? "end" : "start";
      var room = left ? g.x - 13 : f.iw - g.x - 13;
      var name = g.rows.map(function (r) { return r[0]; }).join(", ");
      var vals = g.rows.map(function (r) { return r[6].toLocaleString(); }).join(" / ") + " pairs/s, " +
        g.rows.map(function (r) { return r[4].toFixed(1); }).join(" / ") + " GB";
      var two = vals.length * 6.3 < room;
      T(f.g, tx, g.y + (two ? -3 : 4), name, { "text-anchor": anchor, "class": hi ? "lab" : "" });
      if (two) T(f.g, tx, g.y + 12, vals, { "text-anchor": anchor });
      var hit = S("circle", { cx: g.x, cy: g.y, r: 15, fill: "transparent" }, f.g);
      hoverable(hit, g.rows.map(function (r) {
        return "<b>" + esc(r[0]) + "</b><br>" + r[6].toLocaleString() + " pairs/s, " + r[4].toFixed(1) + " GB RAM, " +
          r[5].toFixed(1) + " GB VRAM";
      }).join("<br>"));
    });

    var box2 = $("chTime"), rows = d.rows.slice().sort(function (a, b) { return a[3] - b[3]; });
    var m2 = { l: 98, r: 58, t: 4, b: 44 }, rowH = 27;
    var f2 = frame(box2, rows.length * rowH + m2.t + m2.b, m2);
    var x2 = lin(0, 120, 0, f2.iw);
    xGrid(f2, x2, [0, 30, 60, 90, 120], 0, "Seconds for 10,000 pairs");
    S("line", { x1: 0, x2: 0, y1: 0, y2: f2.ih, "class": "axisline" }, f2.g);
    rows.forEach(function (r, i) {
      var hi = r[0] === "ppIRIS", yy = i * rowH + 7, h = 13;
      var we = x2(r[1]), wi = Math.max(3, x2(r[2]) - 2), xi = we + 2, rr = Math.min(4, wi / 2);
      var e = S("rect", { x: 0, y: yy, width: we, height: h, fill: C.b1 }, f2.g);
      var s = S("path", { d: "M" + xi + " " + yy + "h" + (wi - rr) + "a" + rr + " " + rr + " 0 0 1 " + rr + " " + rr +
        "v" + (h - 2 * rr) + "a" + rr + " " + rr + " 0 0 1 " + (-rr) + " " + rr + "h" + (-(wi - rr)) + "Z",
        fill: hi ? C.ppiris : C.b3 }, f2.g);
      if (hi) { s.setAttribute("stroke", cv("--outline")); s.setAttribute("stroke-width", 1.25); }
      hoverable(e, "<b>" + esc(r[0]) + "</b><br>Embedding " + r[1].toFixed(2) + " s");
      hoverable(s, "<b>" + esc(r[0]) + "</b><br>Scoring " + r[2].toFixed(2) + " s");
      T(f2.g, -8, yy + h / 2 + 4, r[0], { "text-anchor": "end", "class": hi ? "lab" : "" });
      T(f2.g, xi + wi + 7, yy + h / 2 + 4, r[3].toFixed(1) + " s", { "class": "val" });
    });
    legend($("lgTime"), [{ t: "Embedding", c: C.b1 }, { t: "Scoring, baselines", c: C.b3 }, { t: "Scoring, ppIRIS", c: C.ppiris }]);
    tview("tvCost", ["Method"].concat(d.cols), d.rows.map(function (r) {
      return [esc(r[0])].concat(r.slice(1).map(function (v) { return v.toLocaleString(); }));
    }));
  }

  // treemap: tile area is the number of proteins carrying each term
  function squarify(items, x, y, w, h) {
    var total = items.reduce(function (s, i) { return s + i.v; }, 0), k = w * h / total, out = [];
    var rem = items.map(function (i) { return { it: i, a: i.v * k }; });
    var sum = function (r) { return r.reduce(function (s, q) { return s + q.a; }, 0); };
    var worst = function (r, side) {
      var s = sum(r), mx = Math.max.apply(null, r.map(function (q) { return q.a; })),
        mn = Math.min.apply(null, r.map(function (q) { return q.a; }));
      return Math.max(side * side * mx / (s * s), s * s / (side * side * mn));
    };
    while (rem.length) {
      var side = Math.min(w, h), row = [rem[0]], i = 1;
      while (i < rem.length && worst(row.concat([rem[i]]), side) <= worst(row, side)) { row.push(rem[i]); i++; }
      rem = rem.slice(row.length);
      var s = sum(row);
      if (w >= h) {
        var cw = s / h, yy = y;
        row.forEach(function (q) { var ch = q.a / cw; out.push({ it: q.it, x: x, y: yy, w: cw, h: ch }); yy += ch; });
        x += cw; w -= cw;
      } else {
        var rh = s / w, xx = x;
        row.forEach(function (q) { var rw = q.a / rh; out.push({ it: q.it, x: xx, y: y, w: rw, h: rh }); xx += rw; });
        y += rh; h -= rh;
      }
    }
    return out;
  }
  function goItems() {
    var g = D.gasScan;
    return g.go.map(function (t) { return { k: t[0], v: t[1] }; })
      .concat([{ k: g.go_other.terms + " other terms", v: g.go_other.n, other: true }])
      .sort(function (a, b) { return b.v - a.v; });
  }
  function drawGO() {
    var box = $("chGO"), f = frame(box, 300, { l: 0, r: 0, t: 0, b: 0 });
    squarify(goItems(), 0, 0, f.iw, f.ih).forEach(function (c) {
      var w = Math.max(1, c.w - 2), h = Math.max(1, c.h - 2);
      var r = S("rect", { x: c.x + 1, y: c.y + 1, width: w, height: h, rx: 5,
        "class": c.it.other ? "tm other" : "tm" }, f.g);
      hoverable(r, "<b>" + esc(c.it.k) + "</b><br>" + c.it.v + " proteins");
      var big = w > 150 && h > 90;
      // name on up to three lines, measured; a smaller size is tried before giving up
      var maxW = w - 18, lines, cls, fits = false;
      var probe = T(f.g, 0, -99, "", {});
      var wide = function (str) { probe.textContent = str; return probe.getComputedTextLength(); };
      ["lab", "lab sm"].forEach(function (k) {
        if (fits) return;
        probe.setAttribute("class", k);
        var out = [], cur = "", ok = true;
        c.it.k.split(" ").forEach(function (word) {
          if (wide(word) > maxW) ok = false;
          if (!cur) cur = word;
          else if (wide(cur + " " + word) <= maxW) cur += " " + word;
          else { out.push(cur); cur = word; }
        });
        out.push(cur);
        if (ok && out.length <= 3 && h >= 24 + out.length * 15 + (big ? 30 : 18)) { fits = true; lines = out; cls = k; }
      });
      f.g.removeChild(probe);
      if (fits) {
        lines.forEach(function (ln, li) {
          T(f.g, c.x + 11, c.y + 23 + li * 15, ln, { "class": cls, "pointer-events": "none" });
        });
        T(f.g, c.x + 11, c.y + 23 + (lines.length - 1) * 15 + (big ? 29 : 18), String(c.it.v),
          { "class": big ? "tmnum big" : "tmnum", "pointer-events": "none" });
      } else if (w >= 30 && h >= 20) {
        T(f.g, c.x + 1 + w / 2, c.y + 1 + h / 2 + 4, String(c.it.v),
          { "class": "tmnum", "text-anchor": "middle", "pointer-events": "none" });
      }
    });
    tview("tvGO", ["Molecular function", "Proteins"], goItems().map(function (g) { return [esc(g.k), g.v]; }));
  }

  // pooling ablation: the published scores as densities, the verified pairs one dot each
  var kdeCache = {};
  function kde(key, vals) {
    if (kdeCache[key]) return kdeCache[key];
    var h = 0.045, n = 120, out = [], c = 1 / (vals.length * h * Math.sqrt(2 * Math.PI));
    var g = function (u) { return Math.exp(-0.5 * u * u); };
    for (var i = 0; i <= n; i++) {
      var xx = i / n, s = 0;
      for (var j = 0; j < vals.length; j++) {
        var v = vals[j];
        s += g((xx - v) / h) + g((xx + v) / h) + g((xx - 2 + v) / h);   // reflect at 0 and 1
      }
      out.push([xx, s * c]);
    }
    return (kdeCache[key] = out);
  }
  function drawPool() {
    var C = series(), box = $("chPool"), P = D.poolScores;
    var narrow = box.clientWidth < 400;
    var m = { l: 8, r: 8, t: 6, b: 42 }, dh = 84, sh = narrow ? 58 : 52, head = 24, gap = 18;
    var panels = [["uniform", "Uniform pooling"], ["mixed", "Mixed pooling"]];
    var f = frame(box, panels.length * (head + dh + sh) + gap + m.t + m.b, m);
    var x = lin(0, 1, 0, f.iw), rad = narrow ? 2.1 : 2.6;
    panels.forEach(function (pn, pi) {
      var top = pi * (head + dh + sh + gap), y0 = top + head, d = P[pn[0]];
      var kb = kde(pn[0] + "b", d.background), kv2 = kde(pn[0] + "v", d.verified);
      var mx = Math.max.apply(null, kb.concat(kv2).map(function (p) { return p[1]; }));
      var y = lin(0, mx * 1.05, y0 + dh, y0);
      var hits = d.verified.filter(function (v) { return v > 0.5; }).length;
      T(f.g, 0, top + 14, pn[1], { "class": "lab" });
      T(f.g, f.iw, top + 14, hits + " of " + d.verified.length + " verified above 0.5", { "class": "val", "text-anchor": "end" });
      [[kb, C.b2, C.b3, 1.5, 0.22], [kv2, C.coral, C.coral, 2, 0.24]].forEach(function (cfg) {
        var pts = cfg[0].map(function (p) { return [x(p[0]), y(p[1])]; });
        S("path", { d: pathD([[x(0), y0 + dh]].concat(pts, [[x(1), y0 + dh]])) + "Z", fill: cfg[1], "fill-opacity": cfg[4] }, f.g);
        S("path", { d: pathD(pts), fill: "none", stroke: cfg[2], "stroke-width": cfg[3], "stroke-linejoin": "round" }, f.g);
      });
      S("line", { x1: 0, x2: f.iw, y1: y0 + dh, y2: y0 + dh, "class": "axisline" }, f.g);
      // one dot per verified pair, stacked where scores coincide
      var placed = [], yc = y0 + dh + 6 + sh / 2 - 3, dmin = 2 * rad + 0.7;
      d.verified.forEach(function (v) {
        var px = x(v), lev = 0, off = 0;
        for (;;) {
          off = (lev % 2 ? 1 : -1) * Math.ceil(lev / 2) * dmin * 0.92;
          var clash = placed.some(function (q) {
            return (q[0] - px) * (q[0] - px) + (q[1] - off) * (q[1] - off) < dmin * dmin;
          });
          if (!clash || lev > 14) break;
          lev++;
        }
        placed.push([px, off]);
        S("circle", { cx: px, cy: yc + off, r: rad, fill: C.coral, "fill-opacity": v > 0.5 ? 1 : 0.3 }, f.g);
      });
      S("line", { x1: x(0.5), x2: x(0.5), y1: y0, y2: y0 + dh + sh + 4, "class": "thresh" }, f.g);
      if (!pi) T(f.g, x(0.5) + 6, y0 + 11, "0.5 threshold", {});
    });
    [0, 0.25, 0.5, 0.75, 1].forEach(function (t) {
      T(f.g, x(t), f.ih + 15, t.toFixed(2), { "text-anchor": t === 0 ? "start" : t === 1 ? "end" : "middle" });
    });
    T(f.g, f.iw / 2, f.ih + 34, "ppIRIS score", { "class": "axis-title", "text-anchor": "middle" });
    legend($("lgPool"), [
      { t: "Verified interactions (" + P.mixed.verified.length + "); each dot is one pair", c: C.coral },
      { t: "Background pairs (" + P.mixed.background.length + ")", c: C.b2 }
    ]);
    tview("tvPool", ["Pooling", "Verified pairs above 0.5", "Verified pairs"], panels.map(function (pn) {
      var v = P[pn[0]].verified;
      return [pn[1], v.filter(function (q) { return q > 0.5; }).length, v.length];
    }));
  }

  // ── small text blocks ──────────────────────────────────────────────
  function kv(el, pairs) {
    el.innerHTML = pairs.map(function (p) {
      return "<span>" + esc(p[0]) + " <b>" + p[1] + "</b></span>";
    }).join("");
  }
  function fillStatic() {
    var t = D.training;
    kv($("trainKV"), [
      ["Gram-positive taxa", t.taxa], ["Unique proteins", t.proteins],
      ["True-positive PPIs", t.positives], ["Identity cut-off", t.identity + "%"],
      ["Train / validation", t.split], ["Negative : positive", t.ratios],
      ["Embedding dimension", t.dim]
    ]);
    var g = D.gasScan;
    kv($("gasKV"), [
      ["Pairs retained", g.kept.toLocaleString()], ["Unique proteins", g.proteins],
      ["Not in STRING", "> " + g.novel_pct + "%"], ["Modelled with AF3", g.modelled],
      ["Mean pTM", g.mean_ptm], ["Mean ipTM", g.mean_iptm]
    ]);
    var c = D.cross;
    kv($("crossKV"), [
      ["Virulence factors", c.vf], ["Human plasma proteins", c.human],
      ["Possible pairs", c.pairs], ["Known interactions", c.known],
      ["Predicted at 0.5", c.predicted_at_05], ["Recovered", c.recovered],
      ["Precision", c.precision], ["Recall", c.recall], ["F1", c.f1]
    ]);

    $("apmsBox").innerHTML = D.apms.map(function (a) {
      return '<div style="margin-bottom:16px"><div style="font-weight:650">' + esc(a.name) +
        ' — <span class="hl">precision ' + a.precision.toFixed(2) + "</span></div>" +
        '<div style="font-size:14.5px;color:var(--ink2)">' + esc(a.bait) + "</div>" +
        '<div class="muted" style="font-size:13.5px">Prey space: ' + esc(a.prey) + "; " + esc(a.n) + "</div></div>";
    }).join("");

    $("tbStrat").innerHTML =
      "<thead><tr><th>Subset</th><th class='r'>N</th><th class='r'>AUROC</th><th class='r'>AUPR</th></tr></thead><tbody>" +
      D.stratified.map(function (r) {
        return "<tr style='cursor:default'><td>" + esc(r[0]) + "</td><td class='r'>" + r[1].toLocaleString() +
          "</td><td class='r'>" + r[2].toFixed(3) + "</td><td class='r'>" + r[3].toFixed(3) + "</td></tr>";
      }).join("") + "</tbody>";

    $("tbAF3").innerHTML =
      "<thead><tr><th>GAS</th><th>Human</th><th class='r'>pTM</th><th class='r'>ipTM</th></tr></thead><tbody>" +
      D.af3.map(function (r) {
        var tr = "<tr title='" + esc(r[4]) + "' style='cursor:default'><td class='bac'>" + esc(r[0]) +
          "</td><td class='gene'>" + esc(r[1]) + "</td><td class='r'>" + r[2].toFixed(2) +
          "</td><td class='r'>" + r[3].toFixed(2) + "</td></tr>";
        return tr + "<tr style='cursor:default'><td colspan='4' class='muted' style='font-size:12.5px;padding-top:0'>" +
          esc(r[4].charAt(0).toUpperCase() + r[4].slice(1)) + "</td></tr>";
      }).join("") + "</tbody>";
  }

  // ── explorer ───────────────────────────────────────────────────────
  var ex = { species: null, comp: "Plasma", q: "", vf: null };

  function screenFor(sp, comp) {
    return D.screens.find(function (s) { return s.species === sp && s.comp === comp; });
  }
  function trim(t, n) { return t.length > n ? t.slice(0, n - 1).replace(/[\s,;-]+$/, "") + "…" : t; }
  function vfLabel(v) { return v[3] || trim(v[2] || v[0], 34); }
  function vfSub(v) { var full = v[2] || ""; return full && full !== vfLabel(v) ? v[0] + ", " + full : v[0]; }

  function buildPicker() {
    var all = [];
    D.screens.forEach(function (s) { if (all.indexOf(s.species) < 0) all.push(s.species); });
    ex.species = all[all.length - 1];
    var box = $("pathPicker");
    all.forEach(function (sp) {
      var b = document.createElement("button");
      b.textContent = sp;
      b.setAttribute("aria-pressed", sp === ex.species);
      b.addEventListener("click", function () {
        ex.species = sp; ex.vf = null;
        Array.prototype.forEach.call(box.children, function (c) {
          c.setAttribute("aria-pressed", c === b);
        });
        drawScreen();
      });
      box.appendChild(b);
    });
    $("compSeg").addEventListener("click", function (e) {
      var b = e.target.closest("button"); if (!b) return;
      ex.comp = b.dataset.c; ex.vf = null;
      Array.prototype.forEach.call(this.children, function (c) {
        c.setAttribute("aria-pressed", c === b);
      });
      drawScreen();
    });
    $("pairSearch").addEventListener("input", function () {
      ex.q = this.value.trim().toLowerCase(); ex.vf = null; drawPairs();
    });
    document.querySelectorAll(".search .chip").forEach(function (c) {
      c.addEventListener("click", function () {
        $("pairSearch").value = c.dataset.q;
        ex.q = c.dataset.q.toLowerCase(); ex.vf = null; drawPairs();
      });
    });
  }

  function drawHist(s) {
    var C = series();
    var m = { l: 52, r: 12, t: 10, b: 44 };
    var box = $("chHist");
    var f = frame(box, 220, m);
    var n = D.nbins, cut = Math.round(n / 2);
    var max = Math.max.apply(null, s.hist);
    var x = lin(0, 1, 0, f.iw), y = lin(0, max, f.ih, 0);
    var step = Math.pow(10, Math.floor(Math.log10(max)));
    if (max / step < 2) step /= 2;
    var tk = []; for (var v = 0; v <= max; v += step) tk.push(v);
    yGrid(f, y, tk, 0, "Pairs");
    [0, 0.25, 0.5, 0.75, 1].forEach(function (t) {
      T(f.g, x(t), f.ih + 17, t.toFixed(2), { "text-anchor": "middle" });
    });
    T(f.g, f.iw / 2, f.ih + 36, "ppIRIS interaction score", { "class": "axis-title", "text-anchor": "middle" });
    // a stepped area on each side of the threshold: grey below, teal at and above
    [[0, cut, C.b1, C.b3, 0.6], [cut, n, C.ppiris, cv("--accent"), 0.55]].forEach(function (part) {
      var top = [];
      for (var i = part[0]; i < part[1]; i++) {
        top.push([x(i / n), y(s.hist[i])]); top.push([x((i + 1) / n), y(s.hist[i])]);
      }
      S("path", { d: pathD([[x(part[0] / n), f.ih]].concat(top, [[x(part[1] / n), f.ih]])) + "Z",
        fill: part[2], "fill-opacity": part[4] }, f.g);
      S("path", { d: pathD(top), fill: "none", stroke: part[3], "stroke-width": 1.5, "stroke-linejoin": "round" }, f.g);
    });
    baseline(f);
    S("line", { x1: x(0.5), x2: x(0.5), y1: 0, y2: f.ih, "class": "thresh" }, f.g);
    T(f.g, x(0.5) + 6, 12, "0.5 threshold", {});
    var band = S("rect", { y: 0, height: f.ih, width: f.iw / n, "class": "hoverband", visibility: "hidden" }, f.g);
    s.hist.forEach(function (c, i) {
      var lo = i / n, hi = (i + 1) / n;
      var r = S("rect", { x: x(lo), y: 0, width: f.iw / n, height: f.ih, fill: "transparent" }, f.g);
      var html = "<b>" + c.toLocaleString() + " pairs</b><br>score " + lo.toFixed(3) + "–" + hi.toFixed(3);
      r.addEventListener("mousemove", function (e) {
        band.setAttribute("x", x(lo)); band.setAttribute("visibility", "visible"); showTip(e, html);
      });
      r.addEventListener("mouseleave", function () { band.setAttribute("visibility", "hidden"); hideTip(); });
    });
    tview("tvHist", ["Score bin", "Pairs"], s.hist.map(function (c, i) {
      return [(i / n).toFixed(3) + "–" + ((i + 1) / n).toFixed(3), c.toLocaleString()];
    }));
  }

  function drawPairs() {
    var s = screenFor(ex.species, ex.comp);
    var rows = s.top.filter(function (r) {
      if (ex.vf !== null && r[1] !== ex.vf) return false;
      if (!ex.q) return true;
      var h = D.human[r[0]], v = D.vf[r[1]];
      return (h[0] + " " + h[1] + " " + v[0] + " " + v[1] + " " + v[2]).toLowerCase().indexOf(ex.q) >= 0;
    });
    $("tbPairs").innerHTML =
      "<thead><tr><th>Human protein</th><th>Virulence factor</th><th class='r'>Score</th></tr></thead><tbody>" +
      rows.slice(0, 250).map(function (r) {
        var h = D.human[r[0]], v = D.vf[r[1]];
        return "<tr style='cursor:default'><td><span class='gene'>" + esc(h[1]) +
          "</span><span class='pname'>" + esc(h[0]) + "</span></td>" +
          "<td><span class='bac'>" + esc(vfLabel(v)) + "</span><span class='pname'>" +
          esc(vfSub(v)) + "</span></td>" +
          "<td class='r'><div style='display:flex;align-items:center;gap:7px;justify-content:flex-end'>" +
          "<span class='scorebar' style='width:54px'><i style='width:" +
          Math.round(r[2] * 100) + "%'></i></span>" + r[2].toFixed(3) + "</div></td></tr>";
      }).join("") + "</tbody>";
    var extra = ex.vf !== null ? " for " + vfLabel(D.vf[ex.vf]) : (ex.q ? ' matching "' + esc(ex.q) + '"' : "");
    $("pairMatch").innerHTML = "<b>" + rows.length + "</b> of the top " + s.top.length +
      " pairs shown" + extra + (rows.length > 250 ? ", first 250 listed" : "");
  }

  function drawVfList() {
    var s = screenFor(ex.species, ex.comp);
    var agg = {};
    s.top.forEach(function (r) {
      var a = agg[r[1]] || (agg[r[1]] = { n: 0, max: 0 });
      a.n++; a.max = Math.max(a.max, r[2]);
    });
    var keys = Object.keys(agg).sort(function (a, b) { return agg[b].n - agg[a].n || agg[b].max - agg[a].max; });
    var box = $("vfList");
    box.innerHTML = keys.map(function (k) {
      var v = D.vf[k], a = agg[k];
      return "<div class='vfrow" + (String(ex.vf) === k ? " sel" : "") + "' data-vf='" + k + "'>" +
        "<div><span class='nm'>" + esc(vfLabel(v)) + "</span>" +
        "<span class='ds'>" + esc(vfSub(v)) + "</span></div>" +
        "<div class='r'>" + a.n + " pairs</div><div class='r'>" + a.max.toFixed(3) + "</div></div>";
    }).join("");
    box.querySelectorAll(".vfrow").forEach(function (row) {
      row.addEventListener("click", function () {
        var k = +row.dataset.vf;
        ex.vf = (ex.vf === k) ? null : k;
        ex.q = ""; $("pairSearch").value = "";
        drawVfList(); drawPairs();
      });
    });
  }

  function drawScreen() {
    var s = screenFor(ex.species, ex.comp);
    kv($("screenKV"), [
      ["Pairs scored", s.pairs.toLocaleString()],
      ["Virulence factors", s.nb],
      ["Human proteins", s.nh],
      ["Score ≥ 0.5", s.n05.toLocaleString() + " (" + (100 * s.n05 / s.pairs).toFixed(1) + "%)"],
      ["Score ≥ 0.8", s.n08.toLocaleString() + " (" + (100 * s.n08 / s.pairs).toFixed(1) + "%)"]
    ]);
    drawHist(s);
    $("histCap").innerHTML = "<b>" + esc(s.species) + " × human " + s.comp.toLowerCase() + "</b>: every one of " +
      s.nb + " virulence factors scored against every one of " + s.nh + " human proteins. " +
      "The fraction above 0.5 is <b>not</b> an estimate of how many real interactions there are — it is the " +
      "raw output of a model whose precision on a curated panel was 0.163 at this threshold.";
    drawVfList();
    drawPairs();
  }

  // ── chrome ─────────────────────────────────────────────────────────
  function redraw() {
    drawSpecies(); drawBernett(); drawBigEnc(); drawEmb(); drawCost(); drawGO(); drawPool(); drawCutoffs();
    if (ex.species) drawScreen();
  }

  function initChrome() {
    var btn = $("themeBtn");
    function setTheme(t) {
      document.documentElement.setAttribute("data-theme", t);
      btn.textContent = t === "dark" ? "Light" : "Dark";
      try { localStorage.setItem("ppiris-theme", t); } catch (e) {}
      redraw();
    }
    var saved = null;
    try { saved = localStorage.getItem("ppiris-theme"); } catch (e) {}
    if (!saved && window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches) saved = "dark";
    setTheme(saved || "light");
    btn.addEventListener("click", function () {
      setTheme(document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark");
    });

    document.querySelectorAll("pre").forEach(function (pre) {
      var label = pre.id === "bib" ? "Copy BibTeX" : "Copy";
      var text = pre.textContent;
      var copy = document.createElement("button");
      copy.className = "ghost copy"; copy.textContent = label;
      copy.addEventListener("click", function () {
        navigator.clipboard.writeText(text).then(function () {
          copy.textContent = "Copied"; setTimeout(function () { copy.textContent = label; }, 1400);
        });
      });
      pre.appendChild(copy);
    });

    var links = Array.prototype.slice.call(document.querySelectorAll("#navLinks a"));
    var secs = links.map(function (a) { return document.querySelector(a.getAttribute("href")); });
    var spy = function () {
      var best = 0;
      secs.forEach(function (s, i) { if (s && s.getBoundingClientRect().top < 120) best = i; });
      links.forEach(function (a, i) { a.classList.toggle("on", i === best); });
    };
    addEventListener("scroll", spy, { passive: true }); spy();

    var to;
    addEventListener("resize", function () { clearTimeout(to); to = setTimeout(redraw, 160); });
  }

  fillStatic();
  buildPicker();
  initChrome();
})();
