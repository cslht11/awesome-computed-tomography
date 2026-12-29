/* Small-graph explorer for the per-category graph pages under
 * /graph/ (backbone, datasets, one page per topic; EN + ZH).
 *
 * Each page loads ONLY its own slice — a small data.json generated at
 * build time from the same payload as the rest of the site
 * (scripts/graph.py + scripts/graph_slices.py), including static node
 * positions computed offline by scripts/graph_layout.py. A slice is at
 * most a few hundred nodes, so the page renders instantly and there is
 * deliberately no full-graph mode: the category split is the filter.
 * Nothing is simulated or laid out in the browser; the renderer
 * (vendored sigma.js, WebGL, batched programs) only draws, and every
 * node of the slice is visible at once. Clicking a node opens its
 * detail panel and highlights its neighbours.
 *
 * Plain script, no modules, in the same style as app.js/search.js. If
 * sigma/graphology or the data fails to load — or if, after a
 * successful load, nothing actually lands in the viewport — the
 * server-rendered fallback list is (re)shown together with the load
 * note, never a silent white box.
 *
 * CAMERA SPACE (hard-won, do not regress): sigma 3 normalizes the
 * graph into a [0,1]x[0,1] square (extent centred on 0.5,0.5, scaled
 * by the larger span) and its camera lives in THAT normalized space.
 * Camera x/y are NOT raw layout units: framing with raw coordinates
 * (e.g. x=397.5 for a slice spanning ~1000 units) parks the camera
 * hundreds of graph-widths away, every node is culled, and the stage
 * stays pure white while every DOM signal (counters, panels) reports
 * success. That bug shipped twice (the monolith "fix" and the split)
 * because headless checks never asserted painted pixels. All camera
 * work below therefore goes through toNorm().
 */
