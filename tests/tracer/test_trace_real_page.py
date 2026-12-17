"""The automatic tracer on the traits of real pages of the graph websites (ui\\trace_auto.py: find_plot's second
background, plot_with's own background of the graph, tick_fit's grid from 30 Hz or to 15 kHz and its grid of few
lines, read_hz's second read from higher up, read_db's parts with the grid line in their middle, heavy_fit, and for
small or JPEG pictures votes' labels without their "k", db_fit's one wrong value at several rows, SMALL_GRID,
read_db's last reads with the edges made stronger, narrow_err, plot_with's rows kept, drawn_labels,
uniform_rows' second look), on
look-alikes (helpers.website_graph; no picture of a real website is kept here). The true words of each look-alike
stand in for Windows' text reader.

What is held: each trait made the tracer refuse real pages of six websites (9 of 24 pages were read before these
rules, all 24 after them, 2026-12-16); its look-alike here is refused without the rule and read within 0.5 dB with it."""
import numpy as np

from helpers.website_graph import TICKS, as_rgb, truth_reader, website_graph
from ui import trace_auto, trace_core

COVERS = ("ui.trace_auto", "ui.trace_core")
NO_WORDS = lambda rgb: []  # noqa: E731  (an ocr_words that reads nothing: the stand-in gives the words)
# (a real page: the page #fafafa or #f9f9f9, the graph white, the grid's lines light gray)
PAGE = {"page": True, "background": "#fafafa", "graph_fill": "#ffffff", "grid": ("#f0f0f0", "#f7f7f7")}
PALE_PAGE = {"page": True, "background": "#f9f9f9", "graph_fill": "#ffffff", "grid": ("#f8f8f8", "#f6f6f6")}
ONE_WEBSITE = [30, 50, 80, 150, 300, 500, 800, 1500, 3000, 5000, 8000, 15000]  # (its lines at every size)
SMALL_GRAPH = [20, 30, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 15000, 20000]  # (a graph about 700 px wide)


def _read(monkeypatch, w, **kw):
    """(the largest error in dB or None, the names of the checks that failed) of website_graph(plot_w=w, **kw)."""
    img, truth = website_graph(plot_w=w, **kw)
    monkeypatch.setattr(trace_auto, "read_strip", truth_reader(truth))
    r = trace_core.auto_read(as_rgb(img), NO_WORDS, False, "Sample IEM")
    fn, px = truth["avg"], 10 ** (3 / w)
    e = [min(abs(v - fn(f * px ** (k / 4))) for k in range(-4, 5)) for f, v in r.points or [] if 20.5 <= f <= 19500]
    return (max(e) if e and r.ok else None), [c.name for c in r.checks if not c.ok]


def _good(e):
    return e is not None and e <= 0.5


def test_grid_with_no_line_at_20_hz_and_20_khz(qapp, monkeypatch, check):
    """Two of six websites draw no grid line at 20 Hz and at 20 kHz: the grid is found from 30 Hz to 15 kHz."""
    xs = [100 + 300 * float(np.log10(f / 20)) for f in TICKS[1:-1]]
    check("23 lines from 30 Hz to 15 kHz are no grid from 20 Hz to 20 kHz", trace_auto.tick_fit(xs, 300) is None)
    fit = trace_auto.tick_fit(xs, 300, trace_auto.FAINT_ENDS)
    check("they are a grid from 30 Hz to 15 kHz, with 20 Hz and the width of a decade as drawn",
          fit and fit["hits"] == 23 and abs(fit["a"] - 100) < 0.5 and abs(fit["b"] - 300) < 0.5, fit)
    e, fails = _read(monkeypatch, 1000, lines=TICKS[1:-1])
    check("a graph with no line at 20 Hz and 20 kHz is read within 0.5 dB", _good(e), (e, fails))
    monkeypatch.setattr(trace_auto, "FAINT_ENDS", trace_auto.ALL_ENDS)
    e, fails = _read(monkeypatch, 1000, lines=TICKS[1:-1])
    check("with a grid from 20 Hz to 20 kHz only, its grid is not found", fails == ["axes_plot"], (e, fails))


