#!/usr/bin/env python3
"""GERBANG G0: Validator Dossier Topik & Claim Ledger (Phase 0.12).

Gagal (exit code 1) apabila ditemukan pelanggaran terhadap:
- Struktur & kelengkapan scope/sources/dossier/CEK_MANUSIA
- Klaim terpakai berstatus bukan TERVERIFIKASI / BERBEDA
- Klaim terverifikasi memiliki <2 domain independen atau 0 sumber Tier 1/2
- Sumber berasal dari domain/path terlarang (Wikipedia sebagai verifikasi, forum, Reddit, Quora, blog, medsos)
- Angka tanpa satuan atau tanpa catatan konversi bila mengandung konversi
- Label chip > 32 karakter
- jangan_diklaim < 5 butir
- tanggal_verifikasi != hari ini
- Superlatif ("satu-satunya", "pertama", "tercepat", "terpanas", "tidak pernah", "semua") tanpa dukungan Tier 1/2
"""
import argparse
import datetime
import json
import os
import re
import sys
from urllib.parse import urlparse

FORBIDDEN_DOMAINS = {
    "reddit.com", "quora.com", "scribd.com", "wikiwand.com", "wikimedia.org",
    "youtube.com", "youtu.be", "tiktok.com", "facebook.com", "instagram.com",
    "x.com", "twitter.com", "brainly.co.id", "quizlet.com", "chegg.com",
    "coursehero.com", "medium.com", "blogspot.com", "wordpress.com",
}
TIER3_ONLY_DOMAINS = {"wikipedia.org", "id.wikipedia.org", "en.wikipedia.org"}
SUPERLATIVE_RE = re.compile(
    r"\b(satu-satunya|pertama|tercepat|terpanas|terbesar|terkecil|tidak pernah|tak pernah|semua)\b",
    re.I,
)


def _domain(url: str) -> str:
    netloc = urlparse(url).netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    # Collapse subdomains to registered domain when standard two-part/edu/gov/ac.uk
    parts = netloc.split(".")
    if len(parts) >= 3 and parts[-2] in ("co", "ac", "gov", "org", "edu"):
        return ".".join(parts[-3:])
    if len(parts) >= 2:
        return ".".join(parts[-2:])
    return netloc


def _is_forbidden_url(url: str) -> str:
    u_low = url.lower()
    dom = _domain(url)
    for bad in FORBIDDEN_DOMAINS:
        if dom == bad or u_low.startswith(f"https://{bad}") or f".{bad}" in u_low:
            return f"domain terlarang ({bad})"
    if any(t3 in dom for t3 in TIER3_ONLY_DOMAINS):
        return f"Wikipedia tidak dihitung sebagai verifikasi ({dom})"
    if "/blog/" in u_low:
        return f"URL path '/blog/' dilarang sebagai sumber verifikasi ({url})"
    return ""


