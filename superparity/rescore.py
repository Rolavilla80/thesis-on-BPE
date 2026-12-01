r"""Re-score existing tokenizers with the SAME pretokenizer the trainer used.

The problem this checks
-----------------------
The trainer puts a space marker in front of every word piece (Hugging Face ByteLevel
with add_prefix_space=True, the engine default). metrics.py scores with
add_prefix_space=False. For a recipe that ends in a SUBWORD phase the text is first split
at whitespace, so during scoring no piece ever carries the marker, and every learned
merge that starts with the marker can never apply.

What this script does
---------------------
It trains nothing and changes no existing file. It reads merge lists that already exist
and scores each one twice on FLORES devtest:

    old = exactly what metrics.py does now      (the numbers in the thesis)
    new = the same, but add_prefix_space=True   (what the trainer saw)

Run (from superparity/):
    ..\.venv\Scripts\python.exe rescore.py           # score everything (a few minutes)
    ..\.venv\Scripts\python.exe rescore.py --list    # only check that the files exist

Writes into results/rescore/:
    rescore.csv         one row per tokenizer, old and new values side by side
    per_language.csv    tokens per line for each language, old and new
    line9_tokens.txt    how FLORES line 9 is cut (English, Thai, Hindi), old and new
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from tokenizers import pre_tokenizers
from tokenizers.pre_tokenizers import Whitespace, ByteLevel

import config
import metrics
from run import read_merges

EVALS = config.eval_corpora()          # FLORES devtest, the ten languages
OUT = config.RESULTS / "rescore"
SINGLE = config.RESULTS / "single"


# --- the one thing that differs between old and new -------------------------
def pretokenizer(stage: str, prefix_space: bool):
    """prefix_space=False is what metrics.py uses; True is what the trainer uses."""
    bl = ByteLevel(add_prefix_space=prefix_space, trim_offsets=True, use_regex=False)
    if stage == "sub":
        return pre_tokenizers.Sequence([Whitespace(), bl])
    return bl


def build(merges: list[str], stage: str, prefix_space: bool):
    tk = metrics.build_hf_tokenizer(merges, stage=stage)      # same tokenizer as in the thesis
    tk.pre_tokenizer = pretokenizer(stage, prefix_space)
    return tk


def score(merges: list[str], stage: str, prefix_space: bool) -> dict:
    par = metrics.parity_summary(build(merges, stage, prefix_space), EVALS)
    per = par["per_language"]
    n = len(per)
    return {
        "tok": sum(m["tokens_per_line"] for m in per.values()) / n,
        "bpt": sum(m["bytes_per_token"] for m in per.values()) / n,
        "disp": par["disparity_ratio"],
        "gini": par["gini"],
        "worst": par["worst_language"],
        "best": par["best_language"],
        "per_lang": par["tokens_per_line"],
    }


# --- which tokenizers to score: (table, name, merge file, final stage, cut) --
def jobs() -> list[tuple]:
    out = [
        ("80k, five recipes", "plain BPE",
         SINGLE / "classical_bpe_v80000" / "classical_bpe_v80000.merges", "sub", None),
        ("80k, five recipes", "parity-aware BPE",
         SINGLE / "pa_bpe_v80000" / "pa_bpe_v80000.merges", "sub", None),
        ("80k, five recipes", "SuperBPE",
         SINGLE / "superbpe_v80000_t60000" / "superbpe_v80000_t60000.merges", "super", None),
        ("80k, five recipes", "BPE > parity > SuperBPE",
         SINGLE / "bpe_pa_super_v80000" / "bpe_pa_super_v80000.merges", "super", None),
        ("80k, five recipes", "BPE > SuperBPE > parity",
         SINGLE / "bpe_super_pa_v80000" / "bpe_super_pa_v80000.merges", "super", None),
    ]
    for size, tag, ts in (("8k", "explore_8k", (2000, 4000, 6000)),
                          ("20k", "explore_20k", (4000, 8000, 12000))):
        d = config.RESULTS / tag
        out.append((f"{size} recipes", "plain BPE", d / "head_classical_sub.bpe", "sub", None))
        out.append((f"{size} recipes", "parity-aware BPE", d / "head_parity_sub.bpe", "sub", None))
        for t in ts:
            out.append((f"{size} recipes", f"BPE then parity, t={t}",
                        d / f"bpe_then_pa_t{t}.merges", "sub", None))
        out.append((f"{size} recipes", f"SuperBPE, t={ts[0]}",
                    d / f"superbpe_t{ts[0]}.merges", "super", None))
    # scaling table: plain BPE at several vocabulary sizes = prefixes of one long list
    head = config.RESULTS / "scaling" / "head_classical_sub.bpe"
    for vocab in (8000, 12000, 16000, 20000, 24000, 28000, 32000):
        out.append(("scaling (2 MB)", f"plain BPE, vocab {vocab}", head, "sub",
                    vocab - config.BYTE_ALPHABET))
    return out


# --- showing one sentence as tokens ------------------------------------------
def byte_decoder() -> dict[str, int]:
    """Inverse of the GPT-2 byte-to-character table that ByteLevel uses."""
    bs = (list(range(ord("!"), ord("~") + 1)) + list(range(0xA1, 0xAC + 1))
          + list(range(0xAE, 0xFF + 1)))
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    dec = {chr(c): b for b, c in zip(bs, cs)}
    assert set(dec) == set(ByteLevel.alphabet()), "byte table does not match ByteLevel"
    return dec


def readable(token: str, dec: dict[str, int]) -> str:
    """Token -> text. A byte that is not part of a whole character prints as [XX];
    a space prints as _ so the marker is visible."""
    raw = bytes(dec[ch] for ch in token)
    out, i = "", 0
    while i < len(raw):
        for n in (1, 2, 3, 4):
            try:
                out += raw[i:i + n].decode("utf-8")
                i += n
                break
            except UnicodeDecodeError:
                pass
        else:
            out += f"[{raw[i]:02X}]"
            i += 1
    return out.replace(" ", "_")


def line9(merges: list[str]) -> list[str]:
    """FLORES devtest line 9 in three languages, cut by the 80k plain BPE tokenizer."""
    dec = byte_decoder()
    lines = []
    for lang in ("eng_Latn", "tha_Thai", "hin_Deva"):
        text = Path(EVALS[lang]).read_text(encoding="utf-8").splitlines()[8]
        lines.append(f"{lang}: {text}")
        for name, prefix_space in (("old", False), ("new", True)):
            toks = build(merges, "sub", prefix_space).encode(text).tokens
            lines.append(f"  {name} ({len(toks)} tokens): "
                         + " | ".join(readable(t, dec) for t in toks))
        lines.append("")
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--list", action="store_true",
                    help="only check that every merge file exists; score nothing")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if args.list:
        for table, name, path, stage, cut in jobs():
            n = len(read_merges(path)) if Path(path).exists() else None
            status = "MISSING" if n is None else f"{n if cut is None else cut:>6} merges"
            print(f"  {status:14s} {table:18s} {name:26s} {stage}")
        return

    OUT.mkdir(parents=True, exist_ok=True)
    rows, lang_rows, last_table = [], [], None
    for table, name, path, stage, cut in jobs():
        if not Path(path).exists():
            print(f"  MISSING: {path}")
            continue
        merges = read_merges(path)
        if cut is not None:
            merges = merges[:cut]
        old = score(merges, stage, False)
        new = score(merges, stage, True)
        if table != last_table:
            print(f"\n=== {table} ===   (old -> new)")
            print(f"{'tokenizer':26s} {'ends':5s} {'tokens/line':>17s} {'disparity':>17s}"
                  f" {'Gini':>17s}   highest / lowest (new)", flush=True)
            last_table = table
        print(f"{name:26s} {stage:5s} {old['tok']:7.2f} -> {new['tok']:6.2f}"
              f" {old['disp']:7.3f} -> {new['disp']:6.3f}"
              f" {old['gini']:7.3f} -> {new['gini']:6.3f}   {new['worst']} / {new['best']}",
              flush=True)
        rows.append({
            "table": table, "tokenizer": name, "final_stage": stage, "merges": len(merges),
            "old_tokens_per_line": round(old["tok"], 3), "new_tokens_per_line": round(new["tok"], 3),
            "old_bytes_per_token": round(old["bpt"], 4), "new_bytes_per_token": round(new["bpt"], 4),
            "old_disparity": round(old["disp"], 4), "new_disparity": round(new["disp"], 4),
            "old_gini": round(old["gini"], 4), "new_gini": round(new["gini"], 4),
            "old_highest": old["worst"], "old_lowest": old["best"],
            "new_highest": new["worst"], "new_lowest": new["best"],
        })
        for lang in EVALS:
            lang_rows.append({"table": table, "tokenizer": name, "language": lang,
                              "old_tokens_per_line": round(old["per_lang"][lang], 3),
                              "new_tokens_per_line": round(new["per_lang"][lang], 3)})

    for fname, data in (("rescore.csv", rows), ("per_language.csv", lang_rows)):
        if data:
            with open(OUT / fname, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(data[0]))
                w.writeheader()
                w.writerows(data)

    plain80 = SINGLE / "classical_bpe_v80000" / "classical_bpe_v80000.merges"
    if plain80.exists():
        shown = line9(read_merges(plain80))
        (OUT / "line9_tokens.txt").write_text("\n".join(shown), encoding="utf-8")
        print("\n=== one English sentence, cut by the 80k plain BPE tokenizer ===")
        print("\n".join(shown[:3]))

    print(f"\nSaved: {OUT}")
    print("The 'old' numbers must equal the ones in the thesis tables. If they do,")
    print("the only thing that changed between old and new is the space marker.")


if __name__ == "__main__":
    main()