(function () {
  "use strict";

  var S = window.GRAPH_STRINGS || {};
  var LANG = window.GRAPH_LANG || "en";
  var ROOT = window.GRAPH_ROOT || "../";
  var DATA = window.GRAPH_DATA || "data.json";

  function t(key, fallback) { return S[key] || fallback || key; }
  function label(n) { return (LANG === "zh" && n.lz) ? n.lz : n.l; }

  function showLoadNote() {
    var note = document.getElementById("graph-load-note");
    if (note) note.hidden = false;
  }

  var stage = document.getElementById("graph-stage");
  if (!stage) return;

  // Fallback-list search: wired here, not in init, so it works even
  // when the canvas never starts. Without WebGL `new Sigma` throws
  // inside init (and a failed data fetch skips init entirely), so no
  // init listener would ever exist — yet the search box is still on
  // screen (`.graph-bar { display: flex }` beats its `hidden`
  // attribute), and the server-rendered fallback list is what the
  // reader is actually looking at. Typing filters that list by
  // substring on the shown label, case-insensitive, the same match
  // the canvas search uses; clearing the query (or Reset) restores
  // it. Groups whose every entry is filtered out hide their heading
  // and list too.
  var fbSearch = document.getElementById("graph-search");
  var fbList = document.getElementById("graph-fallback");
  function filterFallback(q) {
    if (!fbList) return 0;
    var query = (q || "").trim().toLowerCase();
    var items = fbList.querySelectorAll("li");
    var visible = 0;
    for (var i = 0; i < items.length; i++) {
      var show = !query ||
        items[i].textContent.toLowerCase().indexOf(query) !== -1;
      items[i].hidden = !show;
      if (show) visible++;
    }
    var heads = fbList.querySelectorAll("h3");
    for (var j = 0; j < heads.length; j++) {
      var ul = heads[j].nextElementSibling;
      if (!ul || ul.tagName !== "UL") continue;
      var any = false;
      var lis = ul.querySelectorAll("li");
      for (var k = 0; k < lis.length; k++) {
        if (!lis[k].hidden) { any = true; break; }
      }
      heads[j].hidden = !any;
      ul.hidden = !any;
    }
    return visible;
  }
  if (fbSearch && fbList) {
    fbSearch.addEventListener("input", function () {
      filterFallback(fbSearch.value);
    });
    // Reset also clears a fallback filter; in the success path init's
    // own Reset handler runs after this one and resets the canvas too.
    var fbReset = document.getElementById("graph-reset");
    if (fbReset) fbReset.addEventListener("click", function () {
      fbSearch.value = "";
      filterFallback("");
    });
  }


  /* SVG renderer prototype (audit decision 2026-12-29: independent project,
     full parity or keep sigma). Opt-in only via ?renderer=svg; the default
     path below is untouched. Parity checklist: type colours, neighbour
     highlight, detail panel, search, pan/zoom, keyboard-focusable nodes,
     dark mode via currentColor/CSS variables, fallback list untouched. */
  var USE_SVG = /[?&]renderer=svg\b/.test(window.location.search);
  if (USE_SVG) {
    fetch(DATA).then(function (r) { return r.json(); }).then(initSvg)
      .catch(showLoadNote);
    return;
  }
  function initSvg(G) {
    var COLORS = { paper:"#4e79a7", toolkit:"#59a14f", dataset:"#f28e2b",
      benchmark:"#e15759", team:"#9467bd", topic:"#17becf", venue:"#8c564b",
      author:"#e377c2", learning:"#7f7f7f", guide:"#bcbd22" };
    var pos = {}, rawPos = {}, byId = {}, degree = {}, neighbours = {};
    G.nodes.forEach(function (n, i) { rawPos[n.id] = (G.pos || [])[i] || [0,0]; byId[n.id] = n; });
    var EDGES = G.edges.map(function (e) { return [G.nodes[e[0]].id, G.nodes[e[1]].id, G.kinds[e[2]]]; });
    EDGES.forEach(function (e) {
      degree[e[0]] = (degree[e[0]]||0)+1; degree[e[1]] = (degree[e[1]]||0)+1;
      (neighbours[e[0]] = neighbours[e[0]]||[]).push(e[1]);
      (neighbours[e[1]] = neighbours[e[1]]||[]).push(e[0]);
    });
    var xs = G.nodes.map(function(n){return rawPos[n.id][0];}), ys = G.nodes.map(function(n){return rawPos[n.id][1];});
    var minx=Math.min.apply(null,xs), maxx=Math.max.apply(null,xs),
        miny=Math.min.apply(null,ys), maxy=Math.max.apply(null,ys);
    // Normalize once so node radius, label size and stroke width mean the
    // same thing on every slice. The datasets graph has a much larger raw
    // coordinate span than the topic graphs; without this, its nodes and
    // labels shrink to sub-pixel size in SVG mode.
    var spanX = maxx-minx, spanY = maxy-miny;
    var normScale = 1000 / (Math.max(spanX, spanY) || 1);
    G.nodes.forEach(function (n) {
      pos[n.id] = [(rawPos[n.id][0]-minx)*normScale,
                   (rawPos[n.id][1]-miny)*normScale];
    });
    minx=0; maxx=spanX*normScale;
    miny=0; maxy=spanY*normScale;
    var NS = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("role", "group");
    svg.setAttribute("aria-label", t("graphTitle", "Knowledge graph"));
    svg.style.cssText = "width:100%;height:100%;display:block;touch-action:none;cursor:grab";
    var view = { x: minx-40, y: miny-40, w: (maxx-minx)+80, h: (maxy-miny)+80 };
    // Fit the stage aspect: expand the shorter view dimension so the
    // slice fills the frame instead of letterboxing into a corner.
    var rect0 = stage.getBoundingClientRect();
    if (rect0.width > 0 && rect0.height > 0) {
      var want = rect0.width / rect0.height;
      // Fill the frame width (sigma frames by the larger span and crops
      // the other axis); letterboxing a tall slice left it half-width.
      var cx0 = view.x + view.w / 2, cy0 = view.y + view.h / 2;
      view.h = view.w / want;
      view.x = cx0 - view.w / 2; view.y = cy0 - view.h / 2;
    }
    var homeView = { x: view.x, y: view.y, w: view.w, h: view.h };
    function applyView(){ svg.setAttribute("viewBox", view.x+" "+view.y+" "+view.w+" "+view.h); updateScreenSizes(); }
    function updateScreenSizes(){
      if (!nodeEls || !edgeEls) return;
      var stageW = stage.clientWidth || 1024;
      var unit = view.w / stageW; // view units per screen pixel
      Object.keys(nodeEls).forEach(function (id) {
        var n = byId[id], deg = degree[id] || 0;
        var radius = 2.6 + Math.min(13, Math.sqrt(deg)*1.5);
        var c = nodeEls[id].querySelector("circle");
        var tx = nodeEls[id].querySelector("text");
        if (c) c.setAttribute("r", radius*unit);
        if (tx) {
          tx.setAttribute("x", pos[id][0]+(radius+4)*unit);
          tx.setAttribute("y", pos[id][1]+4*unit);
          tx.setAttribute("font-size", 13*unit);
        }
      });
      edgeEls.forEach(function (l) {
        l.setAttribute("stroke-width", (l.dataset.kind==="cites" ? 0.9 : 0.5)*unit);
      });
    }
    applyView();
    var edgeEls = EDGES.map(function (e) {
      var l = document.createElementNS(NS, "line");
      l.setAttribute("x1", pos[e[0]][0]); l.setAttribute("y1", pos[e[0]][1]);
      l.setAttribute("x2", pos[e[1]][0]); l.setAttribute("y2", pos[e[1]][1]);
      l.setAttribute("stroke", e[2]==="cites" ? "#e15759" : "#c3c9d4");
      l.setAttribute("stroke-width", e[2]==="cites" ? 1.4 : 0.8);
      l.dataset.kind = e[2];
      l.dataset.a = e[0]; l.dataset.b = e[1];
      svg.appendChild(l); return l;
    });
    var selected = null;
    var nodeEls = {};
    function highlight(id) {
      selected = id;
      var keep = {};
      if (id) { keep[id]=1; (neighbours[id]||[]).forEach(function(x){keep[x]=1;}); }
      Object.keys(nodeEls).forEach(function (nid) {
        nodeEls[nid].style.opacity = (!id || keep[nid]) ? "1" : "0.18";
      });
      edgeEls.forEach(function (l) {
        var on = !id || l.dataset.a===id || l.dataset.b===id;
        l.style.opacity = on ? "1" : "0.06";
      });
    }
    function showPanel(n) {
      var panel = document.getElementById("graph-panel");
      if (!panel) return;
      var typeEl = document.getElementById("gp-type");
      if (typeEl) { typeEl.textContent = t("type_"+n.t, n.t);
        typeEl.style.background = COLORS[n.t] || "#999";
        typeEl.style.color = n.t === "venue" ? "#fff" : "#000"; }
      var nameEl = document.getElementById("gp-name");
      if (nameEl) nameEl.textContent = label(n);
      var meta = document.getElementById("gp-meta");
      if (meta) {
        meta.innerHTML = "";
        var m = n.m || {}, rows = [];
        function row(k,v){ if(v) rows.push([t(k,k),v]); }
        if (n.y) row("mYear", String(n.y));
        if (m.title) row("mTitle", m.title);
        if (m.venue) row("mVenue", m.venue);
        if (m.institution) row("mInstitution", m.institution);
        if (m.license) row("mLicense", m.license);
        if (m.modality) row("mModality", m.modality);
        if (m.stars != null) row("mStars", String(m.stars));
        rows.forEach(function(r){
          var dt=document.createElement("dt"); dt.textContent=r[0];
          var dd=document.createElement("dd"); dd.textContent=r[1];
          meta.appendChild(dt); meta.appendChild(dd); });
      }
      var wrap = document.getElementById("gp-neighbours");
      if (wrap) {
        wrap.innerHTML = "";
        var groups = {};
        EDGES.forEach(function(e){
          if (e[0]===n.id) (groups[e[2]]=groups[e[2]]||[]).push(e[1]);
          if (e[1]===n.id) (groups[e[2]]=groups[e[2]]||[]).push(e[0]); });
        Object.keys(groups).sort().forEach(function(kind){
          var h=document.createElement("h4");
          h.textContent=t("edge_"+kind,kind)+" · "+groups[kind].length;
          wrap.appendChild(h);
          var ul=document.createElement("ul");
          groups[kind].slice(0,40).forEach(function(id){
            var li=document.createElement("li"), a=document.createElement("a");
            a.href="#"; a.textContent=label(byId[id]);
            a.addEventListener("click", function(ev){ ev.preventDefault();
              highlight(id); showPanel(byId[id]); });
            li.appendChild(a); ul.appendChild(li); });
          wrap.appendChild(ul); });
      }
      var open = document.getElementById("gp-open");
      if (open) {
        if (n.href) { open.hidden=false;
          open.href = /^https?:/.test(n.href) ? n.href
            : new URL(n.href, new URL(ROOT, window.location.href)).href;
          open.target = /^https?:/.test(n.href) ? "_blank" : "";
          open.rel = "noopener";
        } else open.hidden = true;
      }
      panel.hidden = false;
    }
    G.nodes.forEach(function (n) {
      var g = document.createElementNS(NS, "g");
      g.setAttribute("tabindex", "-1"); g.dataset.nid=n.id; g.setAttribute("role", "button");
      g.setAttribute("aria-label", label(n));
      g.style.cursor = "pointer";
      var c = document.createElementNS(NS, "circle");
      c.setAttribute("cx", pos[n.id][0]); c.setAttribute("cy", pos[n.id][1]);
      c.setAttribute("r", 3 + Math.min(13, Math.sqrt(degree[n.id]||0)*1.5));
      c.setAttribute("fill", COLORS[n.t] || "#999");
      g.appendChild(c);
      if ((degree[n.id]||0) >= 4) {
        var tx = document.createElementNS(NS, "text");
        tx.setAttribute("x", pos[n.id][0]+8); tx.setAttribute("y", pos[n.id][1]+4);
        tx.setAttribute("font-size", "13"); tx.dataset.labelFor=n.id; tx.dataset.deg=degree[n.id]||0; tx.setAttribute("fill", "currentColor");
        tx.textContent = label(n).length>42 ? label(n).slice(0,40)+"…" : label(n);
        g.appendChild(tx);
      }
      function pick(){ highlight(n.id); showPanel(n); }
      g.addEventListener("click", function(ev){ ev.stopPropagation(); pick(); });
      g.addEventListener("keydown", function(ev){
        if (ev.key==="Enter" || ev.key===" ") { ev.preventDefault(); pick(); }});
      g.addEventListener("mouseenter", function(){ if(!selected) highlight(n.id); });
      g.addEventListener("mouseleave", function(){ if(!selected) highlight(null); });
      svg.appendChild(g); nodeEls[n.id] = g;
    });
    updateScreenSizes();
    svg.addEventListener("click", function(){ highlight(null);
      var p=document.getElementById("graph-panel"); if(p) p.hidden=true; });
    var drag=null;
    svg.addEventListener("pointerdown", function(ev){
      drag={x:ev.clientX,y:ev.clientY,vx:view.x,vy:view.y,captured:false,pid:ev.pointerId}; });
    svg.addEventListener("pointermove", function(ev){ if(!drag) return;
      if (!drag.captured && Math.hypot(ev.clientX-drag.x, ev.clientY-drag.y) > 4) {
        drag.captured=true; svg.setPointerCapture(drag.pid); }
      if (!drag.captured) return;
      var r=svg.getBoundingClientRect();
      view.x=drag.vx-(ev.clientX-drag.x)*view.w/r.width;
      view.y=drag.vy-(ev.clientY-drag.y)*view.h/r.height; applyView(); });
    svg.addEventListener("pointerup", function(){ drag=null; });
    svg.addEventListener("wheel", function(ev){ ev.preventDefault();
      var f = ev.deltaY<0 ? 0.85 : 1.18;
      view.x += view.w*(1-f)/2; view.y += view.h*(1-f)/2;
      view.w*=f; view.h*=f; applyView(); labelBudget(); }, { passive:false });
    stage.appendChild(svg);
    // ---- parity: label budget, roving tabindex, fly-to, type filter,
    // search disambiguation/cycling, ResizeObserver refit.
    var labelEls = Array.prototype.slice.call(svg.querySelectorAll("text"));
    function labelBudget() {
      // Screen-space budget: highest-degree labels first, then reject
      // overlaps and labels that would be clipped by the current view.
      var stageW = stage.clientWidth || 1024;
      var unit = view.w / stageW;
      var maxLabels = Math.max(6, Math.min(22, Math.round(stageW/70)));
      var rects = [];
      var shown = 0;
      function overlaps(a, b) {
        var pad = 4*unit;
        return a.x < b.x+b.w+pad && a.x+a.w+pad > b.x &&
               a.y < b.y+b.h+pad && a.y+a.h+pad > b.y;
      }
      labelEls.slice().sort(function(a,b){return b.dataset.deg-a.dataset.deg;})
        .forEach(function (tx) {
          var n = byId[tx.dataset.labelFor];
          var show = selected===n.id;
          if (!show && shown<maxLabels) {
            var radius = 2.6 + Math.min(13, Math.sqrt(degree[n.id]||0)*1.5);
            var textWidth = Array.prototype.reduce.call(tx.textContent||"", function (sum, ch) {
              return sum + (/[\u2e80-\u9fff]/.test(ch) ? 13 : 7.2);
            }, 0);
            var w = Math.min(220, textWidth)*unit;
            var h = 18*unit;
            var r = { x: pos[n.id][0]+(radius+4)*unit,
                      y: pos[n.id][1]-h+4*unit, w: w, h: h };
            var inside = r.x>=view.x && r.y>=view.y &&
                         r.x+r.w<=view.x+view.w && r.y+r.h<=view.y+view.h;
            if (inside && !rects.some(function (other) { return overlaps(r, other); })) {
              rects.push(r); shown++; show = true;
            }
          }
          tx.style.display = show ? "" : "none";
        });
    }
    var nodeList = G.nodes.map(function(n){return nodeEls[n.id];});
    if (nodeList[0]) nodeList[0].setAttribute("tabindex","0");
    svg.addEventListener("keydown", function(ev){
      var cur = document.activeElement;
      if (!cur || !cur.dataset || !cur.dataset.nid) return;
      if (ev.key==="Escape") { highlight(null); cur.focus(); return; }
      var dirs={ArrowRight:[1,0],ArrowLeft:[-1,0],ArrowDown:[0,1],ArrowUp:[0,-1]};
      var d=dirs[ev.key]; if(!d) return;
      ev.preventDefault();
      var p=pos[cur.dataset.nid], best=null, bestScore=1e18;
      G.nodes.forEach(function(n){
        if (n.id===cur.dataset.nid || nodeEls[n.id].style.display==="none") return;
        var dx=pos[n.id][0]-p[0], dy=pos[n.id][1]-p[1];
        var along=dx*d[0]+dy*d[1]; if (along<=0) return;
        var score=along+Math.abs(dx*d[1]-dy*d[0])*2;
        if (score<bestScore){bestScore=score;best=n;}
      });
      if (best){ cur.setAttribute("tabindex","-1");
        nodeEls[best.id].setAttribute("tabindex","0"); nodeEls[best.id].focus(); }
    });
    var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    function flyTo(n) {
      var target={x:pos[n.id][0]-view.w/6, y:pos[n.id][1]-view.h/6,
                  w:view.w/3, h:view.h/3};
      if (target.w>homeView.w) target={x:homeView.x,y:homeView.y,w:homeView.w,h:homeView.h};
      if (reduced) { view=target; applyView(); labelBudget(); return; }
      var from={x:view.x,y:view.y,w:view.w,h:view.h}, t0=performance.now();
      (function step(now){
        var k=Math.min(1,(now-t0)/450), e=1-Math.pow(1-k,3);
        view={x:from.x+(target.x-from.x)*e, y:from.y+(target.y-from.y)*e,
              w:from.w+(target.w-from.w)*e, h:from.h+(target.h-from.h)*e};
        applyView(); if(k<1) requestAnimationFrame(step); else labelBudget();
      })(t0);
    }
    // Type filter legend (SVG mode): checkboxes sync nodes/edges/counts.
    var types={}; G.nodes.forEach(function(n){types[n.t]=1;});
    var legend=document.createElement("div");
    legend.className="graph-legend";
    Object.keys(types).sort().forEach(function(tp){
      var lab=document.createElement("label");
      var cb=document.createElement("input"); cb.type="checkbox"; cb.checked=true;
      cb.dataset.type=tp;
      cb.addEventListener("change", function(){
        var off={};
        legend.querySelectorAll("input").forEach(function(x){ if(!x.checked) off[x.dataset.type]=1; });
        G.nodes.forEach(function(n){
          nodeEls[n.id].style.display = off[n.t] ? "none" : ""; });
        edgeEls.forEach(function(l){
          l.style.display = (off[byId[l.dataset.a].t]||off[byId[l.dataset.b].t]) ? "none":""; });
        var shown=G.nodes.filter(function(n){return !off[n.t];}).length;
        var c=document.getElementById("graph-counts");
        if(c) c.textContent=shown+" / "+(G.total||G.nodes.length);
        labelBudget();
      });
      lab.appendChild(cb);
      lab.appendChild(document.createTextNode(" "+t("type_"+tp,tp)+" "));
      legend.appendChild(lab);
    });
    stage.parentNode.insertBefore(legend, stage.nextSibling);
    // Search disambiguation + cycling, mirroring the sigma path.
    var searchEl=document.getElementById("graph-search");
    var listEl=document.getElementById("graph-search-list");
    if (searchEl && listEl) {
      var byLabel={};
      G.nodes.forEach(function(n){
        var k=label(n).trim().toLowerCase();
        (byLabel[k]=byLabel[k]||[]).push(n.id); });
      G.nodes.forEach(function(n){
        var text=label(n);
        if (byLabel[text.trim().toLowerCase()].length>1)
          text+=" ("+[t("type_"+n.t,n.t), n.y||""].filter(Boolean).join(" · ")+")";
        var o=document.createElement("option"); o.value=text; listEl.appendChild(o);
        byLabel[text.trim().toLowerCase()]=(byLabel[text.trim().toLowerCase()]||[]);
        if (byLabel[text.trim().toLowerCase()].indexOf(n.id)<0)
          byLabel[text.trim().toLowerCase()].push(n.id);
      });
      var cycleKey=null, cycleAt=-1, enterAt=0;
      function resolveSearch(){
        var key=searchEl.value.trim().toLowerCase();
        var ids=byLabel[key]; if(!ids||!ids.length) return;
        cycleAt=(cycleKey===key)?(cycleAt+1)%ids.length:0; cycleKey=key;
        var n=byId[ids[cycleAt]]; highlight(n.id); showPanel(n); flyTo(n);
      }
      searchEl.addEventListener("keydown", function(ev){
        if (ev.key==="Enter") { enterAt=Date.now(); resolveSearch(); } });
      searchEl.addEventListener("change", function(){
        if (Date.now()-enterAt < 300) return; resolveSearch(); });
    }
    if (window.ResizeObserver) {
      var ro=new ResizeObserver(function(){
        var r=stage.getBoundingClientRect(); if(!r.width||!r.height) return;
        var want=r.width/r.height, have=view.w/view.h;
        if (Math.abs(want-have)<0.01) return;
        var cx=view.x+view.w/2, cy=view.y+view.h/2;
        if (have<want) view.w=view.h*want; else view.h=view.w/want;
        view.x=cx-view.w/2; view.y=cy-view.h/2; applyView(); labelBudget();
      });
      ro.observe(stage);
    }
    labelBudget();

    var bar=document.querySelector(".graph-bar"); if(bar) bar.hidden=false;
    var fb=document.getElementById("graph-fallback");
    if (fb && fb.parentNode && fb.parentNode.tagName!=="DETAILS") {
      var det=document.createElement("details"); det.className="graph-list";
      var sum=document.createElement("summary");
      sum.textContent=t("listToggle","Show this graph as a list");
      det.appendChild(sum); fb.parentNode.insertBefore(det, fb); det.appendChild(fb); }
    var closeBtn=document.getElementById("gp-close");
    if (closeBtn) closeBtn.addEventListener("click", function(){
      var p=document.getElementById("graph-panel"); if(p) p.hidden=true;
      highlight(null); });
    var counts=document.getElementById("graph-counts");
    if (counts) counts.textContent = G.nodes.length + " / " + (G.total||G.nodes.length);
    var reset=document.getElementById("graph-reset");
    if (reset) reset.addEventListener("click", function(){
      var r=stage.getBoundingClientRect();
      view={x:minx-40,y:miny-40,w:(maxx-minx)+80,h:(maxy-miny)+80};
      if (r.width>0 && r.height>0) {
        var cx=view.x+view.w/2, cy=view.y+view.h/2;
        view.h=view.w/(r.width/r.height);
        view.x=cx-view.w/2; view.y=cy-view.h/2; }
      homeView={x:view.x,y:view.y,w:view.w,h:view.h};
      applyView(); highlight(null); labelBudget(); });
  }

  if (typeof window.Sigma === "undefined" ||
      typeof window.graphology === "undefined") {
    // Library failed to load: say so instead of leaving a white box.
    showLoadNote();
    return;
  }

  fetch(DATA)
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (G) {
      try { init(G); }
      catch (err) {
        // Surface init failures in the console before the catch below
        // turns them into the generic load note — a swallowed init
        // error once masqueraded as a data-load failure for a day.
        if (window.console) console.error("graph init failed:", err);
        throw err;
      }
    })
    .catch(showLoadNote);

  function init(G) {
    var byId = {};
    G.nodes.forEach(function (n) { byId[n.id] = n; });
    // The wire format is compact (scripts/graph_slices.py): edges are
    // [source, target, kind] index triples into the nodes array, with
    // the kind strings in G.kinds; positions align with the nodes.
    // Expand both back to id space once, here.
    var pos = {};
    G.nodes.forEach(function (n, i) { pos[n.id] = (G.pos || [])[i] || [0, 0]; });

    // Slice extent, and the exact normalization sigma 3 applies to
    // the graph (centre of the extent, uniform scale by the larger
    // span — see createNormalizationFunction in sigma's source).
    // Camera targets must be expressed through toNorm(); raw layout
    // units park the camera outside the graph (see header comment).
    var ext = null;
    G.nodes.forEach(function (n) {
      var p = pos[n.id];
      if (!ext) { ext = { minx: p[0], maxx: p[0], miny: p[1], maxy: p[1] }; return; }
      if (p[0] < ext.minx) ext.minx = p[0];
      if (p[0] > ext.maxx) ext.maxx = p[0];
      if (p[1] < ext.miny) ext.miny = p[1];
      if (p[1] > ext.maxy) ext.maxy = p[1];
    });
    var spanR = ext ? Math.max(ext.maxx - ext.minx, ext.maxy - ext.miny) : 0;
    if (!(spanR > 0)) spanR = 1;
    var extCx = ext ? (ext.minx + ext.maxx) / 2 : 0;
    var extCy = ext ? (ext.miny + ext.maxy) / 2 : 0;
    function toNorm(p) {
      return { x: 0.5 + (p[0] - extCx) / spanR, y: 0.5 + (p[1] - extCy) / spanR };
    }
    var EDGES = G.edges.map(function (e) {
      return [G.nodes[e[0]].id, G.nodes[e[1]].id, G.kinds[e[2]]];
    });

    // Degree within the slice drives node size, so a hub looks like a
    // hub on its own page.
    var degree = {};
    EDGES.forEach(function (e) {
      degree[e[0]] = (degree[e[0]] || 0) + 1;
      degree[e[1]] = (degree[e[1]] || 0) + 1;
    });
    var neighbours = {};   // id -> [{id, kind, dir}] dir: 'out'|'in'
    EDGES.forEach(function (e) {
      (neighbours[e[0]] = neighbours[e[0]] || []).push({ id: e[1], kind: e[2], dir: "out" });
      (neighbours[e[1]] = neighbours[e[1]] || []).push({ id: e[0], kind: e[2], dir: "in" });
    });

    var COLORS = {
      paper: "#4e79a7", toolkit: "#59a14f", dataset: "#f28e2b",
      benchmark: "#e15759", team: "#9467bd", topic: "#17becf",
      venue: "#8c564b", author: "#e377c2", learning: "#7f7f7f",
      guide: "#bcbd22"
    };
    var EDGE_COLORS = {
      cites: "#e15759", authored: "#e8b4d8", coauthor: "#d8d8d8",
      focus: "#b39ddb", works: "#b39ddb", leads: "#b39ddb"
    };

    function lighten(hex) {
      var n = parseInt(hex.slice(1), 16);
      function mix(c) { return Math.round(c + (255 - c) * 0.8); }
      return "rgb(" + mix((n >> 16) & 255) + "," + mix((n >> 8) & 255) +
             "," + mix(n & 255) + ")";
    }
    var DIM_COLORS = {};
    Object.keys(COLORS).forEach(function (k) { DIM_COLORS[k] = lighten(COLORS[k]); });

    // ------------------------------------------------------------- state
    var selected = null;
    var hoverId = null;

    // Highlight set for hover/selection emphasis (ids + edge keys).
    var hlNodes = null, hlEdges = null;
    function computeHighlight() {
      var focus = hoverId || selected;
      hlNodes = null; hlEdges = null;
      if (!focus) return;
      hlNodes = {}; hlEdges = {};
      hlNodes[focus] = true;
      (neighbours[focus] || []).forEach(function (x) {
        hlNodes[x.id] = true;
      });
      EDGES.forEach(function (e, i) {
        if (e[0] === focus || e[1] === focus) hlEdges["e" + i] = true;
      });
    }

    // ------------------------------------------------- graphology + sigma
    var graph = new window.graphology.MultiGraph();
    G.nodes.forEach(function (n) {
      var p = pos[n.id] || [0, 0];
      graph.addNode(n.id, {
        label: label(n),
        x: p[0], y: p[1],
        size: 2.6 + Math.min(13, Math.sqrt(degree[n.id] || 0) * 1.5),
        color: COLORS[n.t] || "#999",
        ntype: n.t
      });
    });
    EDGES.forEach(function (e, i) {
      graph.addEdgeWithKey("e" + i, e[0], e[1], {
        kind: e[2],
        size: e[2] === "cites" ? 0.9 : 0.5,
        color: EDGE_COLORS[e[2]] || "#c3c9d4",
        type: e[2] === "cites" ? "arrow" : "line"
      });
    });

    var stageStyle = getComputedStyle(stage);
    var haloColor = stageStyle.backgroundColor || "#fff";
    var textColor = stageStyle.getPropertyValue("--fg").trim() || "#1d1d1f";
    var sigma = new window.Sigma(graph, stage, {
      renderLabels: true,
      // How many labels show is decided by the rank budget in the node
      // reducer below; sigma's grid only keeps those from colliding.
      labelRenderedSizeThreshold: 1,
      labelDensity: 0.7,
      labelGridCellSize: 120,
      labelSize: 12.5,
      labelColor: { color: "#5a6270" },
      // Labels sit over a dense field of dots and edges: draw each with a
      // halo in the stage's own background colour (dark mode included) so
      // it stays legible, in the page's text colour.
      defaultDrawNodeLabel: function (ctx, data, settings) {
        if (!data.label) return;
        // Long paper titles are cut on the canvas; the panel shows them whole.
        var text = data.label.length > 42 ? data.label.slice(0, 40).replace(/\s+\S*$/, "") + "\u2026" : data.label;
        var size = settings.labelSize;
        ctx.font = "500 " + size + "px " + settings.labelFont;
        var x = data.x + data.size + 4, y = data.y + size / 3;
        ctx.lineJoin = "round";
        ctx.lineWidth = 3.5;
        ctx.strokeStyle = haloColor;
        ctx.strokeText(text, x, y);
        ctx.fillStyle = textColor;
        ctx.fillText(text, x, y);
      },
      defaultNodeColor: "#999",
      defaultEdgeColor: "#c3c9d4",
      minCameraRatio: 0.04,
      maxCameraRatio: 6,
      zIndex: true,
      stagePadding: 30
    });

    // Sigma 3's reducer contract: the return value REPLACES the node's
    // display data — it is not merged with the raw attributes. A
    // partial return therefore drops x/y and sigma throws inside
    // setSetting, killing init before any control is wired. Always
    // start from a copy of `data`.
    // Labels: at the opening zoom only the best-connected nodes carry one
    // (about one per 70 px of stage width), and more appear as the reader
    // zooms in. Labelling every team and every node above a small size
    // piled hundreds of names on top of each other on the large topics.
    var rank = {};
    G.nodes.map(function (n) { return n.id; })
      .sort(function (a, b) { return (degree[b] || 0) - (degree[a] || 0); })
      .forEach(function (id, i) { rank[id] = i; });
    function labelBudget() {
      var k = Math.max(8, Math.min(22, Math.round(stage.clientWidth / 70)));
      return k * Math.max(1, 1.12 / sigma.getCamera().ratio);
    }
    var budget = 0;
    sigma.setSetting("nodeReducer", function (id, data) {
      var out = Object.assign({}, data);
      var n = byId[id];
      var focus = id === selected || id === hoverId;
      if (focus || (n && n.t === "topic" && rank[id] === 0)) out.forceLabel = true;
      // The inspected node's neighbours may be labelled too (sigma's own
      // grid still keeps them from colliding); everything else waits for
      // its rank to come within the zoom-dependent budget.
      else if (!(hlNodes && hlNodes[id]) && rank[id] >= budget) out.label = null;
      if (hlNodes && !hlNodes[id]) {
        out.color = DIM_COLORS[n.t] || "#ddd";
        out.zIndex = 0;
      }
      if (id === selected) { out.size = data.size * 1.3; out.zIndex = 3; }
      else if (id === hoverId) { out.zIndex = 2; }
      return out;
    });
    sigma.setSetting("edgeReducer", function (key, data) {
      var out = Object.assign({}, data);
      if (hlEdges && !hlEdges[key]) {
        out.color = "rgba(196,202,212,0.13)";
        out.zIndex = 0;
      } else if (hlEdges) {
        out.size = data.size * 1.7;
        out.zIndex = 2;
      }
      return out;
    });

    // The list of every node stays as the graph's text alternative (the
    // canvas has none): collapsed under the graph once the graph runs, and
    // opened by the watchdog below if nothing was painted.
    var fallback = document.getElementById("graph-fallback");
    var fbDetails = null;
    if (fallback) {
      fbDetails = document.createElement("details");
      fbDetails.className = "graph-list";
      var sum = document.createElement("summary");
      sum.textContent = t("listToggle", "Show this graph as a list");
      fbDetails.appendChild(sum);
      fallback.parentNode.insertBefore(fbDetails, fallback);
      fbDetails.appendChild(fallback);
    }
    var bar = document.getElementById("graph-bar");
    if (bar) bar.hidden = false;

    // -------------------------------------------------------------- camera
    // In normalized space the slice always sits centred on (0.5, 0.5)
    // and ratio 1 frames it exactly (sigma's own correction fits it
    // to the stage); 1.12 adds a small margin. Smaller ratio = closer.
    function frameAll(animate) {
      if (!G.nodes.length) return;
      var cam = sigma.getCamera();
      var target = { x: 0.5, y: 0.5, ratio: 1.12 };
      if (animate === false) cam.setState(target);
      else cam.animate(target, { duration: 550 });
    }
    frameAll(false);
    budget = labelBudget();
    sigma.refresh();     // the reducers first ran with budget 0
    // Re-run the reducers only when the zoom changes the label budget.
    sigma.getCamera().on("updated", function () {
      var b = labelBudget();
      if (Math.round(b) !== Math.round(budget)) { budget = b; sigma.refresh(); }
    });

    function refresh() {
      computeHighlight();
      sigma.refresh();
    }

    var countsEl = document.getElementById("graph-counts");
    if (countsEl) {
      countsEl.textContent = t("counts", "")
        .replace("{shown}", G.nodes.length)
        .replace("{total}", G.total || G.nodes.length)
        .replace("{edges}", EDGES.length);
    }

    // Legend: what each colour is, with this graph's counts, and what the
    // red arrows are. Citation links come from OpenAlex, which has no
    // reference list yet for many recent papers; say so where they appear.
    if (bar) {
      var types = {}, kinds = {};
      G.nodes.forEach(function (n) { types[n.t] = (types[n.t] || 0) + 1; });
      EDGES.forEach(function (e) { kinds[e[2]] = true; });
      var leg = document.createElement("div");
      leg.className = "g-types g-legend";
      Object.keys(types).sort(function (a, b) { return types[b] - types[a]; })
        .forEach(function (ty) {
          var item = document.createElement("span");
          item.className = "g-type";
          var dot = document.createElement("span");
          dot.className = "g-dot";
          dot.style.background = COLORS[ty] || "#999";
          item.appendChild(dot);
          item.appendChild(document.createTextNode(t("type_" + ty, ty) + " " + types[ty]));
          leg.appendChild(item);
        });
      if (kinds.cites) {
        var cite = document.createElement("span");
        cite.className = "g-type";
        var line = document.createElement("span");
        line.className = "g-line";
        line.style.background = EDGE_COLORS.cites;
        cite.appendChild(line);
        cite.appendChild(document.createTextNode(t("edge_cites", "cites")));
        leg.appendChild(cite);
      }
      bar.appendChild(leg);
      if (kinds.cites && t("coverage", "")) {
        var cov = document.createElement("p");
        cov.className = "g-note g-coverage";
        cov.textContent = t("coverage", "");
        bar.appendChild(cov);
      }
    }

    // Paint watchdog: a successful init is not proof anything was
    // drawn (the normalized-camera bug left every counter green over
    // a white stage). Shortly after load, verify at least one node
    // projects inside the stage; if none does, surface the failure —
    // load note plus the static fallback list — instead of silence.
    setTimeout(function () {
      try {
        if (!G.nodes.length) return;
        var w = stage.clientWidth, h = stage.clientHeight, inside = 0;
        for (var i = 0; i < G.nodes.length; i++) {
          var p = pos[G.nodes[i].id];
          var vp = sigma.graphToViewport({ x: p[0], y: p[1] });
          if (vp.x >= -60 && vp.x <= w + 60 && vp.y >= -60 && vp.y <= h + 60) {
            inside++;
            break;
          }
        }
        if (!inside) {
          if (window.console) {
            console.error("graph: no node projects into the viewport; " +
                          "showing the fallback list");
          }
          showLoadNote();
          if (fbDetails) fbDetails.open = true;
        }
      } catch (e) { /* the watchdog must never break the page */ }
    }, 900);

    // ---------------------------------------------------------- detail panel
    var panel = document.getElementById("graph-panel");

    function metaRows(n) {
      var m = n.m || {};
      var rows = [];
      function row(k, v) { if (v) rows.push([t(k, k), v]); }
      if (n.y) row("mYear", String(n.y));
      if (m.title) row("mTitle", m.title);
      if (m.venue) row("mVenue", m.venue);
      if (m.institution) row("mInstitution", m.institution + (m.city ? ", " + m.city : "") + (m.country ? ", " + m.country : ""));
      if (m.pi) row("mPi", m.pi.join(", "));
      if (m.language) row("mLanguage", m.language);
      if (m.license) row("mLicense", m.license);
      if (m.stars != null) row("mStars", String(m.stars));
      if (m.modality) row("mModality", m.modality);
      if (m.type) row("mKind", m.type);
      if (m.papers) row("mPapersHere", String(m.papers));
      if (m.count) row("mCount", String(m.count));
      if (m.openalex) rows.push(["OpenAlex", m.openalex]);
      return rows;
    }

    function showPanel(id) {
      var n = byId[id];
      if (!panel || !n) return;
      document.getElementById("gp-type").textContent = t("type_" + n.t, n.t);
      document.getElementById("gp-type").style.background = COLORS[n.t] || "#999";
      /* Badge text contrast (11px, needs 4.5:1): black on every type
         colour is >=4.6:1 except venue #8c564b (3.6:1), which takes
         white (5.9:1). Set every time so a venue's white cannot leak
         onto the next node. styles.css defaults .gp-type to black. */
      document.getElementById("gp-type").style.color = n.t === "venue" ? "#fff" : "#000";
      document.getElementById("gp-name").textContent = label(n);
      var meta = document.getElementById("gp-meta");
      meta.innerHTML = "";
      metaRows(n).forEach(function (r) {
        var dt = document.createElement("dt"); dt.textContent = r[0];
        var dd = document.createElement("dd"); dd.textContent = r[1];
        meta.appendChild(dt); meta.appendChild(dd);
      });
      // Neighbours grouped by edge kind, each a jump link.
      var groups = {};
      (neighbours[id] || []).forEach(function (x) {
        (groups[x.kind] = groups[x.kind] || []).push(x);
      });
      var wrap = document.getElementById("gp-neighbours");
      wrap.innerHTML = "";
      Object.keys(groups).sort().forEach(function (kind) {
        var h = document.createElement("h4");
        h.textContent = t("edge_" + kind, kind) + " · " + groups[kind].length;
        wrap.appendChild(h);
        var ul = document.createElement("ul");
        groups[kind].slice(0, 40).forEach(function (x) {
          var li = document.createElement("li");
          var a = document.createElement("a");
          a.href = "#";
          a.textContent = label(byId[x.id]);
          a.addEventListener("click", function (ev) {
            ev.preventDefault();
            focusNode(x.id);
          });
          li.appendChild(a);
          ul.appendChild(li);
        });
        if (groups[kind].length > 40) {
          var more = document.createElement("li");
          more.textContent = "… +" + (groups[kind].length - 40);
          ul.appendChild(more);
        }
        wrap.appendChild(ul);
      });
      var open = document.getElementById("gp-open");
      if (n.href) {
        open.hidden = false;
        open.href = /^https?:/.test(n.href) ? n.href
          : new URL(n.href, new URL(ROOT, window.location.href)).href;
        open.target = /^https?:/.test(n.href) ? "_blank" : "";
        open.rel = "noopener";
      } else {
        open.hidden = true;
      }
      panel.hidden = false;
    }

    function focusNode(id) {
      selected = id;
      refresh();
      showPanel(id);
      // Fly to a window around the node (never zoom back out). The
      // target is the node's NORMALIZED position; ratio 0.35 shows
      // roughly the node's third of the slice around it.
      var p = pos[id];
      if (p) {
        var cam = sigma.getCamera();
        var ratio = Math.min(cam.ratio, 0.35);
        var target = toNorm(p);
        target.ratio = ratio;
        cam.animate(target, { duration: 550 });
      }
    }

    sigma.on("clickNode", function (ev) {
      focusNode(ev.node);
    });
    sigma.on("clickStage", function () {
      selected = null;
      if (panel) panel.hidden = true;
      refresh();
    });
    sigma.on("enterNode", function (ev) {
      hoverId = ev.node;
      stage.style.cursor = "pointer";
      refresh();
    });
    sigma.on("leaveNode", function () {
      hoverId = null;
      stage.style.cursor = "";
      refresh();
    });

    // ------------------------------------------------------------- controls
    var closeBtn = document.getElementById("gp-close");
    if (closeBtn) closeBtn.addEventListener("click", function () {
      panel.hidden = true; selected = null; refresh();
    });
    var resetBtn = document.getElementById("graph-reset");
    if (resetBtn) resetBtn.addEventListener("click", function () {
      selected = null; hoverId = null;
      if (panel) panel.hidden = true;
      refresh();
      frameAll(true);
    });

    // Search: datalist over this slice's node labels. Matching is
    // case-insensitive, and same-label nodes (LoDoPaB-CT the paper vs
    // the dataset, Medical Segmentation Decathlon dataset vs
    // benchmark, the two Incept-net papers) get disambiguated options
    // -- "LoDoPaB-CT (Paper \u00b7 2021)" -- so every node is reachable
    // from the list. Typing the bare shared label and pressing Enter
    // repeatedly cycles through its nodes in slice order.
    var search = document.getElementById("graph-search");
    var list = document.getElementById("graph-search-list");
    if (search && list) {
      var byLabel = {};   // lower-cased label -> [node ids]
      function addLabel(text, id) {
        if (!text) return;
        var key = text.trim().toLowerCase();
        var ids = byLabel[key] || (byLabel[key] = []);
        if (ids.indexOf(id) === -1) ids.push(id);
      }
      G.nodes.forEach(function (n) {
        addLabel(label(n), n.id);
        addLabel(n.l, n.id);
        addLabel(n.lz, n.id);
      });
      var usedOption = {};
      G.nodes.forEach(function (n) {
        var text = label(n);
        if ((byLabel[text.trim().toLowerCase()] || []).length > 1) {
          var bits = [t("type_" + n.t, n.t)];
          if (n.y) bits.push(String(n.y));
          text = text + " (" + bits.join(" \u00b7 ") + ")";
          if (usedOption[text.toLowerCase()] && n.m && n.m.title) {
            text = label(n) + " (" + bits.join(" \u00b7 ") + " \u00b7 " +
              n.m.title + ")";
          }
          if (usedOption[text.toLowerCase()]) {
            text = text + " [" + n.id + "]";
          }
        }
        usedOption[text.toLowerCase()] = n.id;
        var o = document.createElement("option");
        o.value = text;
        list.appendChild(o);
        addLabel(text, n.id);
      });
      var cycleKey = null, cycleAt = -1, enterHandledAt = 0;
      function resolveSearch() {
        var key = search.value.trim().toLowerCase();
        var ids = byLabel[key];
        if (!ids || !ids.length) return;
        if (ids.length === 1) {
          cycleKey = null; cycleAt = -1;
          focusNode(ids[0]);
          return;
        }
        cycleAt = (cycleKey === key) ? (cycleAt + 1) % ids.length : 0;
        cycleKey = key;
        focusNode(ids[cycleAt]);
      }
      search.addEventListener("change", function () {
        // Enter already resolved this value; the change event that
        // follows it must not cycle a second time.
        if (Date.now() - enterHandledAt < 300) return;
        resolveSearch();
      });
      search.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") {
          enterHandledAt = Date.now();
          resolveSearch();
        }
      });
    }
  }
})();
