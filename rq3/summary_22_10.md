# RQ3 summary — what was done, what it shows, with examples (2026-10-22)

**In four sentences.** We first reproduced the paper's byte-level character-boundary result and characterized
the unconstrained failures as frame shifts. We then found that an analogous failure recurs one level higher:
BPE can start a token inside one grapheme and continue it into the next, and this occurs on held-out Thai,
Hindi, Punjabi and Arabic text. A relaxed grapheme-level constraint removes the targeted vocabulary structures
with essentially no compression cost and eliminates their held-out occurrence in three of the four languages.
Hindi exposes the remaining limitation: some grapheme-internal boundaries cannot be detected by a simple
mark-initial rule without introducing a much stronger and costly constraint.

Every number below comes from a file in `rq3/` produced by a script in `rq3/` (file map in §8). Names used
throughout are defined in the glossary (§9) with examples.

---

## 1. Setting: the paper and its constraint

The paper ("BPE Stays on SCRIPT", Land & Arnett) trains byte-level BPE with the o200k regex chunking, 64,000
merges, one tokenizer per language on 300 MB of web text, 12 languages. Its constraint `_cb` is one function,
`token_allowed`, consulted every time the trainer considers gluing two tokens:

1. decode the candidate as UTF-8; if it decodes, allow it;
2. if it does not decode, allow it only if it is the left-to-right prefix of a single character.

Thai ก = `E0 B8 81`, น = `E0 B8 99`:

| candidate | decodes? | prefix of one character? | `_cb` |
|---|---|---|---|
| `E0 B8` | no | yes | allowed (incomplete prefix) |
| `B8 81` | no | no (no lead byte) | blocked |
| `81 E0` | no | no (tail of ก + start of น) | blocked |
| `E0 B8 81` = ก | yes | | allowed |

Two properties that matter later: the check only filters what BPE may *create* (it never forces a character to
be completed, and the 256 byte atoms exist before any check), and a candidate that decodes is never inspected
further. The paper also proposes a second encoding, SCRIPT (two atoms per character: block + index, instead of
up to four bytes), and reports that SCRIPT + `_cb` has zero undecodable tokens.

---

## 2. Stage 1 — Reproduction

All 12 languages retrained in all 5 configurations (bytes, bytes + `_cb`, bytes + `_cbi`, SCRIPT, SCRIPT + `_cb`).
The paper's Table 2 (number of undecodable multi-byte tokens) is reproduced to the digit:

| | paper | ours |
|---|---|---|
| bytes, unconstrained, mean over 12 languages | 5,193 | 5,192.5 |
| bytes + `_cb`, mean | 183 | 182.75 |
| Thai, bytes, unconstrained | 42,831 | 42,831 |
| SCRIPT + `_cb`, every language | 0 | 0 |

Exact because training is deterministic: equal-frequency ties are broken by token id.

---

## 3. Stage 2 — What the unconstrained failures are: frame shifts

Without `_cb`, Thai BPE learns tokens such as `81 E0 B8`: the last byte of one character plus the first two
bytes of the next. Example: the text กา is `E0 B8 81 | E0 B8 B2`; a token `81 E0 B8` starts inside ก and ends
inside า. It is undecodable on its own and only makes sense in context.

We tested every undecodable token in the unconstrained Hebrew, Arabic and Thai vocabularies against one shape:
*[run of continuation bytes] + whole characters + [dangling prefix]*. 100% of 58,308 tokens matched
(`junk_anatomy.py`). Mechanism: in a script where every character starts with the same lead bytes (all Thai
letters start `E0 B8` or `E0 B9`; all Hebrew letters start `D7`), the pair "tail of previous character + lead
byte of next" is more frequent than any particular whole character, so BPE reads the byte stream in the wrong
frame. Hebrew's very first merge is space + `D7`.

Side result that returns in §5: the SCRIPT encoding *without* the constraint is worse than bytes (mean 8,062
undecodable tokens vs 5,193; even English 6,510). Integrity comes from the constraint, not from the encoding.

---

## 4. Stage 3 — The same failure one level up

### 4.1 Definition

The unit above the character is the grapheme cluster: what a reader sees as one written unit. Thai กิน is
three codepoints (ก, ิ, น) and two clusters (`กิ`, `น`), because the vowel sign ิ attaches to the ก.
`_cb` guarantees each codepoint is whole and says nothing about clusters. All four tokenizations below are
legal for `_cb`:

