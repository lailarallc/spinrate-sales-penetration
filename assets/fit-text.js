/**
 * fit-text.js: keep every chart's title and labels inside its chart.
 *
 * Owner ruling 2026-12-12: a cut-off title, axis label or data label is a
 * failure at any width. The figures are built on the server, which does not
 * know how wide the chart will be, so the fit is checked here, after Plotly
 * draws, against the chart's real width:
 *
 * 1. Title wider than the chart: break it onto two lines at the space (or
 *    arrow) nearest its middle, and give it the extra top margin.
 * 2. Quadrant corner labels (paper-positioned annotations without arrows)
 *    that overlap each other or run past the chart: pin the left-hand ones
 *    to the left edge and the right-hand ones to the right edge.
 * 3. A bottom legend that runs into the x-axis title row (the axis title and
 *    the quadrant names set under the plot): move it below that row and
 *    grow the bottom margin to match.
 *
 * Where everything already fits (desktop widths) nothing changes. A new
 * figure (new filter) brings the server's title and labels back; on a
 * window resize this script puts back what it changed, then checks again.
 */
(function () {
    var PAD = 4;

    function box(el) {
        return el.getBoundingClientRect();
    }

    function overlaps(a, b) {
        return Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 &&
            Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1;
    }

    function splitTitle(text) {
        if (text.indexOf("<br>") !== -1) return null;
        var mid = text.length / 2;
        var best = -1;
        for (var i = 0; i < text.length; i++) {
            if (text[i] === " " && (best === -1 || Math.abs(i - mid) < Math.abs(best - mid))) {
                best = i;
            }
        }
        if (best === -1) return null;
        return text.slice(0, best) + "<br>" + text.slice(best + 1);
    }

    function fit(gd) {
        if (!gd._fullLayout || gd._fitting) return;
        var svg = gd.querySelector("svg.main-svg");
        if (!svg) return;
        var R = box(svg);
        if (R.width === 0) return; // hidden tab: checked again when shown
        // A chart drawn while hidden, or before a resize, was fitted at
        // another width: put the server's layout back and fit again.
        var w = Math.round(R.width);
        if (gd._fitW !== undefined && gd._fitW !== w && gd._fitOrig) {
            gd._fitW = w;
            restore(gd);
            return;
        }
        gd._fitW = w;
        var update = {};

        // 1. Title.
        var title = gd.querySelector(".g-gtitle .gtitle");
        var lay = gd.layout || {};
        var tText = lay.title && (typeof lay.title === "string" ? lay.title : lay.title.text);
        if (title && tText) {
            var tb = box(title);
            if (tb.left < R.left + PAD || tb.right > R.right - PAD) {
                var split = splitTitle(tText);
                if (split) {
                    update["title.text"] = split;
                    var m = (gd._fullLayout.margin || {}).t || 60;
                    update["margin.t"] = m + 26;
                }
            }
        }

        // 2. Corner labels.
        var anns = (lay.annotations || []);
        var nodes = gd.querySelectorAll(".annotation");
        var corner = [];
        anns.forEach(function (a, i) {
            if (a.xref === "paper" && a.yref === "paper" && !a.showarrow && nodes[i]) {
                corner.push({ i: i, a: a, b: box(nodes[i]) });
            }
        });
        var bad = corner.some(function (c, k) {
            if (c.b.left < R.left || c.b.right > R.right) return true;
            return corner.some(function (d, j) { return j !== k && overlaps(c.b, d.b); });
        });
        if (bad) {
            corner.forEach(function (c) {
                if (c.a.x < 0.5 && c.a.xanchor !== "left") {
                    update["annotations[" + c.i + "].x"] = 0.01;
                    update["annotations[" + c.i + "].xanchor"] = "left";
                } else if (c.a.x > 0.5 && c.a.xanchor !== "right") {
                    update["annotations[" + c.i + "].x"] = 0.99;
                    update["annotations[" + c.i + "].xanchor"] = "right";
                }
            });
        }

        // 3. Legend against the x-axis title row (the "ACV%" title and any
        // label set under the plot, such as the bottom quadrant names).
        var leg = gd.querySelector(".legend");
        var size = gd._fullLayout._size;
        var fl = gd._fullLayout.legend;
        if (leg && size && fl && typeof fl.y === "number" && fl.y < 0) {
            var plotBottom = R.top + size.t + size.h;
            var row = [].slice.call(gd.querySelectorAll(".g-xtitle .xtitle, .annotation .annotation-text-g"))
                .map(box)
                .filter(function (b) { return b.width > 0 && b.top >= plotBottom - 1; });
            // Compare with what each legend entry draws (its text and
            // symbol), not the legend's or an entry's box, which span empty
            // space too (entries have a fixed width).
            var items = [].slice.call(leg.querySelectorAll(".legendtext, .legendpoints")).map(box);
            var hit = row.filter(function (r) {
                return items.some(function (b) { return overlaps(b, r); });
            });
            if (hit.length) {
                var lb = box(leg);
                var rowBottom = Math.max.apply(null, row.map(function (r) { return r.bottom; }));
                var dy = Math.ceil(rowBottom + 6 - lb.top);
                var below = -fl.y * size.h + dy;  // legend top, px under the plot
                update["margin.b"] = gd._fullLayout.margin.b + dy;
                update["legend.y"] = -below / (size.h - dy);
            }
        }

        if (Object.keys(update).length && window.Plotly) {
            gd._fitPasses = (gd._fitPasses || 0) + 1;
            if (gd._fitPasses > 3) return;  // never loop
            // Remember what the server drew, so a resize can put it back.
            var orig = gd._fitOrig || {};
            Object.keys(update).forEach(function (k) {
                if (!(k in orig)) {
                    orig[k] = k === "margin.t" ? gd._fullLayout.margin.t
                        : k === "margin.b" ? gd._fullLayout.margin.b
                        : k === "legend.y" ? gd._fullLayout.legend.y
                        : k === "title.text" ? tText
                        : getPath(lay, k);
                }
            });
            gd._fitOrig = orig;
            gd._fitting = true;
            window.Plotly.relayout(gd, update).then(function () {
                gd._fitting = false;
            }, function () {
                gd._fitting = false;
            });
        }
    }

    function getPath(obj, path) {
        var parts = path.replace(/\[(\d+)\]/g, ".$1").split(".");
        for (var i = 0; i < parts.length && obj != null; i++) obj = obj[parts[i]];
        return obj === undefined ? null : obj;
    }

    function restore(gd) {
        if (!gd._fitOrig || !window.Plotly) return;
        var orig = gd._fitOrig;
        gd._fitOrig = null;
        gd._fitPasses = 0;
        gd._fitting = true;
        window.Plotly.relayout(gd, orig).then(function () {
            gd._fitting = false;
            fit(gd);
        }, function () {
            gd._fitting = false;
        });
    }

    function hook(gd) {
        if (gd._fitHooked || !gd.on) return;
        gd._fitHooked = true;
        gd.on("plotly_afterplot", function () {
            fit(gd);
        });
        // A new figure from the server replaces everything this script changed.
        gd.on("plotly_react", function () {
            gd._fitOrig = null;
            gd._fitPasses = 0;
        });
        fit(gd);
    }

    function scan() {
        document.querySelectorAll(".js-plotly-plot").forEach(function (gd) {
            hook(gd);
            fit(gd);
        });
    }

    var queued = false;
    function scanSoon() {
        if (queued) return;
        queued = true;
        window.requestAnimationFrame(function () {
            queued = false;
            scan();
        });
    }

    // Charts are drawn by Dash callbacks and shown by tab switches, so look
    // again whenever the page changes (batched to one check per frame).
    function start() {
        new MutationObserver(scanSoon).observe(document.body || document.documentElement, {
            childList: true,
            subtree: true,
            attributes: true,
            attributeFilter: ["style", "class"],
        });
        scanSoon();
    }
    if (document.body) {
        start();
    } else {
        document.addEventListener("DOMContentLoaded", start);
    }
    window.addEventListener("resize", function () {
        document.querySelectorAll(".js-plotly-plot").forEach(restore);
        scanSoon();
    });
    if (document.fonts && document.fonts.ready) {
        document.fonts.ready.then(scan);
    }
})();