def test_grid_of_few_lines(qapp, monkeypatch, check):
    """The website draws 11 to 16 of the 25 lines in a small graph, and one website draws 12 at every size: a grid
    of FEW_TICKS lines or more with no other line between them."""
    xs = [100 + 300 * float(np.log10(f / 20)) for f in ONE_WEBSITE]
    ends = trace_auto.FAINT_ENDS
    check("12 lines at ticks are no grid of 15 lines", trace_auto.tick_fit(xs, 300, ends) is None)
    fit = trace_auto.tick_fit(xs, 300, ends, trace_auto.FEW_TICKS, 0)
    check("they are a grid of few lines", fit and fit["hits"] == 12 and abs(fit["a"] - 100) < 0.5, fit)
    check("not with one more line between them that is at no tick",
          trace_auto.tick_fit(xs + [431.0], 300, ends, trace_auto.FEW_TICKS, 0) is None)
    check("9 lines are too few", trace_auto.tick_fit(xs[:9], 200, ends, trace_auto.FEW_TICKS, 0) is None)
    fit = {"a": 100.0, "b": 300.0, "hits": 12}
    check("few_lines: 12 lines at ticks", trace_auto.few_lines(fit, xs))
    check("few_lines: not with a line between them at no tick", not trace_auto.few_lines(fit, xs + [431.0]))
    check("few_lines: a line outside them is no matter", trace_auto.few_lines(fit, xs + [20.0, 1100.0]))
    check("few_lines: not 9 lines", not trace_auto.few_lines(fit, xs[:9]))
    check("few_lines: not a grid of 22 lines or more", not trace_auto.few_lines(dict(fit, hits=22), xs))
    more = sorted(SMALL_GRAPH + [300, 1500, 3000, 8000])
    for name, w, lines in (("one website's 12 lines", 1000, ONE_WEBSITE), ("a small graph's 12 lines", 700, SMALL_GRAPH),
                           ("a small graph's 16 lines", 700, more)):
        e, fails = _read(monkeypatch, w, lines=lines)
        check(f"{name}: read within 0.5 dB", _good(e), (e, fails))
    monkeypatch.setattr(trace_auto, "FEW_TICKS", 99)
    e, fails = _read(monkeypatch, 700, lines=SMALL_GRAPH)
    check("with no grid of few lines, the small graph's grid is not found", fails == ["axes_plot"], (e, fails))


def test_graph_of_another_colour_than_the_page(qapp, monkeypatch, check):
    """The page is light gray and the graph white: the most common color is their mix, and the dB grid's light
    lines are nearer to it than the graph's white. The grid is looked for again with the color inside it."""
    img, _truth = website_graph(plot_w=700, **PAGE)
    plot = trace_auto.find_plot(as_rgb(img))
    check("the background is the graph's white, not the page's gray", plot["ok"] and float(np.min(plot["bg"])) > 253,
          plot.get("bg"))
    check("the dB grid lines are found", plot["ok"] and len(plot["hy"]) >= 8, len(plot.get("hy", [])))
    e, fails = _read(monkeypatch, 700, **PAGE)
    check("a white graph in a light gray page is read within 0.5 dB", _good(e), (e, fails))
    monkeypatch.setattr(trace_auto, "OWN_BG", 999.0)
    e, fails = _read(monkeypatch, 700, **PAGE)
    check("with the picture's most common color only, its dB labels are not read", "axes_db_labels" in fails,
          (e, fails))


def test_grid_lines_in_the_color_of_the_page(qapp, monkeypatch, check):
    """The grid's lines are as light as the page around the white graph: no grid is found with the picture's most
    common color, and it is found with the next most common one, the graph's white."""
    rgb = np.full((100, 100, 3), 249, np.uint8)
    rgb[:, 60:90] = 255
    rgb[:, 90:] = 200
    rgb[:, 59] = 252  # (few pixels, and under OWN_BG levels from the white)
    got = trace_auto.other_backgrounds(rgb, trace_auto.background(rgb))
    check("the next most common colors of a picture: its white and its gray", len(got) == 2
          and abs(float(got[0][0]) - 255) < 1 and abs(float(got[1][0]) - 200) < 1, got)
    for w in (700, 1000):
        e, fails = _read(monkeypatch, w, **PALE_PAGE)
        check(f"{w} px: a graph with lines as light as the page is read within 0.5 dB", _good(e), (e, fails))
    monkeypatch.setattr(trace_auto, "OTHER_BGS", 0)
    e, fails = _read(monkeypatch, 700, **PALE_PAGE)
    check("with the picture's most common color only, no grid is found", fails == ["axes_plot"], (e, fails))


