// SunBack Live card (25-Dec-2026): Live's power flow picture on a Home Assistant dashboard, drawn from the SunBack
// integration's own sensors. The integration loads this file with Home Assistant's pages, so there's nothing to add
// by hand: Edit dashboard > Add card > SunBack Live, or
//   type: custom:sunback-live-card
//   entry_id: <optional, for more than one SunBack account>
// The drawing is an exact copy of Live's (flowSvg in web/app.js, copied by scripts/ha_card.py; ha_card_test.ts checks
// they match). It only reads the sensors Home Assistant already has, so it never asks SunBack for anything.
(function () {
  "use strict";
  if (customElements.get("sunback-live-card")) return;

  // ---- What Live's drawing uses from the app, as the app has them ----
  function pw(w){ w = Math.round(w || 0); return w < 1000 ? w + " W" : (w / 1000).toFixed(2) + " kW"; }
  var GRID_BALANCE_W = 50;
  function gridBalancing(d){ return d.grid > 0 && d.grid < GRID_BALANCE_W; }
  // The app names each input from the member's array directions; Home Assistant doesn't have them
  function arrayShort(n){ return "PV" + n; }
  // pv_inputs: the solar inputs in use, set before each drawing (inUse below)
  var inverter = null;

  // ---- Live's drawing: copied from web/app.js by scripts/ha_card.py; don't edit here ----
  function flowSvg(d){
    var SUN = "#F2B705", BAT = "#6FD49A", EXP = "#5BB0D6", IMP = "#F0955F", HOME = "#FFFFFF", MUTED = "#C9D4E6";
    function line(x1, y1, x2, y2, col, on){
      var s = '<line x1="' + x1 + '" y1="' + y1 + '" x2="' + x2 + '" y2="' + y2 + '" stroke="' + col + '" stroke-opacity=".25" stroke-width="4" stroke-linecap="round"/>';
      if (!on) return s;
      s += '<line class="sbflow" x1="' + x1 + '" y1="' + y1 + '" x2="' + x2 + '" y2="' + y2 + '" stroke="' + col + '" stroke-width="4" stroke-linecap="round"/>';
      var dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy); dx /= L; dy /= L;
      var mx = (x1 + x2) / 2, my = (y1 + y2) / 2, px = -dy, py = dx;
      var pts = [[mx + dx * 8, my + dy * 8], [mx - dx * 6 + px * 8, my - dy * 6 + py * 8], [mx - dx * 6 - px * 8, my - dy * 6 - py * 8]].map(function(p){ return p[0].toFixed(1) + "," + p[1].toFixed(1); }).join(" ");
      return s + '<polygon points="' + pts + '" fill="' + col + '" stroke="#1C2B4A" stroke-width="2" stroke-linejoin="round"/>';
    }
    var solarOn = d.pv > 0, battIn = d.battDir === "in" && d.batt > 0, battOut = d.battDir === "out" && d.batt > 0;
    // Under 50 W either way the inverter is just balancing the grid around zero: shown as about 0 W, with the real reading beside it
    var bal = gridBalancing(d), exp = !bal && d.gridDir === "exp" && d.grid > 0, imp = !bal && d.gridDir === "imp" && d.grid > 0, gcol = imp ? IMP : EXP;
    var s = '<svg viewBox="0 0 350 350" aria-hidden="true">';
    s += line(175, 78, 175, 138, SUN, solarOn);
    s += battOut ? line(82, 162, 153, 162, BAT, true) : line(153, 162, 82, 162, BAT, battIn);
    s += imp ? line(268, 162, 197, 162, IMP, true) : line(197, 162, 268, 162, EXP, exp);
    s += line(175, 186, 175, 240, HOME, d.load > 0);
    s += '<circle cx="175" cy="48" r="28" fill="' + (solarOn ? SUN : "#2B4170") + '"/>';
    s += solarOn ? '<g transform="translate(161 34) scale(1.17)" fill="none" stroke="#2A2000" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></g>'
      : '<g transform="translate(162 35) scale(1.08)" fill="none" stroke="' + MUTED + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></g>';
    s += '<text x="216" y="40" font-size="13" fill="' + MUTED + '">Solar</text><text x="216" y="62" font-size="20" font-weight="700" fill="#fff">' + pw(d.pv) + '</text>';
    // Each solar input (string), when the inverter has more than one
    // Only the solar inputs actually in use: a second input with nothing wired to it isn't shown
    var used = inverter && inverter.pv_inputs ? inverter.pv_inputs : (d.strings || []).length;
    if (d.strings && d.strings.length > 1 && used > 1){
      // A small bar for each input, so they can be compared at a glance; amber if one is unusually low
      var mx = Math.max.apply(null, d.strings.map(function(x){ return x.w; })) || 1;
      d.strings.slice(0, 4).forEach(function(x, i){
        var yy = 76 + i * 15, low = d.stringLow === x.n, col = low ? "#F0955F" : SUN, w = Math.max(2, x.w / mx * 56);
        s += '<text x="216" y="' + (yy + 4) + '" font-size="11" fill="' + (low ? col : MUTED) + '">' + arrayShort(x.n) + '</text>';
        s += '<rect x="240" y="' + (yy - 5) + '" width="56" height="7" rx="3.5" fill="#33476E"/><rect x="240" y="' + (yy - 5) + '" width="' + w.toFixed(1) + '" height="7" rx="3.5" fill="' + col + '"/>';
        s += '<text x="302" y="' + (yy + 4) + '" font-size="11" fill="' + (low ? col : "#fff") + '">' + pw(x.w) + '</text>';
      });
    }
    s += '<rect x="153" y="140" width="44" height="44" rx="12" fill="#fff"/><g transform="translate(163 150)" fill="none" stroke="#1C2B4A" stroke-width="2" stroke-linecap="round"><rect x="2" y="2" width="20" height="20" rx="4"/><path d="M6 12c1.6-3 3.4-3 5 0s3.4 3 5 0"/></g>';
    s += '<rect x="25" y="135" width="54" height="54" rx="15" fill="none" stroke="' + BAT + '" stroke-width="2"/><g transform="translate(40 150)" fill="none" stroke="' + BAT + '" stroke-width="2" stroke-linecap="round"><rect x="6" y="4" width="12" height="18" rx="2"/><path d="M10 2h4M9 14h6M9 18h6"/></g>';
    s += '<text x="52" y="210" text-anchor="middle" font-size="13" fill="' + MUTED + '">Battery' + (d.soc != null ? " " + Math.round(d.soc) + "%" : "") + '</text><text x="52" y="229" text-anchor="middle" font-size="16" font-weight="700" fill="#fff">' + pw(d.batt) + '</text><text x="52" y="246" text-anchor="middle" font-size="12" fill="' + MUTED + '">' + (battIn ? "Charging" : battOut ? "Powering home" : "Resting") + '</text>';
    s += '<rect x="271" y="135" width="54" height="54" rx="15" fill="none" stroke="' + gcol + '" stroke-width="2"/><g transform="translate(286 150)" fill="none" stroke="' + gcol + '" stroke-width="2" stroke-linecap="round"><path d="M12 2L7 22M12 2l5 20M8.5 8h7M7 14h10"/></g>';
    s += '<text x="298" y="210" text-anchor="middle" font-size="13" fill="' + MUTED + '">Grid</text><text x="298" y="229" text-anchor="middle" font-size="16" font-weight="700" fill="#fff">' + (bal ? "about 0 W" : pw(d.grid)) + '</text><text x="298" y="246" text-anchor="middle" font-size="12" fill="' + MUTED + '">' + (bal ? "Balancing: " + pw(d.grid) : exp ? "Exporting" : imp ? "Importing" : "Idle") + '</text>';
    s += '<circle cx="175" cy="270" r="28" fill="#fff"/><g transform="translate(162 257) scale(1.08)" fill="none" stroke="#1C2B4A" stroke-width="2" stroke-linejoin="round"><path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/></g>';
    s += '<text x="175" y="319" text-anchor="middle" font-size="13" fill="' + MUTED + '">Home using</text><text x="175" y="341" text-anchor="middle" font-size="20" font-weight="700" fill="#fff">' + pw(d.load) + '</text>';
    return s + "</svg>";
  }
  // ---- end of Live's drawing ----

  // The integration's sensors this uses, by their key (each sensor's translation_key)
  var KEYS = ["solar_power", "house_power", "battery_level", "battery_power", "grid_import", "grid_export", "pv1_power", "pv2_power"];

  // The SunBack sensors of one config entry (the given one, else the first account found), by key; never a mix of two
  function sensorsOf(hass, entryId){
    var found = {}, entry = entryId || null, ents = hass.entities || {};
    Object.keys(ents).sort().forEach(function(eid){
      var e = ents[eid];
      if (!e || e.platform !== "sunback" || KEYS.indexOf(e.translation_key) < 0) return;
      var dev = e.device_id && hass.devices ? hass.devices[e.device_id] : null, entries = (dev && dev.config_entries) || [];
      if (entry && entries.indexOf(entry) < 0) return;
      if (!entry) entry = entries[0] || null;
      found[e.translation_key] = eid;
    });
    return found;
  }

  // A sensor's figure (kW or %), or null when it's missing, unknown or unavailable
  function num(hass, eid){
    var st = eid && hass.states[eid], v = st ? parseFloat(st.state) : NaN;
    return isNaN(v) ? null : v;
  }

  // An input is in use once it has made power (remembered, so the bars still show at night, as Live's do)
  function inUse(eid, w){
    var k = "sunback-pv-used:" + eid, seen = false;
    try { seen = localStorage.getItem(k) === "1"; } catch (e) {}
    if (!seen && w > 0){ seen = true; try { localStorage.setItem(k, "1"); } catch (e) {} }
    return seen;
  }

  class SunBackLiveCard extends HTMLElement {
    setConfig(config){
      this._entry = (config && config.entry_id) || null;
      this._ents = null; this._map = null; this._last = null;
    }
    getCardSize(){ return 7; }
    getGridOptions(){ return { columns: 12, rows: 7, min_rows: 4 }; }
    static getStubConfig(){ return {}; }

    set hass(hass){
      // Which sensors are SunBack's: worked out again only when Home Assistant's list of entities changes
      if (this._ents !== hass.entities){ this._ents = hass.entities; this._map = sensorsOf(hass, this._entry); }
      var m = this._map, n = function(k){ return num(hass, m[k]); }, w = function(v){ return Math.abs(v || 0) * 1000; };
      var d = null;
      if (m.solar_power){
        var batt = n("battery_power") || 0, imp = n("grid_import") || 0, exp = n("grid_export") || 0, strings = [], used = 0;
        [1, 2].forEach(function(i){
          var v = n("pv" + i + "_power");
          if (v == null) return;
          strings.push({ n: i, w: w(v) });
          if (inUse(m["pv" + i + "_power"], w(v))) used++;
        });
        d = {
          pv: w(n("solar_power")), load: w(n("house_power")), soc: n("battery_level"),
          // battery_power is below 0 while charging
          batt: w(batt), battDir: batt < 0 ? "in" : batt > 0 ? "out" : null,
          grid: w(imp > 0 ? imp : exp), gridDir: imp > 0 ? "imp" : exp > 0 ? "exp" : null,
          strings: strings, used: used
        };
      }
      // Drawn again only when a figure changes
      var key = JSON.stringify(d);
      if (key === this._last) return;
      this._last = key;
      if (!this.shadowRoot){
        this.attachShadow({ mode: "open" });
        // As Live's card (web/index.html .flow-card and .sbflow)
        this.shadowRoot.innerHTML = "<style>" +
          ":host{display:block;height:100%}" +
          "ha-card{background:#1C2B4A;color:#fff;border-radius:18px;overflow:hidden;height:100%;display:flex;align-items:center;justify-content:center;box-sizing:border-box}" +
          "svg{display:block;width:100%;height:100%;max-height:100%;font-family:inherit}" +
          ".sbflow{stroke-dasharray:3px 9px;stroke-dashoffset:0px;animation:sbflow .9s linear infinite}" +
          "@keyframes sbflow{from{stroke-dashoffset:0px}to{stroke-dashoffset:-12px}}" +
          "@media (prefers-reduced-motion: reduce){.sbflow{animation:none}}" +
          "p{margin:0;padding:24px 16px;color:#C9D4E6}" +
          "</style><ha-card></ha-card>";
      }
      var card = this.shadowRoot.querySelector("ha-card");
      if (!d){ card.innerHTML = "<p>SunBack’s sensors weren’t found. Set up the SunBack integration first" + (this._entry ? ", or check the card’s entry_id" : "") + ".</p>"; return; }
      // At least 1: Live reads 0 as "not known" and would show every input
      inverter = { pv_inputs: Math.max(1, d.used) };
      card.innerHTML = flowSvg(d);
    }
  }

  customElements.define("sunback-live-card", SunBackLiveCard);
  window.customCards = window.customCards || [];
  window.customCards.push({ type: "sunback-live-card", name: "SunBack Live", description: "SunBack’s Live picture: solar, battery, grid and home, from the SunBack integration", preview: true });
})();
