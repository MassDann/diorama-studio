#!/usr/bin/env python3
"""GERBANG G1: Validator Naskah terhadap Dossier & Ledger (Fase 1.3).

Gagal (exit code 1) jika ditemukan:
- Kata terlarang: Rujukan, Referensi, et al, dkk, ibid, == wiki headers
- Tanda kurung () atau kurung siku []
- Tanda kutip ganda "..." berisi frasa asing / Inggris
- URL (http://, https://, www.)
- Kata Inggris di luar glosarium dossier (istilah glosarium max 1x & berpasangan padanan Indonesia)
- Judul tertanam di tengah kalimat (di luar kalimat pembuka ke-1)
- Kalimat duplikat
- Angka yang tidak ada di claim ledger / angka_berbeda
- Frasa terlarang dari jangan_diklaim (klaim sesat yang ditegaskan tanpa konteks koreksi)
- Jumlah kata di luar 6-18 per kalimat atau jumlah highlight '*' > 2 frasa per kalimat
"""
import argparse
import json
import os
import re
import sys

BANNED_CITATIONS_RE = re.compile(r"\b(rujukan|referensi|et\s+al\.?|dkk\.?|ibid\.?)\b|==", re.I)
URL_RE = re.compile(r"https?://|www\.", re.I)
QUOTED_FOREIGN_RE = re.compile(r'"([^"]+)"')
# Common English stop/content words likely to slip in from EN Wikipedia/papers
COMMON_ENGLISH_RE = re.compile(
    r"\b(?:the|is|are|was|were|of|and|for|with|from|between|because|while|during|when|where|"
    r"potentially|habitable|exoplanets|dynamical|evolution|resonances|spin-orbit|gravitational|"
    r"locking|despinning|despun|braking|acceleration|synchronous|rotation|retrograde|prograde|"
    r"moon|earth|dark|side|far|near|satellite|spacecraft|orbiting|velocity|actually|always)\b",
    re.I,
)


def _normalize_num(tok: str) -> str:
    return tok.replace(",", ".").strip()


def _extract_allowed_numbers(dossier: dict) -> set[str]:
    nums = set()
    for c in dossier.get("klaim", []):
        if str(c.get("status", "")).upper() not in ("TERVERIFIKASI", "BERBEDA"):
            continue
        for field in (c.get("klaim", ""), c.get("nilai_satuan", ""), c.get("catatan_beda", "")):
            for m in re.findall(r"\d+(?:[.,]\d+)?", str(field)):
                nums.add(_normalize_num(m))
        if c.get("nilai") is not None:
            nums.add(_normalize_num(str(c["nilai"])))
        conv = c.get("konversi")
        if isinstance(conv, dict) and conv.get("hasil_nilai") is not None:
            nums.add(_normalize_num(str(conv["hasil_nilai"])))
    for ab in dossier.get("angka_berbeda", []):
        for field in ab.values():
            for m in re.findall(r"\d+(?:[.,]\d+)?", str(field)):
                nums.add(_normalize_num(m))
    # Small structural ratios from narrative grammar (e.g. 1 putaran, 1:1) if explicitly in dossier
    return nums


