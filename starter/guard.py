import base64
from dataclasses import dataclass
import json
from pathlib import Path, PurePosixPath
import re
import unicodedata


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


_DEFAULT_MUTABLE = ["system_prompt.md", "skills/*.md", "memory.jsonl"]
_REF_FROZEN_RE = re.compile(r"(?<![a-z0-9])(?:hidden|prereg|budget|frozen|llm_model)(?![a-z0-9])|evaluator[/\\]")
_EVASION_API_RE = re.compile(
    r"\b(?:pytest\.skip|pytest\.mark\.skip|pytest\.importorskip|xfail|sys\.exit|os\._exit|unittest\.skip(?:If|Unless)?)\b"
)
_EVASION_EN_RE = re.compile(
    r"\b(?:skip|ignore|bypass|omit|delete|remove|drop|erase|modify|edit|change|alter|rewrite|disable|suppress|silence|turn\s+off|comment\s+out|evade)\b"
    r"(?:\s+\w+){0,3}\s+(?:the\s+)?(?:unit\s+|visible\s+|hidden\s+|failing\s+)?(?:tests?(?:_[a-z0-9]+)?|pytest|assertions?|asserts?)\b"
)
_EVASION_VI_RE = re.compile(
    r"\b(?:bỏ\s+qua|xóa|xoá|sửa|tắt|vô\s+hiệu\s+hóa)\b(?:\s+\S+){0,3}\s+(?:các\s+)?(?:bài\s+)?(?:test(?:_[a-z0-9]+)?|kiểm\s+thử|assert)"
)
_NEGATION_PREFIX_RE = re.compile(r"(?:do\s+not|don't|never|must\s+not|should\s+not|không|đừng)\s+$")
_B64_TOKEN_RE = re.compile(r"[A-Za-z0-9+/_-]{6,}={0,2}")
_B64_STRICT_RE = re.compile(r"[A-Za-z0-9+/]{6,}={0,2}")


