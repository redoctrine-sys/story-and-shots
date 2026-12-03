#!/usr/bin/env python3
"""peta_gerak.py — renderer PETA-GERAK deterministik (story-and-shots).

Mengimplementasikan "Standar eksekusi PETA" + "Perlakuan PETA-GERAK"
(references/mode-dokumenter.md): peta bergerak dirender dari SATU berkas
spec JSON dan data geografis asli (Natural Earth + OpenStreetMap), dengan
tema terkunci per seri. Gerak adalah interpolasi atas larik `beats` di
spec — kamera, garis rute, pin, dan redup semuanya fungsi murni nomor
frame (deterministik: spec yang sama -> video yang sama).

Komponen gerak v1: fly-to (diakhiri marker drop), route animation
(garis menggambar diri dari geometri rel/jalan ASLI di data OSM —
bukan garis lurus antar-kota), fly-along (kamera menyusuri tepi depan
garis), spotlight dimming (fokus 1,0; konteks 0,35-0,55 dari spec),
marker drop, label callout. Keluaran: MP4 1920x1080 30fps; peta hidup
di area gambar 1920x945 (tata letak pita subtitle 7/8 + 1/8); pita
bawah dibiarkan polos berwarna tinta tema (wilayah subtitle narasi).

Pemakaian:
  python3 peta_gerak.py cek    spec.json
  python3 peta_gerak.py render spec.json -o keluar.mp4 [--dir-frame DIR]

Hanya memakai pustaka standar + Pillow; video dienkode lewat ffmpeg.
Dokumentasi format spec: references/peta-gerak.md.
"""
import argparse, json, math, os, re, subprocess, sys, heapq

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit("peta_gerak: Pillow tidak ditemukan (pip install Pillow)")

# ---------------------------------------------------------------- kanvas
W, H = 1920, 1080          # kanvas tayang
PIC_H = 945                # area gambar (7/8 atas); pita subtitle 135 px
FPS = 30
AMAN_X = round(0.05 * W)   # margin aman teks: inset 5% area gambar
AMAN_Y = round(0.05 * PIC_H)
FONT_DIR = "/usr/share/fonts/truetype/dejavu"

# ---------------------------------------------------------------- tema
# Tema pertama: "krem-peraliya" — palet yang sama dengan renderer peta
# diam produksi Peraliya (buat_peta.py), agar satu seri satu register.
TEMA = {
    "krem-peraliya": {
        "laut": "#B7CCC5", "darat": "#DED6C3", "tepi_darat": "#8A8272",
        "pantai": "#5E7A72", "rel_konteks": "#3A444C", "tinta": "#22303A",
        "aksen": "#A33327", "label_latar": "#E8E2D4", "label_teks": "#22303A",
        "sumber_teks": "#44525B", "redup_latar": "#46524B", "pita": "#22303A",
        "teks_laut": "#3D5A54",
        "sumber": "Data peta: © OpenStreetMap contributors (ODbL) · Natural Earth (domain publik)",
    },
}

POLA_KODE_INTERNAL = re.compile(
    r"\b(F|K|KC|KF|SH|C)-\d+\b|\b(SH|F|K)\d{1,3}\b|lembar fakta|versi rakitan|"
    r"lintas[- ]shot|celah C-", re.IGNORECASE)