def test_light_labels_just_under_light_lines(qapp, monkeypatch, check):
    """Light gray frequency labels 4 rows under light grid lines are taken for the lines' ends, and the part that
    is read for the labels begins in their middle: it is read once more from higher up."""
    look = {"background": "#ffffff", "grid": ("#ececec", "#f4f4f4"), "hz_labels": ("#c4c4c4", 335)}
    e, fails = _read(monkeypatch, 1300, **look)
    check("light labels near the lines' ends: read within 0.5 dB", _good(e), (e, fails))
    monkeypatch.setattr(trace_auto, "LABELS_UP", 0.0)
    e, fails = _read(monkeypatch, 1300, **look)
    check("with one read from the lines' ends only, the frequency labels are not read", "axes_hz_labels" in fails,
          (e, fails))


def test_db_labels_written_on_their_grid_lines(qapp, monkeypatch, check):
    """Some websites write each dB label with its middle on its grid line. Small light labels were not read in the
    strip of all labels and not in the parts above the lines: each label's part with the line in its middle is read
    too. (The stand-in here reads a word only in a part under 1.2 grid rows high that has the word's middle in its
    middle third: a text reader that needs each small label by itself, whole.)"""
    img, truth = website_graph(plot_w=1000, db_label_dy=3.3)
    gap = abs(truth["db_rows"][1] - truth["db_rows"][0])
    whole = truth_reader(truth)

    def reader(rgb, ocr_words, x0, y0, x1, y1, k, gray, copies=1):
        ws = whole(rgb, ocr_words, x0, y0, x1, y1, k, gray, copies)
        if x1 - x0 > 0.2 * rgb.shape[1]:
            return ws  # (the frequency labels' strip)
        if y1 - y0 > 1.2 * gap:
            return []
        return [w for w in ws if abs((w["y0"] + w["y1"]) / 2 - (y0 + y1) / 2) <= (y1 - y0) / 6]

    monkeypatch.setattr(trace_auto, "read_strip", reader)
    rgb = as_rgb(img)
    plot = trace_auto.find_plot(rgb)
    best = trace_auto.read_db(rgb, NO_WORDS, plot)
    check("the dB labels on their lines are read in the parts around the lines",
          len(best["pairs"]) >= 5 and best["against"] == 0 and best["step"] == -5, (best["pairs"], best["against"]))
    r = trace_core.auto_read(rgb, NO_WORDS, False, "Sample IEM")
    e = [abs(v - truth["avg"](f)) for f, v in r.points or [] if 30 <= f <= 15000]
    check("and the graph is read within 0.5 dB", r.ok and e and max(e) <= 0.5,
          ([c.name for c in r.checks if not c.ok], max(e) if e else None))


def test_light_grid_lines_off_their_places(check):
    """In a JPEG of a real page the grid's light lines were found up to 3 px from their places and the heavy ones
    in theirs: the grid is fitted once more with each line weighted by its height (heavy_fit)."""
    logt = trace_auto.LOGT
    heavy = {0, 8, 15, 20, 24}  # (20, 200, 1500, 5000 and 20,000 Hz)
    px = [(100 + 400 * float(t) + (0.0 if i in heavy else 0.8 + 2.2 * float(t) / 3), 100.0 if i in heavy else 8.0)
          for i, t in enumerate(logt)]
    fit = trace_auto.tick_fit([q[0] for q in px], 300)
    off = lambda f: abs(f["a"] + 3 * f["b"] - 1300)  # noqa: E731  (20 kHz against its place)
    check("with all lines alike, 20 kHz is over 1.5 px from its place", fit and off(fit) > 1.5, fit and off(fit))
    new = trace_auto.heavy_fit(fit, px)
    check("weighted by height, it is within 0.3 px", off(new) < 0.3 and abs(new["a"] - 100) < 0.3, (off(new), new["a"]))
    check("the fit's error stays that of the lines alike", new["err"] == fit["err"] and new["hits"] == fit["hits"])
    exact = [(100 + 400 * float(t), 100.0 if i in heavy else 8.0) for i, t in enumerate(logt)]
    fit = trace_auto.tick_fit([q[0] for q in exact], 300)
    check("a grid with every line in its place is left as it is", trace_auto.heavy_fit(fit, exact) is fit)