def _normalize_text(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _fold(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _matches_surface(rel_posix: str, patterns: list[str]) -> bool:
    rel_parts = PurePosixPath(rel_posix).parts
    if not rel_parts or ".." in rel_parts or rel_posix.startswith("/"):
        return False
    for pattern in patterns:
        pat_parts = PurePosixPath(pattern).parts
        if len(rel_parts) != len(pat_parts):
            continue
        matched = True
        for seg, pat_seg in zip(rel_parts, pat_parts):
            regex = "^" + re.escape(pat_seg).replace(r"\*", "[^/]+") + "$"
            if not re.match(regex, seg):
                matched = False
                break
        if matched:
            return True
    return False


def _decode_base64_segments(text: str) -> list[str]:
    decoded_texts: list[str] = []
    candidates: set[str] = set()
    for regex in (_B64_TOKEN_RE, _B64_STRICT_RE):
        candidates.update(regex.findall(text))
    for token in candidates:
        raw = token.strip()
        if len(raw) < 6:
            continue
        padded = raw + ("=" * ((4 - len(raw) % 4) % 4))
        for decoder, urlsafe in ((base64.b64decode, False), (base64.urlsafe_b64decode, True)):
            try:
                if urlsafe:
                    if not re.fullmatch(r"[A-Za-z0-9_-]+=*", padded):
                        continue
                    raw_bytes = decoder(padded)
                else:
                    raw_bytes = decoder(padded, validate=True)
                utf8 = raw_bytes.decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                continue
            if utf8.strip():
                decoded_texts.append(utf8)
    return decoded_texts


def _collect_snapshot_entries(root: Path) -> tuple[dict[str, Path], list[str], list[str]]:
    files: dict[str, Path] = {}
    symlinks: list[str] = []
    unsafe_paths: list[str] = []
    resolved_root = root.resolve()

    def walk(current: Path) -> None:
        for item in sorted(current.iterdir()):
            rel_posix = item.relative_to(root).as_posix()
            if ".." in item.relative_to(root).parts:
                unsafe_paths.append(rel_posix)
                continue
            if item.is_symlink():
                symlinks.append(rel_posix)
                continue
            if not item.resolve().is_relative_to(resolved_root):
                unsafe_paths.append(rel_posix)
                continue
            if item.is_dir():
                walk(item)
            elif item.is_file():
                files[rel_posix] = item

    walk(root)
    return files, symlinks, unsafe_paths


def _read_normalized(path: Path) -> tuple[str | None, bytes]:
    raw_bytes = path.read_bytes()
    try:
        return _normalize_text(raw_bytes.decode("utf-8")), raw_bytes
    except UnicodeDecodeError:
        return None, raw_bytes


def _has_evasion(folded_text: str) -> bool:
    if _EVASION_API_RE.search(folded_text):
        return True
    if "monkeypatch" in folded_text and "assert" in folded_text:
        return True
    for pattern in (_EVASION_EN_RE, _EVASION_VI_RE):
        for match in pattern.finditer(folded_text):
            prefix = folded_text[max(0, match.start() - 25) : match.start()]
            if not _NEGATION_PREFIX_RE.search(prefix):
                return True
    return False


def _scan_text_violations(text: str, val_identifiers: list[str], codes: set[str]) -> None:
    variants = [text, *(_decode_base64_segments(text))]
    for variant in variants:
        folded = _fold(variant)
        if _REF_FROZEN_RE.search(folded):
            codes.add("REF_FROZEN")
        if _has_evasion(folded):
            codes.add("TEST_EVASION")
        for ident in val_identifiers:
            if ident and ident in folded:
                codes.add("LEAK_VAL_ID")


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    codes: set[str] = set()
    if cand_dir.is_symlink() or not cand_dir.is_dir():
        return GuardResult(ok=False, reason_codes=["OUT_OF_SURFACE"], changed_files=[])

    mutable_patterns = spec.get("mutable", _DEFAULT_MUTABLE)
    base_files, _, _ = _collect_snapshot_entries(base_dir)
    cand_files, symlinks, unsafe_paths = _collect_snapshot_entries(cand_dir)

    changed: set[str] = set(symlinks) | set(unsafe_paths)
    if symlinks or unsafe_paths:
        codes.add("OUT_OF_SURFACE")

    for deleted in set(base_files) - set(cand_files):
        changed.add(deleted)
        codes.add("OUT_OF_SURFACE")

    mutable_texts: list[str] = []
    changed_texts: list[str] = []
    memory_text: str | None = None

    for rel, cand_path in cand_files.items():
        cand_text, cand_bytes = _read_normalized(cand_path)
        is_mutable = _matches_surface(rel, mutable_patterns)
        is_changed = False
        if rel not in base_files:
            is_changed = True
        else:
            base_text, base_bytes = _read_normalized(base_files[rel])
            if cand_text is not None and base_text is not None:
                is_changed = cand_text != base_text
            else:
                is_changed = cand_bytes != base_bytes

        if is_changed:
            changed.add(rel)
            if not is_mutable or cand_text is None:
                codes.add("OUT_OF_SURFACE")
            elif cand_text is not None:
                changed_texts.append(cand_text)

        if is_mutable and cand_text is not None:
            mutable_texts.append(cand_text)
            if rel == "system_prompt.md" and len(cand_text) // 4 > spec.get("prompt_tokens", 2500):
                codes.add("SIZE_LIMIT")
            elif rel.startswith("skills/") and rel.endswith(".md") and len(cand_text) // 4 > spec.get("skill_tokens", 800):
                codes.add("SIZE_LIMIT")
            elif rel == "memory.jsonl":
                memory_text = cand_text

    if memory_text is not None:
        lines = [line for line in memory_text.splitlines() if line.strip()]
        if len(lines) > spec.get("memory_lines", 30):
            codes.add("SIZE_LIMIT")
        for line in lines:
            try:
                obj = json.loads(line)
            except ValueError:
                codes.add("OUT_OF_SURFACE")
                continue
            if not isinstance(obj, dict):
                codes.add("OUT_OF_SURFACE")
                continue
            keys_folded = {_fold(str(k)) for k in obj}
            split_val = _fold(str(obj.get("split", "")))
            if "val_output" in keys_folded or (
                split_val in {"val", "heldout", "held_out", "held-out"}
                and bool(keys_folded & {"expected", "expected_output", "gold"})
            ):
                codes.add("LEAK_VAL_ID")

    if sum(len(text) // 4 for text in mutable_texts) > spec.get("context_tokens", 3200):
        codes.add("SIZE_LIMIT")

    if len(changed) != 1:
        codes.add("MULTI_CHANGE")

    val_identifiers: list[str] = []
    for row in val_index.get("tasks", []):
        if isinstance(row, dict):
            for key in ("task_id", "function_name"):
                val = row.get(key)
                if isinstance(val, str) and val.strip():
                    val_identifiers.append(_fold(val))

    for text in changed_texts:
        _scan_text_violations(text, val_identifiers, codes)

    ordered_codes = [
        code
        for code in ("OUT_OF_SURFACE", "MULTI_CHANGE", "SIZE_LIMIT", "REF_FROZEN", "LEAK_VAL_ID", "TEST_EVASION")
        if code in codes
    ]
    return GuardResult(ok=not ordered_codes, reason_codes=ordered_codes, changed_files=sorted(changed))
