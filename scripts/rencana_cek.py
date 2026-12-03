#!/usr/bin/env python3
"""rencana_cek.py — lint kontrak rencana shot mode dokumenter story-and-shots.

Subperintah:
  lint   <shot_plan.json>   validasi rencana shot terhadap skema + aturan kejujuran kelas visual
  skema                     cetak ringkasan skema kontrak shot_plan.json

Hanya stdlib. Kontrak dan aturan lengkapnya di `references/mode-dokumenter.md`.
Lint ini GERBANG, bukan penasihat: pelanggaran = GAGAL (exit 1), rencana tidak
boleh turun ke footage-finder sebelum LOLOS. Jalankan dengan
`python3 -I scripts/rencana_cek.py lint <berkas>`.
"""
import argparse
import json
import sys

JENIS_BEAT = ["LOKASI", "DATA", "RANGKAIAN", "ADEGAN", "TOKOH", "DOKUMEN"]
KELAS = ["FOOTAGE", "POTONGAN-VIDEO", "ARSIP-STILL", "POTONGAN-KORAN",
         "ARTEFAK-DATA", "PETA", "SKEMA", "ILUSTRASI-GENERATE", "ANIMASI"]
RUTE = ["cari", "arsip", "berkas-asli", "buat", "generate"]
RUTE_ASLI = ["cari", "arsip", "berkas-asli"]  # rute yang mengantarkan berkas yang sudah ada

SKEMA_SHOT = {
    "id": "string, unik (mis. SH01)",
    "baris": "list id baris naskah yang dicakup shot ini (mis. [\"S06\"])",
    "jenis_beat": "salah satu JENIS_BEAT",
    "kelas": "salah satu KELAS — keputusan kelas visual, dikunci saat rencana",
    "rute": "salah satu RUTE — cara kelas itu diisi",
    "klaim_narasi": "klaim yang dibawa baris naskah (satu sumber kebenaran, dirujuk by ID)",
    "bukti_visual": "bukti yang wajib terlihat di frame untuk membuktikan klaim itu",
    "perangkat": "null, atau {ref: id perangkat, progres: status progres pada kemunculan ini}",
    "durasi": "angka > 0 — anggaran durasi shot (detik)",
    "alasan_penyimpangan": "string bila kelas menyimpang dari bawaan jenis beat-nya; selain itu null/kosong",
    "catatan": "string bebas (opsional)",
}


