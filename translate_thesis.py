"""Translate the French thesis into a separate English TeX tree with MLX-LM."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
MODEL = "mlx-community/Mistral-Nemo-Instruct-2407-4bit"
OUTPUT_ROOT = ROOT / "English"
MAX_GROUP_CHARS = 1200
MAX_GROUP_PARAGRAPHS = 1
CHECKPOINT_VERSION = 2

SOURCE_FILES = (
    "Dedication/dedication.tex",
    "nomenclature/noman.tex",
    "Intro/Intro.tex",
    "ChapitreEXP/Chapitre_exp.tex",
    "ChapitreTHE/Chapitre_the.tex",
    "ChapitreDSMC/Chapitre_DSMC.tex",
    "ChapitreRES/Chapitre_res.tex",
    "ChapitreRES2/Chapitre_res2.tex",
    "Conclusion/Conclusion.tex",
    "annexea/ana.tex",
    "Abstract/abstract.tex",
)

LOCK_PATTERNS = (
    re.compile(
        r"\\begin\{(equation\*?|eqnarray\*?|align\*?|gather\*?|multline\*?|"
        r"picture|tabular\*?|verbatim|lstlisting)\}.*?\\end\{\1\}",
        re.S,
    ),
    re.compile(r"(?m)(?<!\\)%[^\n]*"),
    re.compile(
        r"\\\[.*?\\\]|\\\(.*?\\\)|\$\$.*?\$\$|"
        r"(?<!\\)\$(?!\$).*?(?<!\\)\$(?!\$)",
        re.S,
    ),
    re.compile(
        r"\\(?:cite\w*|ref|pageref|eqref|label|url|path|includegraphics|epsfig|"
        r"includepdf|include|input|bibliography|bibliographystyle)\s*"
        r"(?:\[[^\]\n]*\]\s*)?\{[^{}]*\}"
    ),
    re.compile(r"\\addcontentsline\s*\{[^{}]*\}\s*\{[^{}]*\}"),
    re.compile(r"\[[^\]\n]*\]"),
    re.compile(r"\\(?:begin|end)\{[^{}]*\}"),
    re.compile(r"\\[A-Za-z@]+\*?|\\[^A-Za-z\s]"),
)
PLACEHOLDER_RE = re.compile(r"~ZXQLOCK\d{6}QXZ~")
TEX_COMMAND_RE = re.compile(r"\\(?:[A-Za-z@]+\*?|.)")
HEADING_RE = re.compile(
    r"\\(?:chapter|section|subsection|subsubsection)\*?\s*\{([^{}]*)\}"
)

GLOSSARY = """\
débit massique = mass flow rate
microconduit = microchannel or microtube, according to the stated geometry
nombre de Knudsen = Knudsen number
régime de glissement = slip-flow regime
régime transitionnel = transitional regime
régime moléculaire libre = free-molecular regime
coefficient d'accommodation = accommodation coefficient
couche de Knudsen = Knudsen layer
chef (recurring playful nickname in the dedication) = chief
chef clé à molette = wrench-wielding chief, never "key chief"
brandon (personal in-joke in the dedication) = preserve "brandon"
"""

TRANSLATION_INSTRUCTION = (
    "Translate this French PhD thesis passage into clear, faithful academic English. "
    "Output only the translation. Preserve meaning, tone, TeX, and every placeholder exactly. "
    "Do not explain or summarize."
)


def find_source_root() -> Path:
    french_root = ROOT / "French"
    if (french_root / "Intro/Intro.tex").is_file():
        return french_root
    return ROOT


def paragraph_groups(text: str) -> list[str]:
    pieces = re.split(r"(\n[ \t]*\n)", text)
    raw_units = [
        pieces[index] + (pieces[index + 1] if index + 1 < len(pieces) else "")
        for index in range(0, len(pieces), 2)
    ]
    units: list[str] = []
    for unit in raw_units:
        if len(unit) <= MAX_GROUP_CHARS or "\n" not in unit:
            units.append(unit)
            continue

        lines = unit.splitlines(keepends=True)
        line_group: list[str] = []
        line_group_size = 0
        for line in lines:
            if line_group and line_group_size + len(line) > MAX_GROUP_CHARS:
                units.append("".join(line_group))
                line_group = []
                line_group_size = 0
            line_group.append(line)
            line_group_size += len(line)
        if line_group:
            units.append("".join(line_group))

    groups: list[str] = []
    current: list[str] = []
    current_size = 0
    paragraph_count = 0

    for unit in units:
        is_paragraph = bool(unit.strip())
        if current and (
            current_size + len(unit) > MAX_GROUP_CHARS
            or (is_paragraph and paragraph_count >= MAX_GROUP_PARAGRAPHS)
        ):
            groups.append("".join(current))
            current = []
            current_size = 0
            paragraph_count = 0
        current.append(unit)
        current_size += len(unit)
        paragraph_count += int(is_paragraph)

    if current:
        groups.append("".join(current))
    return groups


def protect_tex(text: str) -> tuple[str, dict[str, str]]:
    locked: dict[str, str] = {}

    def lock(match: re.Match[str]) -> str:
        token = f"~ZXQLOCK{len(locked):06d}QXZ~"
        locked[token] = match.group(0)
        return token

    for pattern in LOCK_PATTERNS:
        text = pattern.sub(lock, text)
    return text, locked


def restore_tex(text: str, locked: dict[str, str], expected: list[str]) -> str:
    if PLACEHOLDER_RE.findall(text) != expected:
        raise ValueError("The model changed or reordered protected TeX tokens.")
    for token, original in locked.items():
        text = text.replace(token, original)
    return text


def save_checkpoint(path: Path, payload: dict) -> None:
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(payload, ensure_ascii=False),
        encoding="utf-8",
    )
    temporary_path.replace(path)


def has_balanced_braces(text: str) -> bool:
    depth = 0
    index = 0
    while index < len(text):
        if text[index] == "\\":
            index += 2
            continue
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth < 0:
                return False
        index += 1
    return depth == 0


def translate_group(
    model,
    tokenizer,
    source: str,
    heading: str,
    allow_generated_commands: bool = False,
    max_attempts: int = 3,
) -> str:
    protected, locked = protect_tex(source)
    expected = PLACEHOLDER_RE.findall(protected)
    try:
        return translate_whole_group(
            model, tokenizer, source, protected, locked, expected, heading, max_attempts
        )
    except ValueError:
        pass

    pieces = re.split(rf"({PLACEHOLDER_RE.pattern}|[{{}}\[\]])", protected)
    translated_pieces: list[str] = []
    for piece_index, piece in enumerate(pieces):
        if piece in locked:
            translated_pieces.append(locked[piece])
        elif piece in {"{", "}", "[", "]"}:
            translated_pieces.append(piece)
        elif re.search(r"[A-Za-zÀ-ÿ]{2}", piece):
            translated_pieces.append(translate_prose(piece, model, tokenizer, heading, max_attempts))
        else:
            translated_pieces.append(piece)

    translated = "".join(translated_pieces)
    if not has_balanced_braces(translated):
        raise ValueError("The translation contains unbalanced TeX braces.")
    if TEX_COMMAND_RE.findall(translated) != TEX_COMMAND_RE.findall(source):
        raise ValueError("The translation changed the TeX command sequence.")
    return translated


def translate_whole_group(
    model,
    tokenizer,
    source: str,
    protected: str,
    locked: dict[str, str],
    expected: list[str],
    heading: str,
    max_attempts: int,
) -> str:
    leading = re.match(r"^\s*", protected).group(0)
    trailing = re.search(r"\s*$", protected).group(0)
    relevant_terms = [
        entry for entry in GLOSSARY.splitlines()
        if entry and entry.split(" = ", 1)[0] in source
    ]
    context = f"Section: {heading}. " if heading else ""
    glossary = f"Glossary: {'; '.join(relevant_terms)}\n" if relevant_terms else ""
    token_instruction = (
        "Keep every ZXQLOCK placeholder exactly as written and in the same order.\n"
        if expected
        else "Do not add TeX commands, placeholders, equations, or notation.\n"
    )
    user_text = (
        f"{TRANSLATION_INSTRUCTION}\n{context}{glossary}"
        "Translate this complete TeX paragraph into concise English. Preserve grammatical flow. "
        "Do not add explanations or content.\n"
        f"{token_instruction}\n{protected}"
    )
    prompt = tokenizer.apply_chat_template(
        [{"role": "user", "content": user_text}],
        tokenize=False,
        add_generation_prompt=True,
    )

    from mlx_lm import generate

    last_error = None
    for _ in range(max_attempts):
        response = generate(
            model,
            tokenizer,
            prompt=prompt,
            max_tokens=min(512, max(64, len(protected) // 2 + 32)),
        ).strip()
        try:
            translated = restore_tex(response, locked, expected)
            if not has_balanced_braces(translated):
                raise ValueError("The translation contains unbalanced TeX braces.")
            if TEX_COMMAND_RE.findall(translated) != TEX_COMMAND_RE.findall(source):
                raise ValueError("The translation changed the TeX command sequence.")
            math_pattern = re.compile(
                r"\\\[.*?\\\]|\\\(.*?\\\)|\$\$.*?\$\$|"
                r"(?<!\\)\$(?!\$).*?(?<!\\)\$",
                re.S,
            )
            if math_pattern.findall(translated) != math_pattern.findall(source):
                raise ValueError("The translation changed the math expressions.")
            return leading + translated + trailing
        except ValueError as error:
            last_error = error
    raise ValueError(f"Whole-paragraph translation failed checks: {last_error}")


def translate_prose(
    source: str,
    model,
    tokenizer,
    heading: str,
    max_attempts: int,
) -> str:
    leading = re.match(r"^\s*", source).group(0)
    trailing = re.search(r"\s*$", source).group(0)
    prose = source.strip()
    relevant_terms = [
        entry for entry in GLOSSARY.splitlines()
        if entry and entry.split(" = ", 1)[0] in prose
    ]
    context = f"Section: {heading}. " if heading else ""
    glossary = f"Glossary: {'; '.join(relevant_terms)}\n" if relevant_terms else ""
    user_text = (
        f"{TRANSLATION_INSTRUCTION}\n{context}{glossary}"
        "Translate only this text fragment into concise English. Preserve its grammatical role as a sentence fragment; "
        "do not turn it into a standalone sentence. Do not expand, define, explain, or add context. "
        "Do not add TeX commands, placeholders, equations, or notation.\n\n"
        f"Passage:\n{prose}"
    )
    prompt = tokenizer.apply_chat_template(
        [{"role": "user", "content": user_text}],
        tokenize=False,
        add_generation_prompt=True,
    )

    from mlx_lm import generate

    for _ in range(max_attempts):
        response = generate(
            model,
            tokenizer,
            prompt=prompt,
            max_tokens=min(192, max(32, len(prose) // 2 + 12)),
        ).strip()
        response = re.sub(
            r"\\begin\{(?:equation\*?|eqnarray\*?|align\*?|gather\*?|multline\*?)\}.*?"
            r"\\end\{(?:equation\*?|eqnarray\*?|align\*?|gather\*?|multline\*?)\}",
            "",
            response,
            flags=re.S,
        )
        response = re.sub(
            r"\\\[.*?\\\]|\\\(.*?\\\)|\$\$.*?\$\$|"
            r"(?<!\\)\$(?!\$).*?(?<!\\)\$",
            "",
            response,
            flags=re.S,
        )
        response = TEX_COMMAND_RE.sub("", response).translate(str.maketrans("", "", "{}[]"))
        response = response.strip()
        source_word_count = len(prose.split())
        response_word_count = len(response.split())
        if response and response_word_count <= max(8, source_word_count * 2):
            return leading + response + trailing
    raise ValueError(f"Model did not return plain prose for: {prose[:120]!r}")


def translate_file(source_root: Path, relative_path: str, model, tokenizer, force: bool) -> None:
    source_path = source_root / relative_path
    output_path = OUTPUT_ROOT / relative_path
    output_path.parent.mkdir(parents=True, exist_ok=True)
    checkpoint_path = output_path.with_suffix(output_path.suffix + ".progress.json")
    if not source_path.is_file():
        raise FileNotFoundError(f"Missing thesis source: {source_path}")
    if output_path.exists() and not force:
        print(f"Skipping existing translation (use --force to replace): {output_path}")
        return

    source = source_path.read_text(encoding="utf-8")
    source_hash = hashlib.sha256(source.encode("utf-8")).hexdigest()
    if relative_path == "nomenclature/noman.tex":
        translated = translate_nomenclature(
            source, model, tokenizer, checkpoint_path, source_hash, force
        )
        output_path.write_text(translated, encoding="utf-8", newline="")
        checkpoint_path.unlink(missing_ok=True)
        print(f"Wrote {output_path}", flush=True)
        return

    groups = paragraph_groups(source)
    translated_groups: list[str] = []
    current_heading = ""

    if checkpoint_path.exists() and not force:
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        if (
            checkpoint.get("source_hash") == source_hash
            and checkpoint.get("model") == MODEL
            and checkpoint.get("version") == CHECKPOINT_VERSION
        ):
            translated_groups = checkpoint.get("translated_groups", [])
            if len(translated_groups) > len(groups):
                raise ValueError(f"Invalid translation checkpoint for {relative_path}")
            for prior_group in groups[: len(translated_groups)]:
                headings = HEADING_RE.findall(prior_group)
                if headings:
                    current_heading = headings[-1]
        elif not force:
            raise ValueError(
                f"Stale checkpoint for {relative_path}; rerun with --force to start over"
            )

    for index, group in enumerate(groups[len(translated_groups) :], start=len(translated_groups) + 1):
        headings = HEADING_RE.findall(group)
        if headings:
            current_heading = headings[-1]
        translated_groups.append(translate_group(model, tokenizer, group, current_heading))
        save_checkpoint(
            checkpoint_path,
            {
                "version": CHECKPOINT_VERSION,
                "source_hash": source_hash,
                "model": MODEL,
                "translated_groups": translated_groups,
            },
        )
        print(f"{relative_path}: paragraph group {index}/{len(groups)}", flush=True)

    translated = "".join(translated_groups)
    if TEX_COMMAND_RE.findall(translated) != TEX_COMMAND_RE.findall(source):
        raise ValueError(f"TeX command sequence changed in {relative_path}")
    if not has_balanced_braces(translated):
        raise ValueError(f"The translated TeX contains unbalanced braces in {relative_path}")

    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary_path.write_text(translated, encoding="utf-8", newline="")
    temporary_path.replace(output_path)
    checkpoint_path.unlink(missing_ok=True)
    print(f"Wrote {output_path}", flush=True)


def read_braced_argument(text: str, opening: int) -> tuple[str, int]:
    if opening >= len(text) or text[opening] != "{":
        raise ValueError("Expected a braced LaTeX argument")
    depth = 1
    index = opening + 1
    while index < len(text):
        if text[index] == "\\":
            index += 2
            continue
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[opening + 1 : index], index + 1
        index += 1
    raise ValueError("Unclosed braced LaTeX argument")


def translate_nomenclature(
    source: str,
    model,
    tokenizer,
    checkpoint_path: Path,
    source_hash: str,
    force: bool,
) -> str:
    translated_lines: list[str] = []
    entry_count = 0
    translated_entries: list[str] = []
    if checkpoint_path.exists() and not force:
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        if checkpoint.get("source_hash") != source_hash or checkpoint.get("model") != MODEL:
            raise ValueError("Stale nomenclature checkpoint; rerun with --force to start over")
        translated_entries = checkpoint.get("translated_entries", [])

    for line in source.splitlines(keepends=True):
        command = re.match(r"(\\nomenclature)(?:\[([^\]]*)\])?(\s*)", line)
        if not command:
            translated_lines.append(line)
            continue

        position = command.end()
        symbol, position = read_braced_argument(line, position)
        description, end = read_braced_argument(line, position)
        if entry_count < len(translated_entries):
            translated_description = translated_entries[entry_count]
        else:
            translated_description = translate_nomenclature_description(description, model, tokenizer)
            translated_entries.append(translated_description)
            save_checkpoint(
                checkpoint_path,
                {
                    "version": CHECKPOINT_VERSION,
                    "source_hash": source_hash,
                    "model": MODEL,
                    "translated_entries": translated_entries,
                },
            )
        translated_lines.append(
            line[:position]
            + "{"
            + translated_description
            + line[end - 1 :]
        )
        entry_count += 1
        print(f"Nomenclature entry {entry_count}", flush=True)

    if entry_count == 0:
        raise ValueError("No nomenclature entries were found")
    return "".join(translated_lines)


def translate_nomenclature_description(description: str, model, tokenizer) -> str:
    protected, locked = protect_tex(description)
    pieces = re.split(rf"({PLACEHOLDER_RE.pattern}|[\[\]{{}}])", protected)
    translated_pieces: list[str] = []
    for piece in pieces:
        if piece in locked:
            translated_pieces.append(locked[piece])
        elif piece in {"[", "]", "{", "}"}:
            translated_pieces.append(piece)
        elif re.search(r"[A-Za-zÀ-ÿ]{2}", piece):
            translated_pieces.append(translate_nomenclature_label(piece, model, tokenizer))
        else:
            translated_pieces.append(piece)
    return "".join(translated_pieces)


def translate_nomenclature_label(text: str, model, tokenizer) -> str:
    from mlx_lm import generate

    leading = re.match(r"^\s*", text).group(0)
    trailing = re.search(r"\s*$", text).group(0)
    label = text.strip()
    prompt = tokenizer.apply_chat_template(
        [
            {
                "role": "user",
                "content": (
                    "Translate this short French nomenclature label into English. "
                    "Output only a short label: no explanation, formula, symbols, or TeX.\n\n"
                    f"{label}"
                ),
            }
        ],
        tokenize=False,
        add_generation_prompt=True,
    )
    for _ in range(3):
        translated = generate(
            model,
            tokenizer,
            prompt=prompt,
            max_tokens=min(64, max(24, len(text) // 3 + 16)),
        ).strip().splitlines()[0].strip().strip('"')
        if (
            translated
            and not TEX_COMMAND_RE.search(translated)
            and not any(character in translated for character in "${}=^_")
        ):
            return leading + translated + trailing
    raise ValueError(f"Model did not return a plain nomenclature label for: {text!r}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", action="append", choices=SOURCE_FILES)
    parser.add_argument("--force", action="store_true", help="replace existing English files")
    args = parser.parse_args()

    try:
        from mlx_lm import load
    except ImportError as error:
        print(
            "MLX-LM is unavailable. Run this with the dedicated environment: "
            "~/.venvs/mistral-nemo-mlx/bin/python translate_thesis.py",
            file=sys.stderr,
        )
        print(error, file=sys.stderr)
        return 2

    source_root = find_source_root()
    selected_files = args.file or list(SOURCE_FILES)
    try:
        model, tokenizer = load(MODEL, tokenizer_config={"fix_mistral_regex": True})
        for relative_path in selected_files:
            translate_file(source_root, relative_path, model, tokenizer, args.force)
    except Exception as error:
        print(f"Translation stopped: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())