| tokenization | what happened | verdict (supervisor's criteria, 2026-09-22) |
|---|---|---|
| `กิน` | whole word | fine |
| `กิ \| น` | cut at a cluster boundary | fine |
| `ก \| ิ \| น` | vowel sign left alone | tolerated: `กิ` may simply be too rare to have earned a merge |
| `ก \| ิน` | vowel sign torn from ก and glued to น | **the defect** |

The analogy, which is the spine of the chapter:

| level | atom | tolerated incomplete piece | forbidden crossing |
|---|---|---|---|
| character (`_cb`) | byte | `E0 B8` (prefix of ก) | `81 + E0` (tail of ก + start of น) |
| grapheme | character | `ิ` alone, `ี่` (bare tail of ที่) | `ิ + น` (tail of กิ + start of น) |

In one sentence: `_cb` forbids merges across a character boundary while the character is incomplete; the new
rule forbids merges across a grapheme boundary while the grapheme is incomplete. Neither forces completeness.

### 4.2 Measurement at the vocabulary level (`check_marks.py`)

Open the tokenizer file (64,000 learned tokens). Decode each. Keep those whose first character is a combining
mark (Unicode grapheme-cluster-break property Extend or SpacingMark; Thai ิ ี ึ ื ุ ู ั ็ ่ ้ ๊ ๋ ์). Run the
Unicode segmenter (`regex` library, pattern `\X`) over the token text:

| token | clusters | class |
|---|---|---|
| `ี่` | `ี่` (1) | marks-only tail, tolerated |
| `่า` | `่`, `า` (2) | target |
| `ิน` | `ิ`, `น` (2) | target |
| `ี่ก` | `ี่`, `ก` (2) | target |

Target = starts with a mark AND 2+ clusters. For each class the script reports: number of types, sum of
`count` (merge operations at creation), sum of `final_count` (still standing at the end of training), first
rank, examples.

### 4.3 Measurement on held-out text (`check_marks_text.py`)

FLORES-200 devtest: the same 1,012 sentences in every language, never in the training corpora. Each sentence is
tokenized with the tokenizer's own `encode` (NFC → o200k regex chunks → bytes → merge rules in rank order), the
token spans are mapped back to characters, and the same sentence is cut into clusters with `\X` independently.
Each emitted token gets one label. For กิน (characters 0,1,2; cluster boundaries 0, 2, 3):

| tokenizer output | spans | labels |
|---|---|---|
| `กิ` `น` | [0,2) [2,3) | whole, whole |
| `ก` `ิ` `น` | [0,1) [1,2) [2,3) | prefix (ends mid-cluster), tail-only (starts mid-cluster, no boundary inside), whole |
| `ก` `ิน` | [0,1) [1,3) | prefix, **cross-grapheme** (starts inside `กิ`, boundary 2 lies inside) |

Only cross-grapheme is the defect. Prefix, tail-only, orphan mark (after a space) and inside-a-character (a
token boundary not even on a character boundary) are reported separately. Rates are given per 1,000 emitted
tokens (comparable across languages) and per 1,000 clusters (identical denominator for every tokenizer of the
same language).

### 4.4 Four levels for Thai under `_cb`, and what each means

| level | number | reading |
|---|---|---|
| vocabulary types | 990 target tokens (of 1,010 mark-initial; 20 are marks-only). First: `่า`, rule 34, when 31 of the 72 Thai characters had been assembled | BPE learns the structure, early |
| merge operations at creation | 13,343,030 = 4.82% of all 276,719,443 operations | heavy involvement in training. Not text positions: `ิ+น→ิน` and later `ิน+ก→ินก` is the same text counted twice |
| still standing at the end of training | 217,538 | the rest were absorbed into larger tokens, e.g. `่า` created 992,613 times, 3,203 left. Absorption can repair (`ว + ่า → ว่า`, rule 338) or preserve (`่า + ง → ่าง`, rule 366); this count cannot tell which |
| emitted on FLORES | 245 of 22,728 tokens = 10.8 per 1,000 tokens = 2.5 per 1,000 clusters | what a model built on this tokenizer would see |

### 4.5 All 12 languages under `_cb`

| language | target types in vocabulary | first at rule | cross-grapheme per 1,000 emitted tokens | per 1,000 clusters |
|---|---|---|---|---|
| Hindi | 2,451 | 34 (`ार`) | 16.3 | 5.8 |
| Punjabi | 2,381 | 45 (`ਾਰ`) | 11.6 | 4.0 |
| Thai | 990 | 34 (`่า`) | 10.8 | 2.5 |
| Arabic | 770 | 180 (`ًا`) | 7.8 | 1.8 |
| Hebrew | 339 | 1,055 (`ָה`) | 0.0 | 0.0 |
| Vietnamese | 11 (zero-width non-joiner + letter, web noise) | 27,803 | 0.0 | 0.0 |
| Japanese | 2 (`ﾞｰ`, the emoticon face `ﾟДﾟ`) | 22,902 | 0.0 | 0.0 |
| German, English, Russian, Korean, Chinese | 0 | – | 0.0 | 0.0 |

Observations:

- **What surfaces on held-out text is the long tail.** `่า` is created 992,613 times in training but is almost
  never emitted on FLORES, because the frequent words containing it (ว่า, ค่า, น่า) later got whole-word tokens,
  which win at inference. What gets cut is rare material without a whole-word token: Thai `ร | ่าง`, `ม | ิน`;
  in Hindi and Punjabi visibly transliterated English, `ज़ | ेशन` (स्टेशन "station"), `फ़्र | ंट` (फ़्रंट "front"),
  `ਲ | ਿੰਗ` (-ing). Observation from the top-10 lists; not a measured claim.
- **Hebrew needs both levels.** The 339 vocabulary entries (e.g. `ָה`, a vowel point torn from its letter) were
  learned from the small vocalized fraction of the corpus. FLORES Hebrew carries no vowel points, so the text
  check reads 0: untestable on this set, not absent.
- **Arabic is late and rare in training but surfaces anyway** (rule 180, 0.24% of operations, yet 7.8 per
  1,000 emitted): diacritized words are rare, so no whole-word tokens absorb the fragments. Two tokens, `ًا` and
  `ّة`, account for 63 of 204 occurrences.
- **`inside-a-character` is nonzero only for Chinese (3.8 per 1,000 tokens), Japanese (1.5), Korean (1.4).**
  That is the character-level leftover `_cb` permits by design: a rare character never assembled within 64,000
  merges is emitted as prefix + lone byte. Same phenomenon as the RQ1 Chinese merge-budget finding.
- **Cross-check with the earlier violation rate** (every cut inside a cluster, per 1,000 clusters): Thai `_cb`
  2.82 there; here cross 2.46 + tail-only 0.31 + inside-a-character 0.10 = 2.87. Same thing, now split into
  avoidable and unavoidable.

### 4.6 The diacritics interlude (supervisor's question of 2026-09-04: does `e + ◌́` occur?)

In raw text, yes but rarely, and mostly in Vietnamese (1,565 decomposed pairs per million characters; German 18,
English 1.3). In the tokenizer, never: the pretokenizer applies NFC at training and inference, so wherever a
precomposed character exists the accent is fused before BPE sees it (German, English, Vietnamese: 0 rules of the
form letter + separate mark; `à` is Vietnamese rule 8, fired 3,578,565 times). Separate marks survive only in
scripts without precomposed forms (Thai 41,652 letter + mark rules, 11.8% of operations; Hindi 49,154; Punjabi
53,497; Arabic 2,753; Hebrew 1,529), which is their normal spelling, not a defect, and is where everything in
§4–§5 happens. Without normalization the picture collapses (NFD input: Korean 3,367 and Vietnamese 231 cluster
violations per 1,000), and no merge constraint can repair that. Normalization at inference is a precondition.

---

## 5. Stage 4 — The constraint, two versions, and the results

### 5.1 Three constraints, not two

| name | who | rule |
|---|---|---|
| `_cb` | paper | byte level (§1) |
| `_cbg` strict | our first design | left edge: reject any token of 2+ characters whose first non-space character is a mark or ZWJ; right edge: reject tokens ending in a virama, a ZWJ, a prepend character, or with an odd number of flag halves |
| `_cbg` relaxed | supervisor's formulation, 2026-10-18 | reject a token only if its first non-space character is a mark (or ZWJ, or Hangul vowel/final jamo) AND the segmenter finds 2+ clusters in it. Nothing else |

| token | strict | relaxed |
|---|---|---|
| `ิน`, `่า`, `ี่ก`, `ार`, `्र`, `ًا` | blocked | blocked |
| `ี่` (marks-only tail) | blocked | allowed |
| `ที` (ends mid-cluster: a prefix) | allowed | allowed |
| `क्` (ends in a virama) | blocked | allowed |
| `ิ` alone (single character) | allowed | allowed |

Both are one extra check in the same `token_allowed` as `_cb` (patch `cbg.patch` + `cbg_relaxed.patch`, 54 + 20
lines, 28 + 15 unit checks). Existing tokenizers keep their hashes, so no corpus was re-pretokenized. The
thesis presents relaxed as `_cbg`; strict is the first attempt that taught the Hindi lesson.

### 5.2 Results: the supervisor's two metrics (2026-10-14: number of undesirable tokens; compression when forbidden)

| language | target tokens in vocabulary, `_cb` → relaxed | emitted per 1,000 tokens on FLORES, `_cb` → relaxed | tokens emitted on FLORES, `_cb` → relaxed | vocabulary entry length (chars), `_cb` → relaxed |
|---|---|---|---|---|
| Thai | 990 → 0 | 10.8 → 0.0 | 22,728 → 22,861 (+0.6%) | 6.81 → 6.74 |
| Punjabi | 2,381 → 0 | 11.6 → 0.0 | 31,538 → 31,520 (−0.1%) | 5.43 → 5.45 |
| Arabic | 770 → 0 | 7.8 → 0.0 | 26,283 → 26,372 (+0.3%) | 5.66 → 5.66 |
| Hindi | 2,451 → 0 | 16.3 → 3.6 | 30,809 → 30,790 (−0.1%) | 5.61 → 5.65 |

Strict, for comparison: Thai 0 / 0.0 / 22,835 (+0.5%); Punjabi 0 / 0.0 / 31,507; Arabic 0 / 0.0 / 26,385;
Hindi 0 types but 72.9 per 1,000 and 39,602 tokens (+28.5%); Hindi strict without the virama rule
(`novirama`): 3.9 per 1,000, 30,792.

Reading: the vocabulary count goes to zero by construction; on unseen text the defect disappears completely in
three languages; the number of tokens produced for the same sentences changes by less than one percent in
either direction (Thai relaxed +0.6% vs strict +0.5% is one training draw, not a ranking). "Compression" here =
tokens emitted for the same 1,012 sentences. The last column is the average length of a vocabulary entry from
the report (an average over the 64,256 entries, not usage-weighted); it only shows the vocabulary is not shortened.

### 5.3 Hindi: the lock and the residual

A Devanagari conjunct is one cluster built with the virama `्`: क + ् + ष = क्ष. There are exactly two ways
BPE can assemble it:

| path | needs a token that | strict | relaxed |
|---|---|---|---|
| `क्` + `ष` | ends in a virama | blocked | allowed |
| `क` + `्ष` | starts with a mark | blocked | blocked |

Under strict no conjunct can ever become one token; every conjunct stays cut forever: +28.5% tokens, 72.9
cross-grapheme cuts per 1,000, vocabulary entries 5.12 chars instead of 5.61. Under relaxed conjuncts assemble
and the vocabulary has 0 target tokens.

What remains under relaxed, 3.6 per 1,000, is a different defect. बिल्ली "cat" → बिल्लियाँ "cats" = बि + ल् +
लि + याँ, clusters `बि | ल्लि | याँ`. The tokenizer emits `बि`, `ल्`, `लियाँ`. The token `लियाँ` is an ordinary
ending: in गलियाँ "streets" or तितलियाँ "butterflies" it starts at a cluster boundary (`ग | लियाँ`) and is fine.
In बिल्लियाँ the same token starts at the second ल, inside the conjunct. Same token, two contexts; from the token
alone it is undecidable. The mark-initial rule identifies grapheme tails by their first character; a conjunct's
tail starts with a consonant, indistinguishable from a cluster start without context. The only type-level rule
that catches it is "no token may end in a virama", i.e. strict, at 28.5%. That is the limit of the approach.
All 112 remaining Hindi occurrences are of this kind (`ल् | लियाँ`, `ज़् | यादातर`, `क् | सास`).

### 5.4 Three further findings

- **Encoding is irrelevant.** For every language, SCRIPT + `_cb` learns the identical target tokens with identical
  creation counts and emits the identical cuts on FLORES (Thai 245, Hindi 501, Punjabi 367, Arabic 204, same
  top-10). The constraint decides on decoded text; chunking, normalization and corpus are the same; only rule
  numbers shift by a few because a character needs one merge instead of two. Same conclusion as §3, one level up.
- **The tolerated class is independent of the target class.** When marks-only tails are allowed again (relaxed),
  BPE re-learns about as many as under `_cb` (Thai 19, Hindi 33, Punjabi 40, Arabic 9) while the target class
  stays at 0. The distinction the supervisor drew is real in the data.
- **For the eight languages without separate marks, relaxed `_cbg` is a no-op by construction**: no candidate is
  ever rejected, so the trained tokenizer is identical to `_cb`.

---

## 6. What the numbers do and do not mean

- 4.82% is a share of merge *operations*, never of text.
- `final_count` says how much was absorbed, not whether absorption repaired the cut. The held-out level answers that directly.
- A vocabulary token is "target-shaped"; only an occurrence in text with its left neighbour is a proven frame shift.
- "Grapheme" = Unicode extended grapheme cluster (UAX #29, `regex` `\X`). It is orthographic, not linguistic:
  Thai preposed vowels เ แ โ ใ ไ and the spacing vowel า count as separate clusters, so `เ | ก` and `ก | าน` are
  not counted; Devanagari conjuncts are single clusters under Unicode 15.1.
- One training corpus per language, deterministic training, one test set. Effects are total (245 → 0), not marginal.
- No downstream model (agreed with the supervisor 2026-10-14). Relevance argument without it: the cuts land on
  names and loanwords, where a model has no whole-word token to fall back on.

## 7. Deliberately not done

A pointed Hebrew test set; the mechanism of why `่ + า` wins at rule 34 (frequency concentration is a hypothesis;
FLORES bigrams do not settle it because candidates depend on which characters were already assembled; a replay
to rule 33 would); confidence intervals over FLORES sentences (cheap if asked); SCRIPT + `_cbg` retraining
(pointless given the identity result); the cross-domain Spanish/Greek extension; confirming the loanword
observation on full lists rather than top-10.

## 8. File map

| script (`rq3/`) | what it measures | outputs (`rq3/`) |
|---|---|---|
| `check_marks.py` | vocabulary: mark-initial tokens split into marks-only / target; counts, still standing, first rank | `check_marks_12.txt` (12 languages, `_cb`), `check_marks_all.txt` (SCRIPT, strict `_cbg`), `check_marks_relaxed.txt` |
| `check_marks_text.py` | FLORES: whole / prefix / tail-only / orphan / cross-grapheme / inside-a-character per token | `check_marks_text_12.txt`, `check_marks_text_all.txt`, `check_marks_text_relaxed.txt` |
| `cbg.patch`, `cbg_relaxed.patch`, `test_cbg.py` | the constraint (strict + relaxed) and 43 unit checks | applied and committed on WSL branch `rq3-grapheme` |
| `census.py`, `violation_rate.py`, `junk_anatomy.py`, `nfc_wild.py` | earlier, broader instruments (§3, §4.5 cross-check, §4.6) | WSL `~/*.txt`, copied to `C:\Users\jrva9\UZH\Master\rq3_backup` |

Tokenizers (WSL `~/script_bpe/results/bpe_tokenizers/<lang>_300mb/n64000/`, backed up to `rq3_backup`): all
12 languages × {`bytes_gpt4o`, `bytes_gpt4o_cb`, `bytes_gpt4o_cbi`, `scriptenc_gpt4o`, `scriptenc_gpt4o_cb`};
`bytes_gpt4o_cbg` (strict) and `bytes_gpt4o_cbg_relaxed` for Thai, Hindi, Punjabi, Arabic; `bytes_gpt4o_cbg_novirama` for Hindi.

## 9. Glossary

| term | meaning | example |
|---|---|---|
| learned token / type | one of the 64,000 vocabulary entries created by a merge rule; counted once | entry 290 = `่า` |
| rule / rank | the merge that created it, numbered in training order (1-based, = row in the report's table) | rule 34: `่` + `า` → `่า` |
| `count` / `original_count` | how many places in the training corpus the rule merged when it fired | 992,613 |
| `final_count` / still standing | how many places are still the bare token after all 64,000 merges | 3,203 |
| grapheme cluster | Unicode's "one written unit", from `regex` `\X` | กิน → `กิ`, `น` |
| combining mark | character with grapheme-cluster-break property Extend or SpacingMark | Thai ิ ่, Devanagari ा ्, Arabic ً ّ, Hebrew ָ |
| marks-only tail | mark-initial token with one cluster; tolerated | `ี่` |
| target-shaped token | mark-initial token with 2+ clusters; the defect in the vocabulary | `ิน`, `่า` |
| prefix | token that starts at a cluster boundary and ends inside a cluster; tolerated | `ที` before `่` |
| cross-grapheme occurrence | emitted token that starts inside a cluster and contains the next boundary; the defect in text | `ก \| ิน` |
| per 1,000 tokens / clusters | rate normalized by amount of output / amount of text, for comparability | 245 / 22,728 = 10.8 per 1,000 |
| virama | Indic mark `्` that joins a consonant to the next one into a conjunct | क + ् + ष = क्ष |