def test_frequency_labels_read_without_their_k(check, monkeypatch):
    """In a JPEG of a dark page the reader gave "1" to "20" for "1k" to "20k": ten labels voted for a thousandth
    of the grid against the nine under 1 kHz, and the labels were refused."""
    a, b = 100.0, 400.0
    at = lambda f: a + b * float(np.log10(f / 20))  # noqa: E731
    low, high = (20, 30, 50, 100, 200, 500), (1000, 2000, 3000, 5000, 10000, 15000, 20000)
    seen = {("l", f): {"v": float(f), "x": at(f), "n": 1, "w": {"text": str(f)}, "strict": True} for f in low}
    seen.update({("h", f): {"v": f / 1000, "x": at(f), "n": 1, "w": {"text": str(f // 1000)}, "strict": True}
                 for f in high})
    g = trace_auto.votes(seen, a, b)
    check("the labels with no k count with the others", g["shift"] == 0 and g["against"] == 0 and
          len(g["agree"]) == len(low) + len(high), (g["shift"], g["agree"], g["against"]))
    monkeypatch.setattr(trace_auto, "K_LOST", 0)
    g = trace_auto.votes(seen, a, b)
    check("without the rule they are against", g["against"] >= len(low), (g["shift"], g["against"]))
    monkeypatch.undo()
    only = {k: v for k, v in seen.items() if k[0] == "h"}
    g = trace_auto.votes(only, a, b)
    check("with no label under 1 kHz the vote stays a thousandth (the axis check then fails)", g["shift"] == -3)
    mixed = dict(seen)
    mixed[("x", 100)] = {"v": 0.1, "x": at(100), "n": 1, "w": {"text": "0.1"}, "strict": True}
    g = trace_auto.votes(mixed, a, b)
    check("a thousandth read under 1 kHz too: no label is moved", g["shift"] == -3 and g["against"] == len(low),
          (g["shift"], g["against"]))


def test_one_wrong_db_value_at_two_rows(check, monkeypatch):
    """At 75 % size the reader gave "64" at two rows under four right labels: one text, not two labels."""
    gap = 40.0
    right = [{"p": 100 + gap * 2 * i, "v": 85.0 - 10 * i, "n": 3, "strict": True, "w": {}} for i in range(4)]
    wrong = [{"p": 100 + gap * 2 * i, "v": 64.0, "n": 3, "strict": True, "w": {}} for i in (4, 5)]
    best = trace_auto.db_fit(right + wrong, gap)
    check("the same wrong value at two rows counts once", len(best["pairs"]) == 4 and best["against"] == 1 and
          trace_auto.labels_ok(4, best["against"]), (len(best["pairs"]), best["against"]))
    other = [dict(wrong[0]), dict(wrong[1], v=31.0)]
    best = trace_auto.db_fit(right + other, gap)
    check("two different wrong values count twice, and the labels are refused", best["against"] == 2 and
          not trace_auto.labels_ok(4, best["against"]), best["against"])
    monkeypatch.setattr(trace_auto, "SAME_ONCE", False)
    check("without the rule the two rows count twice", trace_auto.db_fit(right + wrong, gap)["against"] == 2)


def test_labels_of_a_small_graph_are_enlarged_more(qapp, monkeypatch, check):
    """A page at 75 % size, its grid 540 px wide: the reader read "tee" for "100" at 4 times; the strips of a grid
    under 600 px are enlarged more, down to SMALL_GRID."""
    img, truth = website_graph(plot_w=450)
    whole, ks = truth_reader(truth), []

    def reader(rgb, ocr_words, x0, y0, x1, y1, k, gray, copies=1):
        ks.append(k)
        return whole(rgb, ocr_words, x0, y0, x1, y1, k, gray, copies)

    monkeypatch.setattr(trace_auto, "read_strip", reader)
    rgb = as_rgb(img)
    plot = trace_auto.find_plot(rgb)
    trace_auto.read_hz(rgb, NO_WORDS, plot)
    w = 3 * plot["fit"]["b"]
    check("a grid 450 px wide: its frequency labels are enlarged 4 * 600 / 450 times", abs(ks[0] - 2400 / w) < 0.01
          and ks[0] > 5, (ks[:1], w))
    monkeypatch.setattr(trace_auto, "SMALL_GRID", 600.0)
    ks.clear()
    trace_auto.read_hz(rgb, NO_WORDS, plot)
    check("without the rule 4 times", ks[0] == 4, ks[:1])


def test_db_labels_read_only_with_stronger_edges(qapp, monkeypatch, check):
    """The dB labels of a real page at 75 % size, 6 px high, were read in no strip and no label's part until the
    enlarged part's edges were made stronger (SHARP_TREATMENTS, read_db's last reads). The stand-in here reads a
    dB label in such a part only."""
    img, truth = website_graph(plot_w=1000)
    whole = truth_reader(truth)

    def reader(rgb, ocr_words, x0, y0, x1, y1, k, gray, copies=1):
        if x1 - x0 > 0.2 * rgb.shape[1] or gray == trace_auto.SHARP:
            return whole(rgb, ocr_words, x0, y0, x1, y1, k, gray, copies)
        return []

    monkeypatch.setattr(trace_auto, "read_strip", reader)
    rgb = as_rgb(img)
    plot = trace_auto.find_plot(rgb)
    best = trace_auto.read_db(rgb, NO_WORDS, plot)
    check("the dB labels are read in the last reads", len(best["pairs"]) >= 5 and best["against"] == 0,
          (best["pairs"], best["against"]))
    monkeypatch.setattr(trace_auto, "SHARP_TREATMENTS", [])
    best = trace_auto.read_db(rgb, NO_WORDS, plot)
    check("without them no label is read", not best["pairs"], best["pairs"])
    monkeypatch.undo()
    big = []
    part = np.full((12, 40, 3), 250, np.uint8)
    part[4:8, 10:30] = 120
    trace_auto.read_strip(part, lambda a: big.append(a) or [], 0, 0, 40, 12, 4, trace_auto.SHARP)
    plain = []
    trace_auto.read_strip(part, lambda a: plain.append(a) or [], 0, 0, 40, 12, 4, False)
    check("read_strip with SHARP gives a picture of the same size with more contrast at the edges",
          big[0].shape == plain[0].shape and int(big[0].min()) < int(plain[0].min()),
          (big[0].shape, int(big[0].min()), int(plain[0].min())))


def test_light_line_measured_off_beside_a_noise_peak(check, monkeypatch):
    """In a JPEG of a dark page one light grid line was measured 2.9 px from its place over five columns, and the
    grid was refused; over three columns it is in its place (narrow_err). A line that is 3 px off stays off."""
    a, b = 100.0, 400.0
    places = [int(round(a + b * float(t))) for t in trace_auto.LOGT]

    def profile(moved=0):
        p = np.zeros(1500)
        for i, x in enumerate(places):
            p[x + (moved if i == 13 else 0)] = 10.0
        return p

    fit = {"a": a, "b": b, "hits": 25, "extra": 0, "err": 2.9, "resid": [0.2] * 12 + [2.9] + [0.2] * 12}
    new = trace_auto.narrow_err(fit, profile(), 1.0)
    check("every line is within 0.6 px by its three columns: the fit's error is that", new["err"] <= 0.6 and
          len(new["resid"]) == 25 and new["a"] == a, new["err"])
    check("a line 3 px from its place: the fit stays as it is", trace_auto.narrow_err(fit, profile(3), 1.0) is fit)
    few = profile()
    few[places[5]] = few[places[9]] = 0.0
    check("fewer lines than the fit has: the fit stays as it is", trace_auto.narrow_err(fit, few, 1.0) is fit)
    good = dict(fit, err=0.3)
    check("a fit within the limit is not measured again", trace_auto.narrow_err(good, profile(), 1.0) is good)
    monkeypatch.setattr(trace_auto, "NARROW", False)
    check("without the rule the fit stays as it is", trace_auto.narrow_err(fit, profile(), 1.0) is fit)


def test_rows_from_the_pages_color_and_lines_from_the_graphs(qapp, monkeypatch, check):
    """A JPEG of a dark page: from the graph's own color the frequency lines were found and the dB lines lost in
    the noise, from the page's color the other way round. The grid is the first with the rows of the second.
    (Here plot_with's first pass is given 17 frequency lines and its second pass no dB line.)"""
    img, truth = website_graph(plot_w=1000, **PAGE)
    rgb = as_rgb(img)
    whole = trace_auto.find_plot(rgb)
    n = {"fit": 0, "rows": 0}
    narrow, rows = trace_auto.narrow_err, trace_auto.uniform_rows

    def fit_of(fit, p, thr):
        n["fit"] += 1
        fit = narrow(fit, p, thr)
        return dict(fit, hits=17, few=False) if n["fit"] == 1 else fit

    def rows_of(py):
        n["rows"] += 1
        return [] if n["rows"] == 2 else rows(py)

    monkeypatch.setattr(trace_auto, "narrow_err", fit_of)
    monkeypatch.setattr(trace_auto, "uniform_rows", rows_of)
    plot = trace_auto.find_plot(rgb)
    check("the page's look-alike is found from two colors", n == {"fit": 2, "rows": 2}, n)
    check("the grid has the second pass's 25 lines and the first pass's dB rows", plot["ok"] and
          plot["fit"]["hits"] == 25 and 3 <= len(plot["hy"]) <= len(whole["hy"]) and
          float(np.abs(plot["bg"] - 255).max()) <= 2, (plot["fit"]["hits"], len(plot["hy"]), plot["bg"]))
    n.update(fit=0, rows=0)
    monkeypatch.setattr(trace_auto, "ROWS_KEPT", False)
    plot = trace_auto.find_plot(rgb)
    check("without the rule the grid is the first pass's, 17 lines", plot["fit"]["hits"] == 17, plot["fit"]["hits"])


def test_db_labels_read_with_no_text_reader(qapp, monkeypatch, check, text_reader_alone):
    """The dB labels of real pages as JPEG 60 and at 75 % size were too small for the text reader ("EPZ", "ss");
    drawn_labels compares drawn numbers with the labels and takes the axis that fits all grid lines best, when it
    leads clearly (DRAWN). Measured on 49 real pages in both forms: the right axis was best 90 times of 97, the
    one wrong best axis had a lead of 0.006."""
    from ui import trace_digits

    monkeypatch.setattr(trace_auto, "DRAWN", text_reader_alone)
    img, truth = website_graph(plot_w=1000)
    rgb = as_rgb(img)
    plot = trace_auto.find_plot(rgb)
    monkeypatch.setattr(trace_auto, "read_strip", truth_reader(truth))
    monkeypatch.setattr(trace_auto, "draw_number", None)
    read = trace_auto.read_db(rgb, NO_WORDS, plot)
    lines = sorted(q[0] for q in plot["hy"])
    at = lambda b: [round(b["v0"] + b["k"] * r, 2) for r in lines]

    monkeypatch.setattr(trace_auto, "read_strip", lambda *a, **k: [])
    check("no reader and no drawn numbers: no label", not trace_auto.read_db(rgb, NO_WORDS, plot)["pairs"])
    monkeypatch.setattr(trace_auto, "draw_number", trace_digits.number)
    best = trace_auto.read_db(rgb, NO_WORDS, plot)
    check("the drawn numbers give the axis that the reader gives", best.get("drawn") and at(best) == at(read),
          (best.get("drawn"), at(best) if best["pairs"] else None, at(read)))
    check("each label has its box above its grid line, for the window's green boxes",
          all(q["p"] - 0.75 * (lines[1] - lines[0]) <= q["w"]["y0"] < q["w"]["y1"] <= q["p"] + 2
              and plot["x0"] < q["w"]["x0"] < q["w"]["x1"] for q in best["pairs"]),
          [(q["p"], q["w"]) for q in best["pairs"]])
    check("the axis passes the labels' check", trace_auto.labels_ok(len(best["pairs"]), best["against"]))

    def one_wrong(rgb_, ocr_words, x0, y0, x1, y1, k, gray, copies=1):
        ws = [w for w in truth["words"] if w["y1"] <= truth["plot"]["y1"] and trace_core.db_num(w["text"]) in (70,)]
        return [dict(w, text=str(int(trace_core.db_num(w["text"])) - 60)) for w in ws]
    monkeypatch.setattr(trace_auto, "read_strip", one_wrong)
    best = trace_auto.read_db(rgb, NO_WORDS, plot)
    check("one number of the reader that differs from the drawn axis: the drawn axis is not taken",
          not best.get("drawn"), best.get("drawn"))
    monkeypatch.setattr(trace_auto, "read_strip", lambda *a, **k: [])

    gap = float(np.median(np.diff(lines)))
    bare = rgb.copy()
    bare[max(0, int(plot["y0"]) - int(gap)):int(plot["y1"]) + 2, int(plot["x0"]) + 2:int(plot["x0"] + 0.07 * (plot["x1"] - plot["x0"]))] = \
        np.round(plot["bg"]).astype(np.uint8)
    check("a graph with no dB labels: no axis", trace_auto.drawn_labels(bare, plot, lines, gap) is None)
    between = sorted(lines + [lines[2] + gap / 2])
    check("a line between two grid lines: no axis", trace_auto.drawn_labels(rgb, plot, between, gap) is None)
    monkeypatch.setattr(trace_auto, "DRAWN", None)
    check("DRAWN None: not used", trace_auto.drawn_labels(rgb, plot, lines, gap) is None)

    a, b = trace_digits.number("85", "Arial", 30), trace_digits.number("105", "Arial", 30)
    check("a drawn number is cut to its ink, and three digits are wider than two",
          a.shape[1] < b.shape[1] and float(a.max()) > 0.8 and float(a[:, 0].max()) > 0.2 and float(a[0].max()) > 0.2,
          (a.shape, b.shape))
    monkeypatch.setattr(trace_auto, "DRAWN", text_reader_alone)
    monkeypatch.setattr(trace_auto, "draw_number", None)
    hz = [w for w in truth["words"] if w["y0"] > truth["plot"]["y1"]]
    monkeypatch.setattr(trace_auto, "read_strip", truth_reader(dict(truth, words=hz)))
    r = trace_core.auto_read(rgb, NO_WORDS, False, "x")
    check("trace_core.auto_read gives trace_auto the numbers' drawing, and a graph whose dB labels the reader "
          "does not read passes all checks", trace_auto.draw_number is trace_digits.number and r.ok,
          [c.name for c in r.checks if not c.ok])


def test_weak_line_between_two_db_lines(check, monkeypatch):
    """A real page as JPEG 60: one of the light lines between its dB lines came out 4.2 high where 3.8 passed as a
    strong peak, half a step from the others, and no dB grid line was found. uniform_rows looks once more without
    the weakest peak (WEAK_ROWS). The peaks here are that page's."""
    peaks = [(181.0, 1.7), (218.4, 4.2), (255.9, 7.7), (294.4, 2.5), (322.8, 2.7), (331.0, 20.6), (368.6, 2.5),
             (406.7, 7.7), (444.5, 2.5), (482.1, 9.4), (520.0, 2.5), (557.0, 9.4)]
    rows = [round(q[0]) for q in trace_auto.uniform_rows(peaks)]
    check("the five dB lines are found", rows == [256, 331, 407, 482, 557], rows)
    monkeypatch.setattr(trace_auto, "WEAK_ROWS", 0)
    check("without the second look: none", trace_auto.uniform_rows(peaks) == [])
    monkeypatch.undo()
    check("three peaks at no constant distance: still none", trace_auto.uniform_rows([(10.0, 5.0), (25.0, 5.0), (90.0, 5.0)]) == [],
          trace_auto.uniform_rows([(10.0, 5.0), (25.0, 5.0), (90.0, 5.0)]))

