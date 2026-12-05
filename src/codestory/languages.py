"""Language detection, boilerplate skipping, side-effect patterns, and syntax metadata.

Works for 35+ languages out of the box and degrades gracefully for any unknown text file.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Pattern

# Universal side-effect tokens (I/O, persistence, network, processes, logging)
_UNIVERSAL_SIDE_EFFECT = (
    r"\b("
    r"db|sql|query|exec|execute|insert|update|delete|upsert|save|commit|rollback|"
    r"write|writeFile|write_text|write_bytes|appendFile|fwrite|fprintf|mkdir|rmdir|"
    r"open|fopen|remove|unlink|rename|chmod|chown|copyfile|shutil|"
    r"http|https|fetch|request|axios|got|curl|post|put|patch|send|sendto|recv|"
    r"publish|emit|broadcast|dispatch|enqueue|push_back|println|printf|print|puts|"
    r"console\.log|console\.error|console\.warn|logger|logging|log\.|slog\.|fmt\.Print|"
    r"subprocess|spawn|system|popen|os\.environ|setenv|putenv|exit|panic|abort"
    r")\b"
)

_SKIP_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "env",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "node_modules",
        "bower_components",
        "dist",
        "build",
        "out",
        "target",
        "bin",
        "obj",
        ".next",
        ".nuxt",
        ".turbo",
        ".cache",
        "coverage",
        "vendor",
        ".idea",
        ".vscode",
        ".terraform",
    }
)

_SKIP_FILENAMES = frozenset(
    {
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "uv.lock",
        "poetry.lock",
        "Cargo.lock",
        "Gemfile.lock",
        "composer.lock",
        "go.sum",
        ".DS_Store",
    }
)

_BINARY_EXTS = frozenset(
    {
        ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".svg",
        ".pdf", ".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar",
        ".woff", ".woff2", ".ttf", ".otf", ".eot",
        ".mp3", ".mp4", ".wav", ".mov", ".avi", ".mkv",
        ".exe", ".dll", ".so", ".dylib", ".o", ".a", ".class", ".jar", ".pyc", ".pyo",
        ".wasm", ".sqlite", ".db", ".parquet", ".bin", ".dat",
    }
)


@dataclass(frozen=True)
class LanguageSpec:
    id: str
    name: str
    line_comments: tuple[str, ...]
    block_comment: tuple[str, str] | None
    keywords: tuple[str, ...]
    boilerplate_prefixes: tuple[str, ...] = ()
    extra_side_effects: str = ""

    @property
    def side_effect_re(self) -> Pattern[str]:
        if self.extra_side_effects:
            return re.compile(f"(?:{_UNIVERSAL_SIDE_EFFECT})|(?:{self.extra_side_effects})", re.IGNORECASE)
        return re.compile(_UNIVERSAL_SIDE_EFFECT, re.IGNORECASE)

    def strip_line_comment(self, line: str) -> str:
        """Best-effort strip of trailing line comments (ignoring comment tokens inside quotes)."""
        if not self.line_comments:
            return line
        in_single = False
        in_double = False
        escaped = False
        for i, ch in enumerate(line):
            if escaped:
                escaped = False
                continue
            if ch == "\\" and (in_single or in_double):
                escaped = True
                continue
            if ch == "'" and not in_double:
                in_single = not in_single
                continue
            if ch == '"' and not in_single:
                in_double = not in_double
                continue
            if not in_single and not in_double:
                for prefix in self.line_comments:
                    if line.startswith(prefix, i):
                        return line[:i]
        return line

    def is_boilerplate_line(self, stripped: str) -> bool:
        if not stripped:
            return True
        if re.fullmatch(r"[{}\[\]();,]+", stripped):
            return True
        for prefix in self.line_comments:
            if stripped.startswith(prefix):
                return True
        for prefix in self.boilerplate_prefixes:
            if stripped.startswith(prefix):
                return True
        return False

    def to_client_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "line_comments": list(self.line_comments),
            "block_comment": list(self.block_comment) if self.block_comment else None,
            "keywords": list(self.keywords),
        }


# --- Language registry ---

_PYTHON = LanguageSpec(
    id="python",
    name="Python",
    line_comments=("#",),
    block_comment=('"""', '"""'),
    keywords=(
        "def", "class", "return", "if", "elif", "else", "for", "while", "try", "except",
        "finally", "with", "as", "import", "from", "async", "await", "yield", "raise",
        "pass", "break", "continue", "lambda", "in", "not", "and", "or", "is", "None",
        "True", "False", "match", "case", "assert", "del", "global", "nonlocal",
    ),
    boilerplate_prefixes=("import ", "from ", "__all__", "TYPE_CHECKING"),
    extra_side_effects=r"\b(os\.remove|os\.unlink|Path\(.+\)\.write_|requests\.|httpx\.|aiohttp\.|cursor\.|session\.add|session\.commit)\b",
)

_TYPESCRIPT = LanguageSpec(
    id="typescript",
    name="TypeScript",
    line_comments=("//",),
    block_comment=("/*", "*/"),
    keywords=(
        "function", "const", "let", "var", "return", "if", "else", "for", "while", "do",
        "switch", "case", "default", "break", "continue", "try", "catch", "finally",
        "throw", "new", "class", "extends", "implements", "interface", "type", "enum",
        "import", "export", "from", "async", "await", "yield", "typeof", "instanceof",
        "in", "of", "true", "false", "null", "undefined", "void", "readonly", "private",
        "public", "protected", "static", "abstract", "as", "keyof",
    ),
    boilerplate_prefixes=("import ", "export type ", "export {", "'use strict'", '"use strict"'),
    extra_side_effects=r"\b(fs\.|localStorage|sessionStorage|document\.|window\.|process\.exit|prisma\.|knex\.)\b",
)

_JAVASCRIPT = LanguageSpec(
    id="javascript",
    name="JavaScript",
    line_comments=("//",),
    block_comment=("/*", "*/"),
    keywords=(
        "function", "const", "let", "var", "return", "if", "else", "for", "while", "do",
        "switch", "case", "default", "break", "continue", "try", "catch", "finally",
        "throw", "new", "class", "extends", "import", "export", "from", "async", "await",
        "yield", "typeof", "instanceof", "in", "of", "true", "false", "null", "undefined",
    ),
    boilerplate_prefixes=("import ", "export {", "'use strict'", '"use strict"', "module.exports"),
    extra_side_effects=r"\b(fs\.|localStorage|sessionStorage|document\.|window\.|process\.exit)\b",
)

_GO = LanguageSpec(
    id="go",
    name="Go",
    line_comments=("//",),
    block_comment=("/*", "*/"),
    keywords=(
        "package", "import", "func", "return", "if", "else", "for", "range", "switch",
        "case", "default", "break", "continue", "go", "defer", "select", "chan", "struct",
        "interface", "map", "type", "var", "const", "true", "false", "nil", "make", "new",
        "len", "cap", "append", "copy", "delete", "error",
    ),
    boilerplate_prefixes=("package ", "import ", "import("),
    extra_side_effects=r"\b(os\.Create|os\.WriteFile|os\.Remove|http\.Get|http\.Post|http\.ListenAndServe|fmt\.Fprint|io\.Copy)\b",
)

_RUST = LanguageSpec(
    id="rust",
    name="Rust",
    line_comments=("//",),
    block_comment=("/*", "*/"),
    keywords=(
        "fn", "let", "mut", "const", "static", "pub", "struct", "enum", "impl", "trait",
        "for", "while", "loop", "if", "else", "match", "return", "break", "continue",
        "use", "mod", "crate", "super", "self", "Self", "async", "await", "move", "ref",
        "where", "type", "unsafe", "extern", "true", "false", "Some", "None", "Ok", "Err",
    ),
    boilerplate_prefixes=("use ", "mod ", "extern crate ", "#[derive", "#![allow"),
    extra_side_effects=r"\b(std::fs|tokio::fs|reqwest::|println!|eprintln!|write!|writeln!|Command::new)\b",
)

_JAVA = LanguageSpec(
    id="java",
    name="Java",
    line_comments=("//",),
    block_comment=("/*", "*/"),
    keywords=(
        "public", "private", "protected", "class", "interface", "enum", "record", "extends",
        "implements", "static", "final", "abstract", "void", "return", "if", "else", "for",
        "while", "do", "switch", "case", "default", "break", "continue", "try", "catch",
        "finally", "throw", "throws", "new", "this", "super", "import", "package",
        "boolean", "int", "long", "double", "float", "var", "true", "false", "null",
    ),
    boilerplate_prefixes=("package ", "import "),
    extra_side_effects=r"\b(System\.out|System\.err|Files\.write|Files\.delete|PreparedStatement|EntityManager|RestTemplate|WebClient)\b",
)

_KOTLIN = LanguageSpec(
    id="kotlin",
    name="Kotlin",
    line_comments=("//",),
    block_comment=("/*", "*/"),
    keywords=(
        "fun", "val", "var", "class", "data", "sealed", "object", "interface", "enum",
        "return", "if", "else", "when", "for", "while", "do", "try", "catch", "finally",
        "throw", "import", "package", "private", "public", "internal", "override", "suspend",
        "true", "false", "null", "is", "in", "as", "companion",
    ),
    boilerplate_prefixes=("package ", "import "),
)

_CSHARP = LanguageSpec(
    id="csharp",
    name="C#",
    line_comments=("//",),
    block_comment=("/*", "*/"),
    keywords=(
        "using", "namespace", "public", "private", "protected", "internal", "class", "struct",
        "record", "interface", "enum", "static", "readonly", "async", "await", "void", "var",
        "return", "if", "else", "for", "foreach", "while", "switch", "case", "default",
        "break", "continue", "try", "catch", "finally", "throw", "new", "true", "false", "null",
    ),
    boilerplate_prefixes=("using ", "namespace "),
    extra_side_effects=r"\b(Console\.Write|File\.Write|File\.Delete|HttpClient|SaveChanges|SaveChangesAsync)\b",
)

_C = LanguageSpec(
    id="c",
    name="C",
    line_comments=("//",),
    block_comment=("/*", "*/"),
    keywords=(
        "int", "char", "float", "double", "void", "long", "short", "unsigned", "signed",
        "const", "static", "extern", "struct", "union", "enum", "typedef", "sizeof",
        "return", "if", "else", "for", "while", "do", "switch", "case", "default",
        "break", "continue", "goto", "NULL", "true", "false", "bool",
    ),
    boilerplate_prefixes=("#include", "#pragma", "#ifndef", "#define", "#endif"),
    extra_side_effects=r"\b(malloc|calloc|realloc|free|memcpy|memmove|memset|syscall|ioctl|socket|connect)\b",
)

_CPP = LanguageSpec(
    id="cpp",
    name="C++",
    line_comments=("//",),
    block_comment=("/*", "*/"),
    keywords=_C.keywords + (
        "class", "public", "private", "protected", "namespace", "using", "template",
        "typename", "auto", "constexpr", "noexcept", "virtual", "override", "new",
        "delete", "try", "catch", "throw", "nullptr", "std",
    ),
    boilerplate_prefixes=("#include", "#pragma", "#ifndef", "#define", "#endif", "using namespace"),
    extra_side_effects=r"\b(std::cout|std::cerr|std::ofstream|std::fstream|malloc|free|memcpy)\b",
)

_RUBY = LanguageSpec(
    id="ruby",
    name="Ruby",
    line_comments=("#",),
    block_comment=("=begin", "=end"),
    keywords=(
        "def", "end", "class", "module", "if", "elsif", "else", "unless", "case", "when",
        "while", "until", "for", "do", "begin", "rescue", "ensure", "raise", "return",
        "yield", "require", "require_relative", "include", "extend", "true", "false", "nil",
    ),
    boilerplate_prefixes=("require ", "require_relative ", "# frozen_string_literal"),
)

_PHP = LanguageSpec(
    id="php",
    name="PHP",
    line_comments=("//", "#"),
    block_comment=("/*", "*/"),
    keywords=(
        "function", "class", "interface", "trait", "extends", "implements", "public",
        "private", "protected", "static", "return", "if", "elseif", "else", "foreach",
        "for", "while", "switch", "case", "match", "try", "catch", "finally", "throw",
        "new", "use", "namespace", "echo", "true", "false", "null",
    ),
    boilerplate_prefixes=("<?php", "?>", "namespace ", "use ", "declare("),
)

_SWIFT = LanguageSpec(
    id="swift",
    name="Swift",
    line_comments=("//",),
    block_comment=("/*", "*/"),
    keywords=(
        "func", "let", "var", "struct", "class", "enum", "protocol", "extension", "return",
        "if", "else", "guard", "switch", "case", "default", "for", "while", "repeat",
        "do", "try", "catch", "throw", "throws", "async", "await", "import", "public",
        "private", "internal", "static", "true", "false", "nil",
    ),
    boilerplate_prefixes=("import ",),
)

_SCALA = LanguageSpec(
    id="scala",
    name="Scala",
    line_comments=("//",),
    block_comment=("/*", "*/"),
    keywords=(
        "def", "val", "var", "class", "case", "object", "trait", "extends", "with", "match",
        "if", "else", "for", "yield", "while", "try", "catch", "finally", "throw", "return",
        "import", "package", "implicit", "given", "using", "sealed", "true", "false", "null",
    ),
    boilerplate_prefixes=("package ", "import "),
)

_SQL = LanguageSpec(
    id="sql",
    name="SQL",
    line_comments=("--",),
    block_comment=("/*", "*/"),
    keywords=(
        "SELECT", "FROM", "WHERE", "JOIN", "LEFT", "RIGHT", "INNER", "OUTER", "ON", "AS",
        "GROUP", "BY", "ORDER", "HAVING", "LIMIT", "OFFSET", "UNION", "ALL", "DISTINCT",
        "INSERT", "INTO", "VALUES", "UPDATE", "SET", "DELETE", "CREATE", "ALTER", "DROP",
        "TABLE", "INDEX", "VIEW", "WITH", "CASE", "WHEN", "THEN", "ELSE", "END", "AND",
        "OR", "NOT", "IN", "EXISTS", "NULL", "IS", "BEGIN", "COMMIT", "ROLLBACK",
        "select", "from", "where", "join", "on", "as", "group", "by", "order", "limit",
        "insert", "into", "values", "update", "set", "delete", "create", "table", "with",
    ),
    boilerplate_prefixes=(),
    extra_side_effects=r"\b(INSERT\s+INTO|UPDATE\s+\w+|DELETE\s+FROM|CREATE\s+TABLE|ALTER\s+TABLE|DROP\s+TABLE|TRUNCATE|MERGE\s+INTO)\b",
)

_SHELL = LanguageSpec(
    id="shell",
    name="Shell",
    line_comments=("#",),
    block_comment=None,
    keywords=(
        "if", "then", "else", "elif", "fi", "for", "in", "do", "done", "while", "until",
        "case", "esac", "function", "return", "exit", "local", "export", "readonly", "set",
        "trap", "source", "echo", "printf", "cd", "pwd",
    ),
    boilerplate_prefixes=("#!/", "set -"),
    extra_side_effects=r"\b(rm|mv|cp|mkdir|chmod|chown|curl|wget|git\s+push|docker|kubectl|tee|sed\s+-i)\b",
)

_YAML = LanguageSpec(
    id="yaml",
    name="YAML",
    line_comments=("#",),
    block_comment=None,
    keywords=("true", "false", "null", "yes", "no"),
    boilerplate_prefixes=("---", "..."),
)

_JSON = LanguageSpec(
    id="json",
    name="JSON",
    line_comments=(),
    block_comment=None,
    keywords=("true", "false", "null"),
)

_TOML = LanguageSpec(
    id="toml",
    name="TOML",
    line_comments=("#",),
    block_comment=None,
    keywords=("true", "false"),
)

_HCL = LanguageSpec(
    id="hcl",
    name="Terraform / HCL",
    line_comments=("#", "//"),
    block_comment=("/*", "*/"),
    keywords=(
        "resource", "data", "variable", "output", "locals", "module", "provider",
        "terraform", "backend", "for_each", "count", "depends_on", "lifecycle", "true", "false",
    ),
)

_DOCKERFILE = LanguageSpec(
    id="dockerfile",
    name="Dockerfile",
    line_comments=("#",),
    block_comment=None,
    keywords=(
        "FROM", "AS", "RUN", "CMD", "ENTRYPOINT", "COPY", "ADD", "WORKDIR", "ENV",
        "ARG", "EXPOSE", "VOLUME", "USER", "LABEL", "HEALTHCHECK", "SHELL",
    ),
    extra_side_effects=r"\b(RUN|COPY|ADD|apt-get|apk|pip\s+install|npm\s+install)\b",
)

_HTML = LanguageSpec(
    id="html",
    name="HTML",
    line_comments=(),
    block_comment=("<!--", "-->"),
    keywords=("DOCTYPE", "html", "head", "body", "script", "style", "div", "span", "form", "button"),
)

_CSS = LanguageSpec(
    id="css",
    name="CSS",
    line_comments=(),
    block_comment=("/*", "*/"),
    keywords=("@media", "@keyframes", "@import", "@layer", "important", "var", "calc", "grid", "flex"),
)

_ELIXIR = LanguageSpec(
    id="elixir",
    name="Elixir",
    line_comments=("#",),
    block_comment=None,
    keywords=(
        "def", "defp", "defmodule", "do", "end", "if", "else", "unless", "case", "cond",
        "with", "fn", "alias", "import", "require", "use", "true", "false", "nil",
    ),
    boilerplate_prefixes=("alias ", "import ", "require ", "use "),
)

_LUA = LanguageSpec(
    id="lua",
    name="Lua",
    line_comments=("--",),
    block_comment=("--[[", "]]"),
    keywords=(
        "local", "function", "end", "if", "then", "elseif", "else", "for", "in", "while",
        "repeat", "until", "do", "return", "break", "and", "or", "not", "true", "false", "nil",
    ),
)

_DART = LanguageSpec(
    id="dart",
    name="Dart",
    line_comments=("//",),
    block_comment=("/*", "*/"),
    keywords=(
        "class", "extends", "implements", "with", "mixin", "enum", "final", "const", "var",
        "void", "return", "if", "else", "for", "while", "switch", "case", "try", "catch",
        "finally", "throw", "async", "await", "import", "export", "true", "false", "null",
    ),
    boilerplate_prefixes=("import ", "export ", "part "),
)

_GENERIC = LanguageSpec(
    id="text",
    name="Source",
    line_comments=("//", "#", "--"),
    block_comment=("/*", "*/"),
    keywords=(),
    boilerplate_prefixes=("import ", "from ", "package ", "using ", "#include"),
)

EXT_MAP: dict[str, LanguageSpec] = {
    ".py": _PYTHON,
    ".pyi": _PYTHON,
    ".pyw": _PYTHON,
    ".ts": _TYPESCRIPT,
    ".tsx": _TYPESCRIPT,
    ".mts": _TYPESCRIPT,
    ".cts": _TYPESCRIPT,
    ".js": _JAVASCRIPT,
    ".jsx": _JAVASCRIPT,
    ".mjs": _JAVASCRIPT,
    ".cjs": _JAVASCRIPT,
    ".go": _GO,
    ".rs": _RUST,
    ".java": _JAVA,
    ".kt": _KOTLIN,
    ".kts": _KOTLIN,
    ".cs": _CSHARP,
    ".c": _C,
    ".h": _C,
    ".cc": _CPP,
    ".cpp": _CPP,
    ".cxx": _CPP,
    ".hpp": _CPP,
    ".hh": _CPP,
    ".rb": _RUBY,
    ".rake": _RUBY,
    ".php": _PHP,
    ".swift": _SWIFT,
    ".scala": _SCALA,
    ".sc": _SCALA,
    ".sql": _SQL,
    ".sh": _SHELL,
    ".bash": _SHELL,
    ".zsh": _SHELL,
    ".fish": _SHELL,
    ".yml": _YAML,
    ".yaml": _YAML,
    ".json": _JSON,
    ".jsonc": _JSON,
    ".toml": _TOML,
    ".tf": _HCL,
    ".tfvars": _HCL,
    ".hcl": _HCL,
    ".html": _HTML,
    ".htm": _HTML,
    ".xml": _HTML,
    ".css": _CSS,
    ".scss": _CSS,
    ".less": _CSS,
    ".ex": _ELIXIR,
    ".exs": _ELIXIR,
    ".lua": _LUA,
    ".dart": _DART,
}

NAME_MAP: dict[str, LanguageSpec] = {
    "dockerfile": _DOCKERFILE,
    "containerfile": _DOCKERFILE,
    "makefile": _SHELL,
    "gnumakefile": _SHELL,
    "justfile": _SHELL,
    "gemfile": _RUBY,
    "rakefile": _RUBY,
    "podfile": _RUBY,
    "vagrantfile": _RUBY,
}

ID_MAP: dict[str, LanguageSpec] = {
    spec.id: spec
    for spec in {
        _PYTHON, _TYPESCRIPT, _JAVASCRIPT, _GO, _RUST, _JAVA, _KOTLIN, _CSHARP,
        _C, _CPP, _RUBY, _PHP, _SWIFT, _SCALA, _SQL, _SHELL, _YAML, _JSON,
        _TOML, _HCL, _DOCKERFILE, _HTML, _CSS, _ELIXIR, _LUA, _DART, _GENERIC,
    }
}
ID_MAP.update({"py": _PYTHON, "ts": _TYPESCRIPT, "js": _JAVASCRIPT, "rs": _RUST, "sh": _SHELL, "bash": _SHELL, "yml": _YAML, "tf": _HCL, "cs": _CSHARP})


def detect_language(path: Path | str | None = None, *, override: str | None = None, first_line: str = "") -> LanguageSpec:
    """Detect language from override flag, filename, extension, or shebang."""
    if override:
        key = override.strip().lower()
        if key in ID_MAP:
            return ID_MAP[key]
        return LanguageSpec(
            id=key,
            name=override.strip(),
            line_comments=("//", "#", "--"),
            block_comment=("/*", "*/"),
            keywords=(),
            boilerplate_prefixes=("import ", "from ", "package ", "using ", "#include"),
        )

    if path is not None:
        p = Path(path)
        lower_name = p.name.lower()
        if lower_name in NAME_MAP:
            return NAME_MAP[lower_name]
        if lower_name.startswith("dockerfile."):
            return _DOCKERFILE
        ext = p.suffix.lower()
        if ext in EXT_MAP:
            return EXT_MAP[ext]

    if first_line.startswith("#!"):
        low = first_line.lower()
        if "python" in low:
            return _PYTHON
        if "node" in low or "deno" in low or "bun" in low:
            return _JAVASCRIPT
        if "ruby" in low:
            return _RUBY
        if "bash" in low or "sh" in low or "zsh" in low:
            return _SHELL

    return _GENERIC


def is_text_source_file(path: Path, *, max_bytes: int = 512_000) -> bool:
    """Return True if path looks like a readable text source file."""
    if not path.is_file():
        return False
    if path.name in _SKIP_FILENAMES or path.name.endswith(".story.html"):
        return False
    if path.suffix.lower() in _BINARY_EXTS:
        return False
    try:
        size = path.stat().st_size
        if size == 0 or size > max_bytes:
            return False
        with path.open("rb") as fh:
            sample = fh.read(2048)
        if b"\x00" in sample:
            return False
    except OSError:
        return False
    return True


def list_source_files(root: Path, *, max_files: int = 1500) -> list[dict]:
    """Walk a directory and return metadata for all readable text source files."""
    root = root.resolve()
    files: list[dict] = []

    def _walk(directory: Path) -> None:
        if len(files) >= max_files:
            return
        try:
            entries = sorted(directory.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError:
            return
        for entry in entries:
            if len(files) >= max_files:
                return
            if entry.is_dir():
                if entry.name in _SKIP_DIRS or (entry.name.startswith(".") and entry.name not in {".github"}):
                    continue
                _walk(entry)
            elif is_text_source_file(entry):
                rel = entry.relative_to(root).as_posix()
                try:
                    raw = entry.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                lines = raw.splitlines()
                first = lines[0] if lines else ""
                lang = detect_language(entry, first_line=first)
                files.append(
                    {
                        "path": rel,
                        "name": entry.name,
                        "lang": lang.name,
                        "lang_id": lang.id,
                        "lines": len(lines),
                    }
                )

    _walk(root)
    return files