def lint_dossier(dossier_dir: str, expected_date: str = None) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    req_files = ["scope.md", "sources.json", "dossier.json", "dossier.md", "CEK_MANUSIA.md"]
    for rf in req_files:
        p = os.path.join(dossier_dir, rf)
        if not os.path.exists(p):
            errors.append(f"Berkas wajib tidak ditemukan: {p}")
    if errors:
        return errors, warnings

    sources_data = json.load(open(os.path.join(dossier_dir, "sources.json"), encoding="utf-8"))
    dos = json.load(open(os.path.join(dossier_dir, "dossier.json"), encoding="utf-8"))

    # 1. Check verification date == today
    today_str = expected_date or datetime.date.today().isoformat()
    ver_date = str(dos.get("tanggal_verifikasi", "")).strip()
    if ver_date != today_str:
        errors.append(f"tanggal_verifikasi '{ver_date}' bukan tanggal hari ini '{today_str}'")

    # 2. Check opened sources (Rule 0.3)
    opened = [s for s in sources_data.get("opened_sources", []) if int(s.get("http_status", 0)) == 200]
    if len(opened) < 10:
        errors.append(f"Jumlah sumber dibuka HTTP 200 hanya {len(opened)} (minimal 10).")
    opened_domains = {_domain(s["url"]) for s in opened}
    if len(opened_domains) < 5:
        errors.append(f"Domain sumber berbeda hanya {len(opened_domains)} ({sorted(opened_domains)}), minimal 5.")
    tier1_cnt = sum(1 for s in opened if int(s.get("tier", 3)) == 1)
    if tier1_cnt < 3:
        errors.append(f"Sumber Tier 1 hanya {tier1_cnt}, minimal 3.")
    for s in opened:
        bad = _is_forbidden_url(s.get("url", ""))
        if bad:
            errors.append(f"Sumber dibuka melanggar aturan 0.2: {bad} -> {s.get('url')}")

    # 3. Check required dossier keys (Rule 0.11)
    for k in (
        "pertanyaan", "jawaban_singkat", "anggapan_keliru", "mekanisme",
        "angka_kunci", "twist", "angka_berbeda", "jangan_diklaim",
        "glosarium", "visual_per_beat", "aset_diperlukan", "label_chip", "klaim",
    ):
        if k not in dos or not dos[k]:
            errors.append(f"dossier.json kehilangan atau mengosongkan field '{k}'")

    jdk = dos.get("jangan_diklaim", [])
    if len(jdk) < 5:
        errors.append(f"jangan_diklaim hanya {len(jdk)} butir (minimal 5).")

    # 4. Label chip length <= 32 chars (Rule 0.11 & 0.12)
    for idx, lbl in enumerate(dos.get("label_chip", []), 1):
        txt = lbl if isinstance(lbl, str) else str(lbl.get("text", ""))
        if not txt.strip():
            errors.append(f"label_chip[{idx}] kosong")
        elif len(txt.strip()) > 32:
            errors.append(f"label_chip[{idx}] '{txt}' panjang {len(txt.strip())} > 32 karakter")

    # 5. Validate claim ledger (Rules 0.4 - 0.12)
    claims = dos.get("klaim", [])
    claim_map = {}
    used_claim_ids = set()
    for step in dos.get("mekanisme", []):
        if isinstance(step, dict):
            for cid in step.get("klaim_ids", []):
                used_claim_ids.add(cid)

    for c in claims:
        cid = c.get("id", "?")
        claim_map[cid] = c
        st = str(c.get("status", "")).upper()
        used = bool(c.get("dipakai_di_narasi", False)) or (cid in used_claim_ids)

        if used and st not in ("TERVERIFIKASI", "BERBEDA"):
            errors.append(f"Klaim terpakai {cid} berstatus '{st}' (hanya TERVERIFIKASI/BERBEDA yang boleh masuk narasi/mekanisme)")

        if st in ("TERVERIFIKASI", "BERBEDA"):
            srcs = c.get("sumber", [])
            doms = set()
            has_t12 = False
            for src in srcs:
                u = src.get("url", "")
                bad = _is_forbidden_url(u)
                if bad:
                    errors.append(f"{cid}: sumber melanggar aturan: {bad}")
                doms.add(_domain(u))
                tier = int(src.get("tier", 3))
                if tier in (1, 2):
                    has_t12 = True
                cup = str(src.get("cuplikan", "")).strip()
                if len(cup.split()) > 15:
                    errors.append(f"{cid}: cuplikan audit > 15 kata ({len(cup.split())} kata)")
            if len(doms) < 2:
                errors.append(f"{cid}: hanya memiliki {len(doms)} domain independen ({sorted(doms)}), minimal 2.")
            if not has_t12:
                errors.append(f"{cid}: tidak memiliki sumber Tier 1 atau Tier 2.")

        if st == "BERBEDA" and not str(c.get("catatan_beda", "")).strip():
            errors.append(f"{cid}: status BERBEDA wajib mengisi catatan_beda.")

        # Numeric + unit check
        if c.get("nilai") is not None and not str(c.get("satuan", "")).strip():
            errors.append(f"{cid}: angka '{c.get('nilai')}' tidak memiliki satuan.")
        if c.get("konversi") and not (isinstance(c["konversi"], dict) and c["konversi"].get("rumus")):
            errors.append(f"{cid}: konversi tanpa field rumus.")

        # Superlative check
        ktxt = str(c.get("klaim", ""))
        if used and SUPERLATIVE_RE.search(ktxt):
            if not c.get("superlatif_didukung", False):
                errors.append(f"{cid}: mengandung kata superlatif/mutlak dalam '{ktxt}' tanpa flag superlatif_didukung=true dari Tier 1/2.")

    for cid in used_claim_ids:
        if cid not in claim_map:
            errors.append(f"mekanisme mereferensikan klaim ID '{cid}' yang tidak ada di klaim[]")

    if len(claims) < 5:
        errors.append(f"Ledger hanya berisi {len(claims)} klaim; terlalu tipis.")

    return errors, warnings


def main():
    ap = argparse.ArgumentParser(description="Lint Phase 0 Topic Dossier (Gerbang G0)")
    ap.add_argument("dossier_dir", help="Path to dossier/<slug>/ directory")
    ap.add_argument("--date", default=None, help="Override expected verification date YYYY-MM-DD")
    args = ap.parse_args()

    errs, warns = lint_dossier(args.dossier_dir, expected_date=args.date)
    for w in warns:
        print("[WARN]", w)
    for e in errs:
        print("[ERROR]", e)
    if errs:
        print(f"G0 LINT DOSSIER GAGAL: {len(errs)} error(s)")
        sys.exit(1)
    print("G0 LINT DOSSIER LULUS: 0 errors!")


if __name__ == "__main__":
    main()
