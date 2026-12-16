/* Phone drawer and the "/" search shortcut for the standalone pages.
   The colour theme is NOT handled here: page.html wires it in an inline head
   script, and a second listener would toggle the theme twice per click. */
(function () {
  var menu = document.getElementById("menu"),
      nav = document.getElementById("tabs"),
      scrim = document.getElementById("scrim"),
      closeBtn = document.getElementById("drawer-close"),
      main = document.getElementById("main"),
      footer = document.querySelector("footer"),
      bar = document.querySelector("header .bar"),
      skip = document.querySelector(".skip");
  var mq = window.matchMedia ? window.matchMedia("(max-width: 860px)") : null;
  /* A {drawer:1} history entry is on the stack for this open. Opening pushes
     one so Back closes the drawer instead of leaving the page; dismissing
     pops it again with history.back() so no extra entry is left behind. */
  var pushed = false;

  function setInert(on) {
    if (main) main.inert = on;
    if (footer) footer.inert = on;
    if (bar) bar.inert = on;
    if (skip) skip.inert = on;
  }

  /* Closed on a phone, the drawer is only translated off-screen: its
     links and buttons stayed in the Tab order and the accessibility
     tree. Inert it then; on desktop the same nav is the tab row and
     must stay live. (styles.css also visibility-hides it, for engines
     without inert.) Keep in sync with the copy in web/index.html. */
  function syncNavInert() {
    if (nav) nav.inert = !!(mq && mq.matches &&
      !document.body.classList.contains("drawer-open"));
  }

  /* The drawer is a modal on phones: while it is open, Tab must cycle
     inside it (main/footer/bar are inert, but the skip link and the
     browser chrome were still reachable). */
  function trapTab(e) {
    if (!document.body.classList.contains("drawer-open")) return;
    var items = Array.prototype.filter.call(
      nav.querySelectorAll("a[href], button"),
      function (el) {
        return el.tabIndex >= 0 && !el.disabled &&
          getComputedStyle(el).display !== "none" &&
          getComputedStyle(el).visibility !== "hidden";
      });
    if (!items.length) return;
    var first = items[0], last = items[items.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault(); last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault(); first.focus();
    } else if (items.indexOf(document.activeElement) === -1) {
      e.preventDefault(); first.focus();
    }
  }

  function set(open, opts) {
    opts = opts || {};
    var wasOpen = document.body.classList.contains("drawer-open");
    if (open === wasOpen) return;
    document.body.classList.toggle("drawer-open", open);
    syncNavInert();
    if (menu) menu.setAttribute("aria-expanded", String(open));
    if (scrim) scrim.hidden = !open;
    setInert(open);
    if (open) {
      try { history.pushState({ drawer: 1 }, ""); pushed = true; } catch (e) { pushed = false; }
      if (closeBtn) closeBtn.focus();
    } else {
      if (menu && !opts.noFocus && mq && mq.matches) menu.focus();
      /* viaLink: a drawer link is navigating away; the marker is already
         cleared by clearMarker, so there is nothing to pop. fromPop: this
         close IS the popstate for a Back press, so do not go back again. */
      if (!opts.fromPop && !opts.viaLink && pushed && history.state && history.state.drawer) {
        pushed = false;
        try { history.back(); } catch (e) {}
      } else {
        pushed = false;
      }
    }
  }

  /* A {drawer:1} entry can outlive the drawer: pressing Forward restores
     one while the drawer is closed, and a refresh lands on one. The
     marker is meaningless then, and a later re-open + Back would mistake
     it for a stale popstate and refuse to close. Drop it whenever the
     drawer is closed. */
  function dropStaleMarker() {
    if (document.body.classList.contains("drawer-open")) return;
    if (history.state && history.state.drawer) {
      try { history.replaceState(null, ""); } catch (e) {}
    }
  }

  /* Back (or a swipe-back) closes the drawer instead of leaving the page.
     If the current entry is still a drawer entry, this popstate is stale —
     a back() we issued earlier firing after a re-open — so ignore it.
     If the drawer is closed, a Forward may have restored a drawer entry;
     drop that stale marker instead. */
  window.addEventListener("popstate", function () {
    if (!document.body.classList.contains("drawer-open")) { dropStaleMarker(); return; }
    if (history.state && history.state.drawer) return;
    set(false, { fromPop: true });
  });

  /* Clear a stale marker left by a Forward or a refresh, if any. */
  dropStaleMarker();

  /* A drawer link navigates away: drop the {drawer:1} marker first so Back
     from the new page does not restore a stale drawer state. */
  function clearMarker() {
    if (!pushed) return;
    try { history.replaceState(null, ""); } catch (e) {}
    pushed = false;
  }

  if (menu) menu.addEventListener("click", function () { set(!document.body.classList.contains("drawer-open")); });
  if (scrim) scrim.addEventListener("click", function () { set(false); });
  if (closeBtn) closeBtn.addEventListener("click", function (e) { e.stopPropagation(); set(false); });
  /* A drawer link navigates away. For an in-site link, replace the drawer
     history entry with the destination (location.replace) so Back from
     the new page returns here, not to the drawer entry: clearMarker's
     replaceState only clears the marker and leaves the entry behind,
     which cost an extra Back press. A link to the current page is just
     a close. Modified/middle clicks and external links keep the default. */
  function goLink(a, e) {
    if (!a || !a.href) return;
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey ||
        (e.button !== undefined && e.button !== 0) ||
        a.target === "_blank" || a.hostname !== location.hostname) {
      clearMarker(); set(false, { viaLink: true }); return;
    }
    e.preventDefault();
    if (a.href.split("#")[0] === location.href.split("#")[0]) { set(false); return; }
    if (pushed) {
      set(false, { viaLink: true });
      try { location.replace(a.href); } catch (err) { location.href = a.href; }
    } else {
      set(false, { viaLink: true });
      location.href = a.href;
    }
  }
  if (nav) nav.addEventListener("click", function (e) {
    var a = e.target.closest ? e.target.closest("a") : null;
    if (a) goLink(a, e);
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") set(false);
    else if (e.key === "Tab") trapTab(e);
  });
  /* Crossing to desktop width with the drawer open used to strand the
     page: menu and close button are display:none there, the scrim is
     gone, but main/footer/bar stayed inert. Close it instead. */
  function onViewportChange() {
    if (mq && !mq.matches && document.body.classList.contains("drawer-open")) {
      set(false, { noFocus: true });
    }
    syncNavInert();
  }
  if (mq && mq.addEventListener) mq.addEventListener("change", onViewportChange);
  window.addEventListener("resize", onViewportChange);
  syncNavInert();
  /* "/" jumps to the search box, as on the homepage. */
  var gq = document.getElementById("gq");
  document.addEventListener("keydown", function (e) {
    var t = e.target && e.target.tagName;
    if (gq && e.key === "/" && t !== "INPUT" && t !== "TEXTAREA" && !e.metaKey && !e.ctrlKey) {
      e.preventDefault(); gq.focus();
    }
  });
})();