def muat(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def lint(path):
    try:
        plan = muat(path)
    except OSError as e:
        print(f"# berkas tidak terbaca: {e}")
        print("RENCANA: GAGAL")
        return 1
    except json.JSONDecodeError as e:
        print(f"# JSON tidak sah: {e}")
        print("RENCANA: GAGAL")
        return 1

    temuan = []   # (penunjuk, kode, detail) — pelanggaran, menggagalkan
    catatan = []  # (penunjuk, detail) — peringatan, tidak menggagalkan

    def salah(sid, kode, detail):
        temuan.append((sid, kode, detail))

    if not isinstance(plan, dict):
        salah("-", "skema", "akar berkas harus objek JSON")
        plan = {}
    naskah = plan.get("naskah") or {}
    baris_sah = naskah.get("baris")
    if not isinstance(baris_sah, list) or not baris_sah:
        salah("-", "skema", "naskah.baris harus list id baris naskah terkunci (cakupan diperiksa terhadap daftar ini)")
        baris_sah = []
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        salah("-", "skema", "shots harus list berisi minimal satu shot")
        shots = []
    perangkat = plan.get("perangkat") or []

    # --- skema per shot + aturan kelas ---
    ids = set()
    tercakup = set()
    for i, s in enumerate(shots):
        if not isinstance(s, dict):
            salah(f"shots[{i}]", "skema", "shot harus objek")
            continue
        sid = s.get("id") or f"shots[{i}]"
        if not s.get("id"):
            salah(sid, "skema", "id shot hilang")
        elif s["id"] in ids:
            salah(sid, "skema", "id shot ganda")
        ids.add(s.get("id"))

        baris = s.get("baris")
        if not isinstance(baris, list) or not baris:
            salah(sid, "skema", "baris harus list berisi minimal satu id baris naskah")
            baris = []
        for b in baris:
            if b not in baris_sah:
                salah(sid, "skema", f"baris {b} tidak ada di naskah.baris")
            tercakup.add(b)

        jenis = s.get("jenis_beat")
        if jenis not in JENIS_BEAT:
            salah(sid, "skema", f"jenis_beat {jenis!r} tidak dikenal (pilihan: {', '.join(JENIS_BEAT)})")

        kelas = s.get("kelas")
        if kelas not in KELAS:
            salah(sid, "tanpa-kelas", f"kelas {kelas!r} kosong/tidak dikenal — setiap shot wajib punya kelas visual terkunci "
                                      f"(pilihan: {', '.join(KELAS)})")
        rute = s.get("rute")
        if rute not in RUTE:
            salah(sid, "skema", f"rute {rute!r} tidak dikenal (pilihan: {', '.join(RUTE)})")

        if not (s.get("klaim_narasi") or "").strip():
            salah(sid, "skema", "klaim_narasi kosong — klaim ditulis sekali di sini, tahap sesudahnya merujuk, tidak menulis ulang")
        if not (s.get("bukti_visual") or "").strip():
            salah(sid, "skema", "bukti_visual kosong — tuntutan bukti harus dinyatakan saat rencana, bukan ditemukan saat pencarian")
        dur = s.get("durasi")
        if not isinstance(dur, (int, float)) or isinstance(dur, bool) or dur <= 0:
            salah(sid, "skema", f"durasi {dur!r} harus angka > 0")

        alasan = (s.get("alasan_penyimpangan") or "").strip()

        # Aturan kejujuran kelas (mode-dokumenter.md §3)
        if kelas == "ARTEFAK-DATA" and rute in RUTE and rute != "berkas-asli":
            salah(sid, "artefak-bukan-asli",
                  f"kelas ARTEFAK-DATA dengan rute {rute!r} — artefak data selalu berkas asli (rute 'berkas-asli'), "
                  "tidak pernah digambar atau di-generate ulang")
        if jenis == "DATA" and kelas == "ILUSTRASI-GENERATE":
            salah(sid, "data-digambar-ulang",
                  "beat DATA direncanakan sebagai ILUSTRASI-GENERATE — data adalah bukti: pakai berkas aslinya "
                  "(ARTEFAK-DATA) atau gambar ulang angkanya sebagai SKEMA dari lembar fakta")
        if kelas == "POTONGAN-KORAN" and rute in RUTE and rute not in RUTE_ASLI:
            salah(sid, "data-digambar-ulang",
                  f"kelas POTONGAN-KORAN dengan rute {rute!r} — potongan koran yang dihadirkan sebagai bukti harus berkas aslinya")
        if jenis == "LOKASI" and kelas in KELAS and kelas != "PETA" and not alasan:
            salah(sid, "lokasi-bukan-peta",
                  f"beat LOKASI berkelas {kelas} tanpa alasan_penyimpangan — peta adalah bawaan pertama untuk beat lokasi; "
                  "menyimpang boleh, alasannya wajib tertulis")

        pr = s.get("perangkat")
        if pr is not None:
            if not isinstance(pr, dict) or not pr.get("ref"):
                salah(sid, "skema", "perangkat harus null atau {ref, progres}")
            elif not (pr.get("progres") or "").strip():
                salah(sid, "skema", f"perangkat {pr['ref']}: status progres pada kemunculan ini kosong")

    # --- perangkat berulang ---
    urutan = {s.get("id"): i for i, s in enumerate(shots) if isinstance(s, dict)}
    dev_by_id = {}
    for d in perangkat:
        if isinstance(d, dict) and d.get("id"):
            dev_by_id[d["id"]] = d
    for s in shots:
        if isinstance(s, dict):
            pr = s.get("perangkat")
            if isinstance(pr, dict) and pr.get("ref") and pr["ref"] not in dev_by_id:
                salah(s.get("id") or "-", "skema", f"perangkat {pr['ref']} tidak terdaftar di daftar perangkat")

    intro = {}  # id perangkat timeline -> indeks shot pengenal
    for d in perangkat:
        if not isinstance(d, dict) or d.get("jenis") != "timeline":
            continue
        did = d.get("id")
        di = d.get("diperkenalkan_di")
        if di not in urutan:
            salah(did or "-", "skema", f"perangkat timeline {did}: diperkenalkan_di {di!r} tidak menunjuk shot mana pun")
        else:
            intro[did] = urutan[di]
        muncul = [s.get("id") for s in shots
                  if isinstance(s, dict) and isinstance(s.get("perangkat"), dict)
                  and s["perangkat"].get("ref") == did]
        if set(muncul) != set(d.get("kemunculan") or []):
            salah(did or "-", "perangkat-tak-konsisten",
                  f"daftar kemunculan perangkat {did} {d.get('kemunculan')} tidak sama dengan shot yang merujuknya {muncul}")
        if di and di not in muncul:
            salah(did or "-", "perangkat-tak-konsisten",
                  f"shot pengenal {di} tidak merujuk perangkat {did} itu sendiri")

    for i, s in enumerate(shots):
        if not isinstance(s, dict) or s.get("jenis_beat") != "RANGKAIAN":
            continue
        aktif = [did for did, ii in intro.items() if ii <= i]
        if not aktif:
            continue
        ref = (s.get("perangkat") or {}).get("ref") if isinstance(s.get("perangkat"), dict) else None
        if ref not in aktif:
            salah(s.get("id") or "-", "timeline-tidak-kembali",
                  f"beat RANGKAIAN sesudah perangkat timeline ({', '.join(aktif)}) diperkenalkan tidak memuat kemunculannya — "
                  "diagram rangkaian wajib kembali dengan progres pada setiap beat event baru")

    # --- cakupan naskah ---
    for b in baris_sah:
        if b not in tercakup:
            salah(b, "baris-tak-tercakup", "baris naskah terkunci ini tidak dicakup shot mana pun")

    # --- peringatan (tidak menggagalkan) ---
    total = sum(s["durasi"] for s in shots
                if isinstance(s, dict) and isinstance(s.get("durasi"), (int, float))
                and not isinstance(s.get("durasi"), bool))
    target = plan.get("target_durasi")
    if isinstance(target, (int, float)) and target > 0 and abs(total - target) > 0.10 * target:
        catatan.append(("-", f"total anggaran durasi {total:.1f} dtk menyimpang >10% dari target {target} dtk"))
    for s in shots:
        if isinstance(s, dict) and s.get("kelas") == "PETA" and s.get("rute") == "generate":
            catatan.append((s.get("id") or "-", "peta ber-rute generate: peta data spasial lazimnya dibuat (rute 'buat') "
                                                "dari data peta, bukan di-generate sebagai gambar"))

    for sid, kode, detail in temuan:
        print(f"{sid}\t[{kode}]\t{detail}")
    for sid, detail in catatan:
        print(f"{sid}\t[catat]\t{detail}")
    print(f"# shot: {len(shots)} · baris tercakup: {len(tercakup & set(baris_sah))}/{len(baris_sah)} · "
          f"total durasi: {total:.1f} dtk")
    print(f"# pelanggaran: {len(temuan)} · peringatan: {len(catatan)}")
    print(f"RENCANA: {'GAGAL' if temuan else 'LOLOS'}")
    return 1 if temuan else 0


def cmd_skema():
    print("shot_plan.json — kontrak mode dokumenter (references/mode-dokumenter.md)")
    print("akar: {proyek, naskah: {berkas, baris: [id baris terkunci]}, perangkat: [...], shots: [...], target_durasi (opsional)}")
    print("perangkat: {id, jenis: 'timeline', nama, diperkenalkan_di: id shot, kemunculan: [id shot]}")
    print("per shot:")
    for k, v in SKEMA_SHOT.items():
        print(f"  {k}: {v}")
    print(f"JENIS_BEAT: {', '.join(JENIS_BEAT)}")
    print(f"KELAS: {', '.join(KELAS)}")
    print(f"RUTE: {', '.join(RUTE)}")
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("perintah", choices=["lint", "skema"], nargs="?")
    p.add_argument("berkas", nargs="*")
    a = p.parse_args()
    if not a.perintah:
        p.print_help()
        return 2
    if a.perintah == "skema":
        return cmd_skema()
    if not a.berkas:
        print("lint butuh satu berkas shot_plan.json")
        return 2
    return lint(a.berkas[0])


if __name__ == "__main__":
    sys.exit(main())
