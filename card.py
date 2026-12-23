#!/usr/bin/env python3
"""Podling: an animated pet for a GitHub profile.

Podling is a small Kubernetes pod with a face. He sits beside your name and follows your
contribution graph: with no commits he is Pending and asleep, a few commits get him Running, and
on busy days he scales out into baby replicas who bounce along beside him. The last seven days sit
under your name as a row of pods, one per day.

Standard library only. Writes podling-light.svg and podling-dark.svg.
"""
import argparse, datetime as dt, html, json, math, os, sys, urllib.request

W, H = 830, 250
CX, CY = 664, 122              # his middle
EYE, PINK, LEAF, GOLD = "#1c1e2a", "#ff8fab", "#6cc47a", "#ffc94d"

THEMES = {
    "light": dict(bg="#f8fafd", edge="#dfe6f0", ink="#1c2333", muted="#6b7689", pill="#1c2333", shade=".12"),
    "dark": dict(bg="#0f141c", edge="#252d3a", ink="#eef3fb", muted="#8d99ad", pill="#eef3fb", shade=".4"),
}
# body colours (top, bottom, limbs), how many babies, and what kubectl would say
MOODS = {
    "pending": dict(skin=("#cfcbe8", "#a9a3d0", "#928cbd"), babies=0, ready="0/1", status="Pending", dot="#e8a93a"),
    "running": dict(skin=("#8dbbff", "#4f8cf0", "#3d74d6"), babies=0, ready="1/1", status="Running", dot="#3fbf6f"),
    "busy": dict(skin=("#8dbbff", "#4f8cf0", "#3d74d6"), babies=2, ready="3/3", status="Running", dot="#3fbf6f"),
    "scaled": dict(skin=("#9cc4ff", "#5b93f5", "#3d74d6"), babies=4, ready="5/5", status="Running", dot="#3fbf6f"),
}


def n(x):
    return ("%.2f" % x).rstrip("0").rstrip(".")