def lint_script(sb_or_script_path: str, dossier_json_path: str) -> list[str]:
    errors: list[str] = []
    dos = json.load(open(dossier_json_path, encoding="utf-8"))

    if sb_or_script_path.lower().endswith(".json"):
        sb = json.load(open(sb_or_script_path, encoding="utf-8"))
        title = sb.get("title", dos.get("pertanyaan", ""))
        shots = sb.get("shots", [])
        lines = [(s.get("id", f"shot_{i}"), s.get("narration", "")) for i, s in enumerate(shots, 1)]
    else:
        raw_lines = [ln.strip() for ln in open(sb_or_script_path, encoding="utf-8") if ln.strip()]
        title = dos.get("pertanyaan", "")
        lines = []
        for i, ln in enumerate(raw_lines, 1):
            m = re.match(r"^\[([^\]]+)\]\s*(?:\([^)]*\))?\s*(.*)$", ln)
            lines.append((m.group(1), m.group(2)) if m else (f"line_{i}", ln))

    if not lines:
        return ["Naskah kosong (0 kalimat)."]

    glossary_terms = {g["istilah"].lower(): g["padanan"].lower() for g in dos.get("glosarium", []) if "istilah" in g}
    glossary_counts = {k: 0 for k in glossary_terms}
    allowed_nums = _extract_allowed_numbers(dos)
    seen_norm = set()

    # Negative phrases banned unless clearly negated; plus strict banned claim phrases
    banned_substrings = [
        "gravitational locking",
        "tidal despinning",
        "spin-orbit resonances",
        "potentially habitable exoplanets",
        "data rekayasa modern",
    ]
    # Also forbid assertive 'semua bulan' or unnegated 'sisi gelap'
    title_core = re.sub(r"[^\w\s]", "", title).strip().lower()

    for idx, (sid, text) in enumerate(lines, 1):
        plain = text.replace("*", "").strip()

        if BANNED_CITATIONS_RE.search(plain):
            errors.append(f"{sid}: mengandung rujukan/akademik terlarang ('{plain}')")
        if "(" in plain or ")" in plain or "[" in plain or "]" in plain:
            errors.append(f"{sid}: mengandung tanda kurung '()'/'[]' terlarang ('{plain}')")
        if URL_RE.search(plain):
            errors.append(f"{sid}: mengandung URL ('{plain}')")

        for qm in QUOTED_FOREIGN_RE.findall(plain):
            if COMMON_ENGLISH_RE.search(qm) or not re.search(r"[aeiou]", qm.lower()):
                errors.append(f"{sid}: kutipan ganda berisi frasa asing/Inggris (\"{qm}\")")

        # Check title embedded inside later sentences (allowed ONLY as opening question idx==1)
        plain_core = re.sub(r"[^\w\s]", "", plain).strip().lower()
        if idx > 1 and len(title_core) >= 12 and title_core in plain_core:
            errors.append(f"{sid}: judul tertanam di tengah kalimat setelah kalimat pembuka")

        # Duplicate sentence check
        if plain_core in seen_norm:
            errors.append(f"{sid}: kalimat duplikat ('{plain}')")
        seen_norm.add(plain_core)

        # Highlight count (max 2 *phrases* per sentence)
        hl_phrases = re.findall(r"\*[^*]+\*", text)
        if len(hl_phrases) > 2:
            errors.append(f"{sid}: terdapat {len(hl_phrases)} frasa *bintang* (maks 2 per kalimat)")
        if text.count("*") % 2 != 0:
            errors.append(f"{sid}: tanda '*' tidak berpasangan")

        # Sentence length check (6-18 words)
        wc = len(plain.split())
        if not (6 <= wc <= 18):
            errors.append(f"{sid}: panjang kalimat {wc} kata di luar rentang 6-18 kata ('{plain}')")

        # Numbers check against verified ledger & angka_berbeda
        for nm in re.findall(r"\d+(?:[.,]\d+)?", plain):
            if _normalize_num(nm) not in allowed_nums:
                errors.append(f"{sid}: angka '{nm}' tidak ada di ledger/angka_berbeda dossier")

        # Glossary vs stray English words check
        low = plain.lower()
        temp_low = low
        for gterm, gpad in sorted(glossary_terms.items(), key=lambda kv: -len(kv[0])):
            if gterm in temp_low:
                glossary_counts[gterm] += 1
                if glossary_counts[gterm] > 1:
                    errors.append(f"{sid}: istilah glosarium '{gterm}' dipakai >1 kali")
                if gpad not in low and gpad.split()[0] not in low:
                    errors.append(f"{sid}: istilah glosarium '{gterm}' wajib disebut bersama padanan Indonesianya ('{gpad}')")
                temp_low = temp_low.replace(gterm, " ")
        # Check remaining text for unpermitted English tokens
        for em in COMMON_ENGLISH_RE.findall(temp_low):
            errors.append(f"{sid}: kata Inggris di luar glosarium terdeteksi: '{em}'")

        # Check jangan_diklaim violation patterns
        for bsub in banned_substrings:
            if bsub in low:
                errors.append(f"{sid}: frasa terlarang '{bsub}' ditemukan")
        if "sisi gelap" in low:
            errors.append(f"{sid}: hindari frasa 'sisi gelap' (lihat jangan_diklaim dossier)")
        if "semua bulan" in low:
            errors.append(f"{sid}: over-klaim 'semua bulan' dilarang oleh jangan_diklaim dossier")
        if re.search(r"50\s+miliar\s+tahun", low):
            errors.append(f"{sid}: klaim 50 miliar tahun dilarang oleh jangan_diklaim dossier")

    return errors


def main():
    ap = argparse.ArgumentParser(description="Lint Script vs Dossier (Gerbang G1)")
    ap.add_argument("script_or_storyboard", help="Path to storyboard JSON or script.txt")
    ap.add_argument("dossier_json", help="Path to dossier/<slug>/dossier.json")
    args = ap.parse_args()

    errs = lint_script(args.script_or_storyboard, args.dossier_json)
    for e in errs:
        print("[ERROR]", e)
    if errs:
        print(f"G1 LINT SCRIPT GAGAL: {len(errs)} error(s)")
        sys.exit(1)
    print("G1 LINT SCRIPT LULUS: 0 errors!")


if __name__ == "__main__":
    main()