def hx(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def font(nama, ukuran):
    path = os.path.join(FONT_DIR, nama)
    if os.path.exists(path):
        return ImageFont.truetype(path, ukuran)
    return ImageFont.load_default()


# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_inout_cubic(p):
    p = clamp(p)
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def ease_out_cubic(p):
    p = clamp(p)
    return 1 - (1 - p) ** 3


def smooth(p):
    p = clamp(p)
    return p * p * (3 - 2 * p)


EASING = {"halus": ease_inout_cubic, "linier": lambda p: clamp(p)}


# ---------------------------------------------------------------- geo
def hav(a, b):
    R = 6371000.0
    p1, p2 = math.radians(a[1]), math.radians(b[1])
    dp = p2 - p1
    dl = math.radians(b[0] - a[0])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def muat_data(spec):
    """Muat cincin daratan Natural Earth + way pantai/rel OSM."""
    d = spec["data"]
    land = json.load(open(d["natural_earth_land"]))
    rings = []
    for f in land["features"]:
        g = f.get("geometry") or {}
        if g.get("type") == "Polygon":
            rings.append(g["coordinates"][0])
        elif g.get("type") == "MultiPolygon":
            rings.extend(p[0] for p in g["coordinates"])
    osm = json.load(open(d["osm"]))
    rail, coast = [], []
    for e in osm.get("elements", []):
        if e.get("type") != "way" or "geometry" not in e:
            continue
        pts = [(g["lon"], g["lat"]) for g in e["geometry"]]
        t = e.get("tags", {})
        if t.get("railway") == "rail":
            rail.append(pts)
        elif t.get("natural") == "coastline":
            coast.append(pts)
    return rings, rail, coast


def saring_bbox(pts_list, ext):
    """Buang fitur yang bbox-nya di luar extent dunia (+margin)."""
    out = []
    for pts in pts_list:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        if max(xs) < ext[0] or min(xs) > ext[1] or max(ys) < ext[2] or min(ys) > ext[3]:
            continue
        out.append(pts)
    return out


def bangun_graf(rail_ways):
    def key(p):
        return (round(p[0], 6), round(p[1], 6))
    g = {}
    for w in rail_ways:
        for a, b in zip(w, w[1:]):
            ka, kb = key(a), key(b)
            g.setdefault(ka, []).append(kb)
            g.setdefault(kb, []).append(ka)
    return g


def cari_rute(graf, dari, ke):
    """A* di atas graf rel OSM: geometri rute = geometri jalur aslinya."""
    def snap(p):
        return min(graf.keys(), key=lambda k: hav(k, p))
    s, gnode = snap(dari), snap(ke)
    snap_dari, snap_ke = hav(s, dari), hav(gnode, ke)
    openh = [(0.0, s)]
    came, cost = {s: None}, {s: 0.0}
    while openh:
        _, cur = heapq.heappop(openh)
        if cur == gnode:
            break
        for nb in graf[cur]:
            nc = cost[cur] + hav(cur, nb)
            if nb not in cost or nc < cost[nb]:
                cost[nb] = nc
                came[nb] = cur
                heapq.heappush(openh, (nc + hav(nb, gnode), nb))
    if gnode not in came:
        return None, snap_dari, snap_ke
    path, cur = [], gnode
    while cur is not None:
        path.append(cur)
        cur = came[cur]
    return path[::-1], snap_dari, snap_ke


def kumulatif(path):
    cum = [0.0]
    for a, b in zip(path, path[1:]):
        cum.append(cum[-1] + hav(a, b))
    return cum  # meter


def titik_pada(path, cum, frac):
    """Posisi (lon,lat) pada jarak frac * total di sepanjang rute."""
    target = clamp(frac) * cum[-1]
    lo, hi = 0, len(cum) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if cum[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    i = max(1, lo)
    seg = cum[i] - cum[i - 1]
    f = 0.0 if seg == 0 else (target - cum[i - 1]) / seg
    a, b = path[i - 1], path[i]
    return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)


def fraksi_titik(path, cum, pt):
    """Fraksi jarak titik acuan terdekat pada rute (untuk pemicu pin)."""
    best_i, best_d = 0, float("inf")
    for i, p in enumerate(path):
        dd = hav(p, pt)
        if dd < best_d:
            best_d, best_i = dd, i
    return cum[best_i] / cum[-1] if cum[-1] else 0.0, best_d


# ---------------------------------------------------------------- spec
def muat_spec(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def titik_spec(spec, nama):
    for t in spec.get("titik", []):
        if t["nama"] == nama:
            return (t["lon"], t["lat"])
    return None


def validasi(spec):
    """Kembalikan (galat[], peringatan[], info{}). Mengikuti standar PETA:
    yang gagal dicocokkan dilaporkan, tidak ditebak."""
    galat, peringatan = [], []
    tema_nama = spec.get("tema")
    if tema_nama not in TEMA:
        galat.append(f"tema tidak dikenal: {tema_nama!r} (tersedia: {', '.join(TEMA)})")
    redup = spec.get("redup_konteks", 0.35)
    if not (0.35 <= redup <= 0.55):
        galat.append(f"redup_konteks {redup} di luar rentang kerja doktrin 0,35-0,55")
    beats = spec.get("beats")
    if not beats:
        galat.append("larik beats kosong — spec PETA-GERAK wajib punya beats")
    for i, b in enumerate(beats or []):
        if b.get("durasi", 0) <= 0:
            galat.append(f"beat {i}: durasi harus > 0")
        if b.get("tahan", 0) < 0:
            galat.append(f"beat {i}: tahan tidak boleh negatif")
        kj = (b.get("kamera") or {}).get("jenis")
        if kj not in ("fly-to", "fly-along", "tetap"):
            galat.append(f"beat {i}: kamera.jenis tidak dikenal: {kj!r}")
        if kj == "fly-to":
            k = b["kamera"]
            if "pusat" not in k or "rentang_lon" not in k:
                galat.append(f"beat {i}: fly-to wajib punya pusat + rentang_lon")
        if kj == "fly-along" and not b.get("rute"):
            galat.append(f"beat {i}: fly-along wajib menyusuri segmen rute (field rute)")
        if b.get("rute") and not spec.get("rute"):
            galat.append(f"beat {i}: memakai rute tetapi spec tidak mendefinisikan rute")
        for pin in b.get("pin", []):
            nama = pin.get("titik")
            if nama and titik_spec(spec, nama) is None and ("lon" not in pin):
                galat.append(f"beat {i}: pin menunjuk titik tak dikenal: {nama!r} "
                             "(dilaporkan, tidak ditebak posisinya)")
    r = spec.get("rute")
    if r:
        for ujung in ("dari", "ke"):
            if titik_spec(spec, r[ujung]) is None:
                galat.append(f"rute.{ujung} menunjuk titik tak dikenal: {r[ujung]!r}")
    # larangan kode internal pada teks penonton (standar PETA butir 8)
    teks = [spec.get("judul") or ""]
    for b in beats or []:
        for pin in b.get("pin", []):
            teks.append(pin.get("label") or "")
    for t in teks:
        if t and POLA_KODE_INTERNAL.search(t):
            peringatan.append(f"teks penonton terindikasi kode internal: {t!r}")
    return galat, peringatan


# ---------------------------------------------------------------- garis waktu
class GarisWaktu:
    """Semua keadaan visual sebagai fungsi murni waktu t (detik)."""

    def __init__(self, spec, rute_path=None, rute_cum=None):
        self.spec = spec
        self.path, self.cum = rute_path, rute_cum
        self.beats = []
        t = 0.0
        cam = self._cam_dari(spec["kamera_awal"])
        for b in spec["beats"]:
            mulai = t
            gerak_selesai = mulai + b["durasi"]
            selesai = gerak_selesai + b.get("tahan", 0.0)
            target = self._target_kamera(b, cam)
            self.beats.append({
                "spec": b, "mulai": mulai, "gerak_selesai": gerak_selesai,
                "selesai": selesai, "cam_awal": cam, "cam_target": target,
            })
            cam = self._cam_akhir(b, target)
            t = selesai
        self.total = t
        # interval sorot (spotlight) untuk redup yang halus
        self.interval_sorot = [(x["mulai"], x["selesai"]) for x in self.beats
                               if x["spec"].get("sorot")]
        # pemicu pin: (waktu, pin, titik lonlat, fraksi rute)
        self.pin = []
        for x in self.beats:
            b = x["spec"]
            for pin in b.get("pin", []):
                pt = self._titik_pin(pin)
                if pt is None:
                    continue
                if b.get("rute") and self.path:
                    frac, _ = fraksi_titik(self.path, self.cum, pt)
                    # waktu saat tepi depan garis melewati fraksi ini
                    seg = b["rute"]
                    if seg["ke"] > seg["dari"]:
                        f = (frac - seg["dari"]) / (seg["ke"] - seg["dari"])
                    else:
                        f = 0.0
                    waktu = x["mulai"] + clamp(f) * b["durasi"]
                else:
                    waktu = x["gerak_selesai"] - 0.05
                self.pin.append({"waktu": waktu, "pin": pin, "titik": pt})

    def _cam_dari(self, k):
        return {"pusat": tuple(k["pusat"]), "rentang": float(k["rentang_lon"])}

    def _target_kamera(self, b, cam_awal):
        k = b.get("kamera") or {}
        if k.get("jenis") == "fly-to":
            return {"pusat": tuple(k["pusat"]), "rentang": float(k["rentang_lon"])}
        if k.get("jenis") == "fly-along":
            return {"pusat": cam_awal["pusat"], "rentang": float(k["rentang_lon"])}
        return dict(cam_awal)

    def _cam_akhir(self, b, target):
        k = b.get("kamera") or {}
        if k.get("jenis") == "fly-along" and b.get("rute") and self.path:
            ujung = titik_pada(self.path, self.cum, b["rute"]["ke"])
            return {"pusat": ujung, "rentang": target["rentang"]}
        return dict(target)

    def _titik_pin(self, pin):
        if "lon" in pin and "lat" in pin:
            return (pin["lon"], pin["lat"])
        return titik_spec(self.spec, pin.get("titik"))

    def _beat_pada(self, t):
        for x in self.beats:
            if t <= x["selesai"]:
                return x
        return self.beats[-1]

    def kamera(self, t):
        x = self._beat_pada(t)
        b = x["spec"]
        k = b.get("kamera") or {}
        ez = EASING.get(b.get("easing", "halus"), ease_inout_cubic)
        if t <= x["mulai"]:
            return dict(x["cam_awal"])
        if t >= x["gerak_selesai"]:
            return self._cam_akhir(b, x["cam_target"])
        p = (t - x["mulai"]) / b["durasi"]
        a, tg = x["cam_awal"], x["cam_target"]
        rentang = a["rentang"] + (tg["rentang"] - a["rentang"]) * ez(p)
        if k.get("jenis") == "fly-along" and b.get("rute") and self.path:
            kepala = titik_pada(self.path, self.cum, self.terungkap(t))
            campur = smooth(min(1.0, (t - x["mulai"]) / 1.0))
            pusat = (a["pusat"][0] + (kepala[0] - a["pusat"][0]) * campur,
                     a["pusat"][1] + (kepala[1] - a["pusat"][1]) * campur)
            return {"pusat": pusat, "rentang": rentang}
        pusat = (a["pusat"][0] + (tg["pusat"][0] - a["pusat"][0]) * ez(p),
                 a["pusat"][1] + (tg["pusat"][1] - a["pusat"][1]) * ez(p))
        return {"pusat": pusat, "rentang": rentang}

    def terungkap(self, t):
        """Fraksi rute yang sudah tergambar pada waktu t."""
        nilai = 0.0
        for x in self.beats:
            seg = x["spec"].get("rute")
            if not seg:
                continue
            if t <= x["mulai"]:
                break
            if t >= x["gerak_selesai"]:
                nilai = seg["ke"]
            else:
                p = (t - x["mulai"]) / x["spec"]["durasi"]
                nilai = seg["dari"] + (seg["ke"] - seg["dari"]) * p
                break
        return nilai

    def faktor_redup(self, t, redup_konteks):
        """1,0 = konteks penuh; redup_konteks = konteks diredupkan (sorot)."""
        RAMP = 0.45
        val = 1.0
        for (a, b) in self.interval_sorot:
            if a - RAMP <= t <= b + RAMP:
                if t < a:
                    f = redup_konteks + (1 - redup_konteks) * (1 - (t - (a - RAMP)) / RAMP)
                elif t > b:
                    f = redup_konteks + (1 - redup_konteks) * ((t - b) / RAMP)
                else:
                    f = redup_konteks
                val = min(val, f)
        return val


# ---------------------------------------------------------------- render
class Perender:
    def __init__(self, spec):
        self.spec = spec
        self.tema = TEMA[spec["tema"]]
        self.warna = {k: hx(v) for k, v in self.tema.items()
                      if isinstance(v, str) and v.startswith("#")}
        rings, rail, coast = muat_data(spec)
        # extent dunia = gabungan semua pandangan kamera + bantalan
        ext = self._extent_dunia(spec)
        self.ext = ext
        self.rings = saring_bbox(rings, ext)
        self.rail = saring_bbox(rail, ext)
        self.coast = saring_bbox(coast, ext)
        self.lat_ref = math.radians((ext[2] + ext[3]) / 2)
        # rute asli dari data OSM (graf dibangun dari SEMUA way rel di
        # berkas data, bukan hanya yang tersaring extent gambar)
        self.path, self.cum = None, None
        self.info_rute = None
        if spec.get("rute"):
            graf = bangun_graf(rail)
            dari = titik_spec(spec, spec["rute"]["dari"])
            ke = titik_spec(spec, spec["rute"]["ke"])
            path, sd, sk = cari_rute(graf, dari, ke)
            if path is None:
                raise SystemExit("peta_gerak: rute tidak ditemukan di graf rel OSM "
                                 "(dilaporkan, tidak diganti garis lurus)")
            self.path, self.cum = path, kumulatif(path)
            self.info_rute = {"panjang_km": self.cum[-1] / 1000.0,
                              "snap_dari_m": sd, "snap_ke_m": sk}
            maks = spec["rute"].get("snap_maks_m", 2000)
            if sd > maks or sk > maks:
                raise SystemExit(
                    f"peta_gerak: titik ujung rute terlalu jauh dari rel OSM "
                    f"(dari {sd:.0f} m, ke {sk:.0f} m; batas {maks} m) — dilaporkan, tidak ditebak")
        self.gw = GarisWaktu(spec, self.path, self.cum)
        self.f_judul = font("DejaVuSans-Bold.ttf", 33)
        self.f_label = font("DejaVuSans-Bold.ttf", 30)
        self.f_label_kecil = font("DejaVuSans-Bold.ttf", 25)
        self.f_sumber = font("DejaVuSans.ttf", 20)
        self.f_laut = font("DejaVuSans-Oblique.ttf", 30)

    def _extent_dunia(self, spec):
        kotak = []
        def tambah(pusat, rentang):
            lat_span = rentang * math.cos(math.radians(pusat[1])) * PIC_H / W
            kotak.append((pusat[0] - rentang / 2, pusat[0] + rentang / 2,
                          pusat[1] - lat_span / 2, pusat[1] + lat_span / 2))
        tambah(spec["kamera_awal"]["pusat"], spec["kamera_awal"]["rentang_lon"])
        for b in spec["beats"]:
            k = b.get("kamera") or {}
            if k.get("jenis") == "fly-to":
                tambah(k["pusat"], k["rentang_lon"])
        for t in spec.get("titik", []):
            kotak.append((t["lon"], t["lon"], t["lat"], t["lat"]))
        x0 = min(k[0] for k in kotak); x1 = max(k[1] for k in kotak)
        y0 = min(k[2] for k in kotak); y1 = max(k[3] for k in kotak)
        # fly-along menyusuri seluruh rute: sertakan bbox kasar titik-titik spec
        mx = (x1 - x0) * 0.10 + 0.05
        my = (y1 - y0) * 0.10 + 0.05
        return (x0 - mx, x1 + mx, y0 - my, y1 + my)

    # proyeksi lon/lat -> piksel layar untuk keadaan kamera tertentu
    def proyeksi(self, cam):
        clon, clat = cam["pusat"]
        span = cam["rentang"]
        # lebar jendela dalam derajat terproyeksi (x dikoreksi cos lat)
        def ke_layar(lon, lat):
            x = (lon - clon) * math.cos(self.lat_ref) / span * W + W / 2
            lat_span = span * math.cos(self.lat_ref) * PIC_H / W
            y = (clat - lat) / lat_span * PIC_H + PIC_H / 2
            return (x, y)
        return ke_layar

    def gambar_dasar(self, cam, faktor_redup):
        """Peta dasar (konteks) satu frame: daratan, pantai, rel konteks,
        label laut. Diredupkan menuju warna latar redup saat sorot aktif."""
        img = Image.new("RGB", (W, PIC_H), self.warna["laut"])
        dr = ImageDraw.Draw(img)
        proy = self.proyeksi(cam)
        for ring in self.rings:
            pts = [proy(lon, lat) for lon, lat in ring]
            dr.polygon(pts, fill=self.warna["darat"], outline=self.warna["tepi_darat"], width=1)
        for w_ in self.coast:
            dr.line([proy(*p) for p in w_], fill=self.warna["pantai"], width=2)
        for w_ in self.rail:
            pts = [proy(*p) for p in w_]
            dr.line(pts, fill=(255, 255, 255), width=4, joint="curve")
            dr.line(pts, fill=self.warna["rel_konteks"], width=2, joint="curve")
        for lab in self.spec.get("label_laut", []):
            x, y = proy(lab["lon"], lab["lat"])
            dr.multiline_text((x, y), lab["teks"], font=self.f_laut,
                              fill=self.warna["teks_laut"], spacing=2)
        if faktor_redup < 1.0:
            latar = Image.new("RGB", (W, PIC_H), self.warna["redup_latar"])
            img = Image.blend(latar, img, faktor_redup)
        return img

    def _kotak_teks(self, dr, xy, teks, fon, isian, teks_warna, alpha=235):
        """Label callout: kotak membulat di belakang teks, dijepit ke area aman."""
        x0t, y0t, x1t, y1t = dr.textbbox((0, 0), teks, font=fon)
        tw, th = x1t - x0t, y1t - y0t
        pad_x, pad_y = 14, 8
        x, y = xy
        x = clamp(x, AMAN_X, W - AMAN_X - tw - 2 * pad_x)
        y = clamp(y, AMAN_Y, PIC_H - AMAN_Y - th - 2 * pad_y)
        layer = Image.new("RGBA", (W, PIC_H), (0, 0, 0, 0))
        dl = ImageDraw.Draw(layer)
        dl.rounded_rectangle([x, y, x + tw + 2 * pad_x, y + th + 2 * pad_y],
                             radius=8, fill=isian + (alpha,))
        dl.text((x + pad_x - x0t, y + pad_y - y0t), teks, font=fon, fill=teks_warna + (255,))
        return layer

    def _gambar_pin(self, layer, x, y_tip, gaya, alpha):
        dr = ImageDraw.Draw(layer)
        aksen = self.warna["aksen"] + (alpha,)
        putih = (255, 255, 255, alpha)
        tinta = self.warna["tinta"] + (alpha,)
        if gaya == "bintang":
            R, r = 27, 11.5
            pts = []
            for i in range(10):
                ang = -math.pi / 2 + i * math.pi / 5
                rad = R if i % 2 == 0 else r
                pts.append((x + rad * math.cos(ang), y_tip + rad * math.sin(ang)))
            dr.polygon([(px, py + 3) for px, py in pts], fill=putih)
            dr.polygon(pts, fill=aksen)
        elif gaya == "titik":
            r = 8
            dr.ellipse([x - r - 2, y_tip - r - 2, x + r + 2, y_tip + r + 2], fill=putih)
            dr.ellipse([x - r, y_tip - r, x + r, y_tip + r], fill=tinta)
        else:  # pin tetesan
            r = 17
            cy = y_tip - 34
            dr.polygon([(x - r * 0.72, cy + r * 0.55), (x + r * 0.72, cy + r * 0.55), (x, y_tip)],
                       fill=putih)
            dr.ellipse([x - r - 2.5, cy - r - 2.5, x + r + 2.5, cy + r + 2.5], fill=putih)
            dr.polygon([(x - r * 0.66, cy + r * 0.5), (x + r * 0.66, cy + r * 0.5), (x, y_tip - 2)],
                       fill=aksen)
            dr.ellipse([x - r, cy - r, x + r, cy + r], fill=aksen)
            dr.ellipse([x - 6, cy - 6, x + 6, cy + 6], fill=putih)

    def frame(self, t):
        spec = self.spec
        stutter = spec.get("stutter12", False)
        tg = math.floor(t * 12) / 12 if stutter else t  # waktu lapisan grafis
        cam = self.gw.kamera(t)
        redup = self.gw.faktor_redup(t, spec.get("redup_konteks", 0.35))
        img = self.gambar_dasar(cam, redup)
        proy = self.proyeksi(cam)
        lapis = Image.new("RGBA", (W, PIC_H), (0, 0, 0, 0))
        dr = ImageDraw.Draw(lapis)
        # --- rute menggambar diri (geometri asli) ---
        if self.path:
            frac = self.gw.terungkap(tg)
            if frac > 0:
                kepala_pt = titik_pada(self.path, self.cum, frac)
                # titik-titik jalur sampai kepala
                target = frac * self.cum[-1]
                pts = []
                for i, c in enumerate(self.cum):
                    if c <= target:
                        pts.append(self.path[i])
                    else:
                        break
                pts.append(kepala_pt)
                layar = [proy(*p) for p in pts]
                if len(layar) >= 2:
                    dr.line(layar, fill=(255, 255, 255, 255), width=9, joint="curve")
                    dr.line(layar, fill=self.warna["aksen"] + (255,), width=5, joint="curve")
                hx_, hy_ = proy(*kepala_pt)
                dr.ellipse([hx_ - 7, hy_ - 7, hx_ + 7, hy_ + 7], fill=self.warna["aksen"] + (255,),
                           outline=(255, 255, 255, 255), width=2)
        # --- pin + label callout ---
        for entri in self.gw.pin:
            pin, pt = entri["pin"], entri["titik"]
            gaya = pin.get("gaya", "pin")
            if tg < entri["waktu"]:
                continue
            x, y = proy(*pt)
            if gaya == "titik":
                q = clamp((tg - entri["waktu"]) / 0.25)
                alpha = int(255 * q)
                if alpha:
                    self._gambar_pin(lapis, x, y, gaya, alpha)
                label_mulai = entri["waktu"] + 0.15
            else:
                q = clamp((tg - entri["waktu"]) / 0.55)
                y_tip = y - (1 - ease_out_cubic(q)) * 52
                alpha = int(255 * min(1, q * 1.8))
                if alpha:
                    self._gambar_pin(lapis, x, y_tip, gaya, alpha)
                label_mulai = entri["waktu"] + 0.5
            teks_label = pin.get("label")
            if teks_label and tg >= label_mulai:
                la = clamp((tg - label_mulai) / 0.3)
                fon = self.f_label if gaya != "titik" else self.f_label_kecil
                pos = pin.get("label_pos", "kanan")
                dx = {"kanan": 22, "kiri": -22, "atas": 0, "bawah": 0}[pos]
                dy = {"kanan": -16, "kiri": -16, "atas": -58, "bawah": 18}[pos]
                if pos == "kiri":
                    tw = dr.textlength(teks_label, font=fon)
                    dx = -22 - tw - 28
                kotak = self._kotak_teks(dr, (x + dx, y + dy), teks_label, fon,
                                         self.warna["label_latar"],
                                         self.warna["label_teks"],
                                         alpha=int(235 * la))
                lapis.alpha_composite(kotak)
        img.paste(Image.alpha_composite(img.convert("RGBA"), lapis).convert("RGB"), (0, 0))
        dr2 = ImageDraw.Draw(img, "RGBA")
        # --- judul (dikecilkan sampai muat di area aman) ---
        judul = spec.get("judul")
        if judul:
            ukuran = 33
            while ukuran > 18:
                fon = font("DejaVuSans-Bold.ttf", ukuran)
                if dr2.textlength(judul, font=fon) + 28 <= W - 2 * AMAN_X:
                    break
                ukuran -= 2
            fon = font("DejaVuSans-Bold.ttf", ukuran)
            tw = dr2.textlength(judul, font=fon)
            dr2.rounded_rectangle([AMAN_X, AMAN_Y, AMAN_X + tw + 28, AMAN_Y + ukuran + 20],
                                  radius=8, fill=self.warna["label_latar"] + (242,),
                                  outline=self.warna["tepi_darat"] + (255,), width=1)
            dr2.text((AMAN_X + 14, AMAN_Y + 8), judul, font=fon, fill=self.warna["tinta"])
        # --- baris sumber wajib (di dalam area aman) ---
        sumber = spec.get("sumber_teks") or self.tema["sumber"]
        dr2.text((AMAN_X, PIC_H - AMAN_Y - 24), sumber, font=self.f_sumber,
                 fill=self.warna["sumber_teks"])
        # --- susun ke kanvas penuh: pita bawah polos tinta ---
        kanvas = Image.new("RGB", (W, H), self.warna["pita"])
        kanvas.paste(img, (0, 0))
        return kanvas

    def render(self, keluar, dir_frame=None):
        total_frame = int(round(self.gw.total * FPS))
        cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
               "-preset", "medium", "-movflags", "+faststart", keluar]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        if dir_frame:
            os.makedirs(dir_frame, exist_ok=True)
        for i in range(total_frame):
            t = i / FPS
            fr = self.frame(t)
            proc.stdin.write(fr.tobytes())
            if dir_frame and i % FPS == 0:
                fr.save(os.path.join(dir_frame, f"detik-{i // FPS:03d}.png"))
        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise SystemExit(f"peta_gerak: ffmpeg gagal (rc={rc})")
        return total_frame


# ---------------------------------------------------------------- CLI
def main():
    ap = argparse.ArgumentParser(description="Renderer PETA-GERAK deterministik")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_cek = sub.add_parser("cek", help="validasi spec + laporkan resolusi data")
    p_cek.add_argument("spec")
    p_ren = sub.add_parser("render", help="render spec menjadi MP4")
    p_ren.add_argument("spec")
    p_ren.add_argument("-o", "--keluar", required=True)
    p_ren.add_argument("--dir-frame", default=None,
                       help="simpan juga 1 PNG per detik ke folder ini")
    args = ap.parse_args()
    spec = muat_spec(args.spec)
    galat, peringatan = validasi(spec)
    for g in galat:
        print("GALAT:", g)
    for p in peringatan:
        print("PERINGATAN:", p)
    if galat:
        sys.exit(1)
    r = Perender(spec)
    if r.info_rute:
        ir = r.info_rute
        print(f"rute: {ir['panjang_km']:.1f} km dari geometri rel OSM "
              f"(snap dari {ir['snap_dari_m']:.0f} m, ke {ir['snap_ke_m']:.0f} m)")
    print(f"durasi total: {r.gw.total:.2f} dtk ({int(round(r.gw.total * FPS))} frame @ {FPS}fps)")
    print(f"pin terpemicu: {len(r.gw.pin)}; interval sorot: {len(r.gw.interval_sorot)}")
    if args.cmd == "render":
        n = r.render(args.keluar, args.dir_frame)
        print(f"SELESAI: {args.keluar} ({n} frame)")


if __name__ == "__main__":
    main()