def from_api(user, token):
    q = ('query($u:String!){user(login:$u){name contributionsCollection{contributionCalendar{weeks'
         '{contributionDays{date contributionCount}}}}}}')
    req = urllib.request.Request("https://api.github.com/graphql",
                                 json.dumps({"query": q, "variables": {"u": user}}).encode(),
                                 {"Authorization": "bearer " + token, "User-Agent": "podling"})
    data = json.load(urllib.request.urlopen(req, timeout=30))
    if data.get("errors") or not data["data"]["user"]:
        sys.exit("GitHub said: %s" % (data.get("errors") or "no such user"))
    u = data["data"]["user"]
    days = {d["date"]: d["contributionCount"]
            for w in u["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]}
    return days, u["name"]


def read(days, mood=None):
    today = max(dt.date.fromisoformat(d) for d in days)
    at = lambda back: days.get(str(today - dt.timedelta(days=back)), 0)
    count, when = (at(0), "today") if at(0) else (at(1), "yesterday")
    if not mood:
        mood = "pending" if count == 0 else "running" if count < 4 else "busy" if count < 10 else "scaled"
    week = [(today - dt.timedelta(days=b), at(b)) for b in range(6, -1, -1)]
    return dict(mood=mood, count=count, when=when, week=week, year=sum(days.values()))


def hexagon(cx, cy, r, soft=0.0):
    """A hexagon standing on a point. soft rounds the corners: 0 is sharp, 0.5 is as round as it gets."""
    v = [(cx + r * math.sin(math.radians(60 * i)), cy - r * math.cos(math.radians(60 * i))) for i in range(6)]
    if not soft:
        return "M" + "L".join("%s %s" % (n(x), n(y)) for x, y in v) + "Z"
    toward = lambda a, b: (a[0] + (b[0] - a[0]) * soft, a[1] + (b[1] - a[1]) * soft)
    d = "M%s %s" % tuple(map(n, toward(v[0], v[1])))
    for i in range(1, 7):
        a, b, c = v[(i - 1) % 6], v[i % 6], v[(i + 1) % 6]
        (ix, iy), (ox, oy) = toward(b, a), toward(b, c)
        d += "L%s %sQ%s %s %s %s" % (n(ix), n(iy), n(b[0]), n(b[1]), n(ox), n(oy))
    return d + "Z"


def face(mood):
    """Big low eyes, a blush, and a small mouth. Drawn about his middle."""
    if mood == "pending":                                   # asleep
        eyes = "".join('<path d="M%d 9q7 6 14 0" fill="none" stroke="%s" stroke-width="3" stroke-linecap="round"/>' % (x, EYE) for x in (-25, 11))
        mouth = '<circle cx="0" cy="21" r="2.6" fill="%s"/>' % EYE
    elif mood == "scaled":                                  # beaming
        eyes = "".join('<path d="M%d 12q8 -12 16 0" fill="none" stroke="%s" stroke-width="3.4" stroke-linecap="round"/>' % (x, EYE) for x in (-27, 11))
        mouth = '<path d="M-7 17q7 13 14 0z" fill="%s"/><path d="M-3.5 22.5q3.5 -3 7 0q-3.5 3.5 -7 0z" fill="%s"/>' % (EYE, PINK)
    else:
        eyes = '<g class="blink">' + "".join(
            '<ellipse cx="%d" cy="8" rx="7.5" ry="9.5" fill="%s"/><circle cx="%s" cy="4.5" r="3" fill="#fff"/><circle cx="%s" cy="11.5" r="1.4" fill="#fff"/>'
            % (x, EYE, x + 2.5, x - 2.5) for x in (-18, 18)) + "</g>"
        mouth = '<path d="M-5 19q5 %s 10 0" fill="none" stroke="%s" stroke-width="2.6" stroke-linecap="round"/>' % ("6" if mood == "busy" else "4", EYE)
    blush = "".join('<ellipse cx="%d" cy="21" rx="8" ry="5" fill="%s" opacity=".6"/>' % (x, PINK) for x in (-32, 32))
    return eyes + blush + mouth


def podling(mood):
    top, bottom, limb = MOODS[mood]["skin"]
    up = mood == "scaled"                                   # arms in the air
    arms = "".join('<ellipse class="arm %s" cx="%d" cy="%d" rx="7.5" ry="10" fill="%s"/>' % (side, x, -4 if up else 18, limb)
                   for side, x in (("al", -47), ("ar", 47)))
    feet = "".join('<ellipse cx="%d" cy="53" rx="11" ry="6" fill="%s"/>' % (x, limb) for x in (-16, 16))
    sprout = ('<g class="sprout"><path d="M0 -44V-58" stroke="%s" stroke-width="3.4" stroke-linecap="round"/>'
              '<ellipse cx="-8" cy="-62" rx="9" ry="5" transform="rotate(-28 -8 -62)" fill="%s"/>'
              '<ellipse cx="8" cy="-62" rx="9" ry="5" transform="rotate(28 8 -62)" fill="%s"/></g>' % (LEAF, LEAF, LEAF))
    body = ('<path d="%s" fill="url(#skin)"/><ellipse cx="-17" cy="-24" rx="15" ry="8" transform="rotate(-30 -17 -24)" fill="#fff" opacity=".28"/>'
            % hexagon(0, 0, 54, 0.4))
    return '<g transform="translate(%d %d)"><g class="him">%s%s%s%s%s</g></g>' % (CX, CY, feet, arms, sprout, body, face(mood))


def babies(mood, shade):
    """His replicas: smaller, paler, bouncing out of step with him."""
    out = []
    for i, x in enumerate((-86, 86, -128, 128)[:MOODS[mood]["babies"]]):
        r = 17 if i < 2 else 14
        y = CY + 59 - r - 3
        out.append(
            '<ellipse cx="%d" cy="%d" rx="%d" ry="3.5" fill="#000" opacity="%s"/>'
            '<g transform="translate(%d %s)"><g class="pop" style="animation-delay:%ss"><g class="baby" style="animation-delay:%ss">'
            '<ellipse cx="%s" cy="%s" rx="%s" ry="3" fill="#3d74d6"/><ellipse cx="%s" cy="%s" rx="%s" ry="3" fill="#3d74d6"/>'
            '<path d="%s" fill="#a9ccff"/><circle cx="%s" cy="2" r="2.5" fill="%s"/><circle cx="%s" cy="2" r="2.5" fill="%s"/>'
            '<ellipse cx="%s" cy="7" rx="3" ry="2" fill="%s" opacity=".6"/><ellipse cx="%s" cy="7" rx="3" ry="2" fill="%s" opacity=".6"/></g></g></g>'
            % (CX + x, CY + 60, r, shade, CX + x, n(y), n(0.5 + i * 0.25), n(-i * 0.37),
               n(-r * 0.35), n(r + 1), n(r * 0.33), n(r * 0.35), n(r + 1), n(r * 0.33),
               hexagon(0, 0, r + 2, 0.4), n(-r * 0.33), EYE, n(r * 0.33), EYE, n(-r * 0.62), PINK, n(r * 0.62), PINK))
    return "".join(out)


def extras(mood, t):
    if mood == "pending":
        return "".join('<text class="z" x="%d" y="%d" font-size="%d" font-weight="700" fill="%s" style="animation-delay:%ss">z</text>'
                       % (CX + 44 + i * 13, CY - 46 - i * 17, 15 + i * 4, t["muted"], n(i * 0.8)) for i in range(3))
    if mood == "scaled":
        star = "M0 -8Q1.2 -1.2 8 0Q1.2 1.2 0 8Q-1.2 1.2 -8 0Q-1.2 -1.2 0 -8Z"
        return "".join('<g transform="translate(%d %d) scale(%s)"><path class="star" d="%s" fill="%s" style="animation-delay:%ss"/></g>'
                       % (CX + x, CY + y, s, star, GOLD, n(i * 0.45))
                       for i, (x, y, s) in enumerate(((-74, -62, 1), (70, -72, 1.25), (-104, -14, 0.8), (102, -26, 0.9))))
    return ""


def week(t, s):
    top = max(1, max(c for _, c in s["week"]))
    out = []
    for i, (day, c) in enumerate(s["week"]):
        x, y, last = 50 + i * 30, 184, i == 6
        out.append('<path%s d="%s" fill="#4f8cf0" fill-opacity="%s" stroke="#4f8cf0" stroke-opacity="%s" stroke-width="1.6"/>'
                   % (' class="now"' if last else "", hexagon(x, y, 11, 0.3), n(0 if c == 0 else 0.3 + 0.7 * c / top), ".95" if c else ".4"))
        out.append('<text x="%d" y="%d" text-anchor="middle" font-size="10" font-weight="%d" fill="%s">%s</text>'
                   % (x, y + 26, 700 if last else 500, t["ink"] if last else t["muted"], "MTWTFSS"[day.weekday()]))
    return "".join(out)


CSS = """
text{font-family:ui-sans-serif,-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.him,.baby,.pop,.shadow,.blink,.star,.now{transform-box:fill-box}
.him,.baby,.pop{transform-origin:center bottom}.shadow,.blink,.star,.now{transform-origin:center}
.blink{animation:blink 5.5s infinite}
@keyframes blink{0%,43%,47%,90%,94%,100%{transform:scaleY(1)}45%,92%{transform:scaleY(.08)}}
.sprout{transform-origin:0 -44px;animation:sprout 1.8s infinite alternate ease-in-out}
@keyframes sprout{from{transform:rotate(-9deg)}to{transform:rotate(9deg)}}
.pop{animation:pop .5s both cubic-bezier(.3,1.6,.5,1)}
@keyframes pop{from{transform:scale(0)}}
.baby{animation:hop 1s infinite ease-in-out}
.now{animation:now 2.4s infinite ease-in-out}
@keyframes now{0%,100%{transform:scale(1)}50%{transform:scale(1.15)}}
.in{animation:in .7s both ease-out}
@keyframes in{from{opacity:0;transform:translateY(6px)}}
@keyframes hop{0%,100%{transform:translateY(0) scale(1.06,.92)}22%{transform:translateY(-4px) scale(.96,1.05)}50%{transform:translateY(-@HOP@px) scale(1,1)}78%{transform:translateY(-4px) scale(.97,1.04)}}
@keyframes shade{0%,100%{transform:scaleX(1);opacity:1}50%{transform:scaleX(.72);opacity:.6}}
@keyframes breathe{from{transform:scale(1,1)}to{transform:scale(1.03,.96)}}
@keyframes z{0%{opacity:0;transform:translate(-8px,10px)}30%{opacity:.9}100%{opacity:0;transform:translate(10px,-16px)}}
@keyframes star{0%,100%{transform:scale(.2) rotate(0);opacity:0}50%{transform:scale(1) rotate(45deg);opacity:1}}
@keyframes wave{from{transform:rotate(-14deg)}to{transform:rotate(14deg)}}
@MOOD@
@media (prefers-reduced-motion:reduce){*{animation:none!important}.z,.star{opacity:.8}}
"""
MOTION = {
    "pending": ".him{animation:breathe 2.6s infinite alternate ease-in-out}.sprout{animation:none;transform:rotate(38deg)}"
               ".z{opacity:0;animation:z 2.4s infinite ease-out}",
    "running": ".him{animation:hop 1.5s infinite ease-in-out}.shadow{animation:shade 1.5s infinite ease-in-out}",
    "busy": ".him{animation:hop 1.1s infinite ease-in-out}.shadow{animation:shade 1.1s infinite ease-in-out}",
    "scaled": ".him{animation:hop .8s infinite ease-in-out}.shadow{animation:shade .8s infinite ease-in-out}.baby{animation-duration:.7s}"
              ".star{opacity:0;animation:star 1.8s infinite ease-in-out}"
              ".al{transform-origin:-40px 6px;animation:wave .4s infinite alternate ease-in-out}"
              ".ar{transform-origin:40px 6px;animation:wave .4s infinite alternate-reverse ease-in-out}",
}
HOP = {"pending": 0, "running": 9, "busy": 14, "scaled": 22}


def draw(s, theme, me):
    t, m = THEMES[theme], MOODS[s["mood"]]
    e = html.escape
    wk = sum(c for _, c in s["week"])
    stats = " · ".join((["%d %s" % (s["count"], s["when"])] if s["count"] else []) + (["%d this week" % wk] if wk else [])
                       + ["%s this year" % format(s["year"], ",")])
    status = "podling   %s   %s" % (m["ready"], m["status"])
    label = ("%s. %s. Beside the words is Podling, a small round Kubernetes pod with a face. He is %s%s; his mood follows recent commits."
             % (me["name"], me["role"], {"pending": "asleep", "running": "bouncing gently", "busy": "bouncing", "scaled": "jumping for joy"}[s["mood"]],
                ", with %d small replicas beside him" % m["babies"] if m["babies"] else ""))
    top, bottom, _ = m["skin"]
    return "".join([
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-label="%s">' % (W, H, W, H, e(label)),
        "<style>%s</style>" % CSS.replace("@MOOD@", MOTION[s["mood"]]).replace("@HOP@", str(HOP[s["mood"]])),
        '<defs><linearGradient id="skin" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient></defs>' % (top, bottom),
        '<rect x=".5" y=".5" width="%d" height="%d" rx="14" fill="%s" stroke="%s"/>' % (W - 1, H - 1, t["bg"], t["edge"]),
        '<g class="in"><text x="38" y="72" font-size="34" font-weight="700" fill="%s" style="letter-spacing:-.02em">%s</text>' % (t["ink"], e(me["name"])),
        '<text x="38" y="103" font-size="17" fill="%s">%s</text>' % (t["ink"], e(me["role"])),
        '<text x="38" y="127" font-size="14.5" fill="%s">%s</text></g>' % (t["muted"], e(me["fields"])),
        week(t, s),
        '<text x="264" y="188" font-size="12.5" fill="%s">%s</text>' % (t["muted"], e(stats)),
        '<ellipse class="shadow" cx="%d" cy="%d" rx="44" ry="6" fill="#000" opacity="%s"/>' % (CX, CY + 60, t["shade"]),
        babies(s["mood"], t["shade"]), podling(s["mood"]), extras(s["mood"], t),
        '<rect x="%d" y="208" width="228" height="26" rx="13" fill="%s" fill-opacity=".07"/>' % (CX - 114, t["pill"]),
        '<circle cx="%d" cy="221" r="4" fill="%s"/>' % (CX - 96, m["dot"]),
        '<text class="mono" x="%d" y="225.5" font-size="12.5" font-weight="600" fill="%s" xml:space="preserve">%s</text>' % (CX - 84, t["ink"], e(status)),
        "</svg>"])


def main():
    p = argparse.ArgumentParser(description="Draw Podling from a GitHub contribution graph.")
    p.add_argument("days", nargs="?", help='a saved {"2026-12-19": 4, ...} file, to use instead of asking GitHub')
    p.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER"), help="whose graph to read")
    p.add_argument("--name", help="the big line (defaults to the name on your profile)")
    p.add_argument("--role", default="", help="the second line")
    p.add_argument("--fields", default="", help="the third line")
    p.add_argument("--mood", choices=list(MOODS), help="try out a mood")
    p.add_argument("--out", default=".", help="the folder to write to")
    a = p.parse_args()
    name = a.name
    if a.days:
        days = json.load(open(a.days))
    elif a.user and os.environ.get("GITHUB_TOKEN"):
        days, theirs = from_api(a.user, os.environ["GITHUB_TOKEN"])
        name = name or theirs
    else:
        sys.exit("give a days file, or --user with GITHUB_TOKEN set")
    s = read(days, a.mood)
    me = dict(name=name or a.user or "", role=a.role, fields=a.fields)
    os.makedirs(a.out, exist_ok=True)
    for theme in THEMES:
        open(os.path.join(a.out, "podling-%s.svg" % theme), "w").write(draw(s, theme, me))
    print("drew him: %s (%d %s, %s this year)" % (s["mood"], s["count"], s["when"], format(s["year"], ",")))


if __name__ == "__main__":
    main()
