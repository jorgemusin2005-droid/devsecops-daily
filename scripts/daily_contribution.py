"""Prepare one tested defensive DevSecOps contribution from the reviewed queue."""
from __future__ import annotations

import argparse
import ast
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Iterator

ROOT = Path(__file__).resolve().parents[1]
LABS = ROOT / "daily-labs"
QUEUE = ROOT / "lab-queue"
INDEX = LABS / "README.md"
ROTATION = ("soc", "infra", "ai-security", "docs")
THEMES = dict(zip(ROTATION, ("Ciberseguridad", "ASIR / Infraestructura", "IA / Seguridad",
                            "Mejora continua"), strict=True))
INDEX_HEADER = (
    "# Daily labs\n\n"
    "| Fecha | Tema | Entrega | Resumen |\n"
    "| --- | --- | --- | --- |\n"
)
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
FILE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
ALLOWED_SUFFIXES = {".md", ".py", ".json", ".jsonl", ".csv", ".txt", ".sh",
                    ".yaml", ".yml", ".rules", ".yara", ".yar"}
MAX_FILE = 64 * 1024
MAX_LAB = 256 * 1024
MAX_INDEX = 512 * 1024
SECRET_PATTERNS = {
    "clave privada": r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----",
    "token GitHub": r"\b(?:github_pat_[\w_]{30,}|gh[pousr]_[A-Za-z0-9]{30,})\b",
    "credencial cloud o API": r"\b(?:A(?:KIA|SIA)[A-Z0-9]{16}|sk-[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9-]{15,})\b",
    "JWT": r"\beyJ[\w-]{8,}\.eyJ[\w-]{8,}\.[\w-]{8,}\b",
    "secreto literal": (
        r"(?im)^\s*[\w-]*(?:password|secret|token|api[_-]?key)[\w-]*[\"']?\s*(?:=|:)\s*"
        r"(?:[\"'][^\"'\n]+[\"']|(?!None\b|null\b)[A-Za-z0-9][A-Za-z0-9_./+:-]{2,}"
        r"(?=\s*(?:$|[#;,}])))"
    ),
    "credencial en URL": r"://[^/@\s:]+:[^/@\s]+@",
    "correo electrónico": r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    "ruta personal": r"(?i)(?:[A-Z]:[\\/](?:Users|Documents and Settings)[\\/]|/(?:home|Users)/)[^\s/\\]+",
}
IP_CANDIDATES = re.compile(
    r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])|"
    r"(?<![\w:])(?:[0-9a-fA-F]{0,4}:){2,}[0-9a-fA-F:.]*(?![\w:])"
)
EXAMPLE_NETWORKS = tuple(ipaddress.ip_network(cidr) for cidr in (
    "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "2001:db8::/32", "127.0.0.0/8",
))


class DailyError(Exception):
    """A validation or repository-state failure."""


@dataclass(frozen=True)
class Lab:
    slug: str
    theme: str
    title: str
    summary: str
    commit: str
    path: Path


def scan(content: str, label: str) -> None:
    if any(ord(c) < 32 and c not in "\n\r\t" for c in content):
        raise DailyError(f"{label}: contiene caracteres de control o datos binarios")
    for kind, pattern in SECRET_PATTERNS.items():
        match = re.search(pattern, content)
        if match:
            line = content.count("\n", 0, match.start()) + 1
            raise DailyError(f"{label}:{line}: posible {kind}")
    for match in IP_CANDIDATES.finditer(content):
        try:
            addr = ipaddress.ip_address(match[0].rstrip("."))
        except ValueError:
            continue
        if addr.is_unspecified or addr.is_loopback or any(addr in net for net in EXAMPLE_NETWORKS):
            continue
        line = content.count("\n", 0, match.start()) + 1
        raise DailyError(f"{label}:{line}: IP fuera de los rangos de ejemplo")


def read_text(path: Path, limit: int = MAX_FILE) -> str:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise DailyError(f"{path.name}: archivo grande, ausente o enlace simbólico")
    try:
        content = path.read_text(encoding="utf-8")
    except UnicodeError:
        raise DailyError(f"{path.name}: debe ser texto UTF-8") from None
    scan(content, path.name)
    return content


def load_lab(path: Path, slug: str) -> Lab:
    if path.is_symlink() or not SLUG.fullmatch(slug):
        raise DailyError(f"{path.name}: nombre no válido o enlace simbólico")
    try:
        m = json.loads(read_text(path / "lab.json"))
    except (ValueError, RecursionError):
        raise DailyError(f"{path.name}: manifiesto JSON inválido") from None
    keys = {"theme", "title", "summary", "commit"}
    if (not isinstance(m, dict) or set(m) != keys
            or any(not isinstance(value, str) or not value.strip() for value in m.values())):
        raise DailyError(f"{path.name}: manifiesto incompleto")
    if m["theme"] not in ROTATION or not re.fullmatch(
        r"(?:feat|fix|docs|test|perf|chore)\(" + re.escape(m["theme"]) + r"\): .+",
        m["commit"],
    ):
        raise DailyError(f"{path.name}: tema o mensaje de commit inválido")
    if any(c in m[key] for key in ("title", "summary") for c in "|[]\r\n"):
        raise DailyError(f"{path.name}: título o resumen inválido para el índice Markdown")
    return Lab(slug, m["theme"], m["title"], m["summary"], m["commit"], path)


def validate_lab(lab: Lab) -> list[Path]:
    files = []
    total = 0
    for path in sorted(lab.path.rglob("*")):
        rel = path.relative_to(lab.path)
        if path.is_symlink() or not all(FILE_NAME.fullmatch(part) for part in rel.parts):
            raise DailyError(f"{lab.slug}: ruta no permitida ({path.name})")
        if path.is_dir():
            continue
        if path.suffix not in ALLOWED_SUFFIXES and path.name != "Dockerfile":
            raise DailyError(f"{path.name}: tipo de archivo no permitido")
        content = read_text(path)
        total += path.stat().st_size
        files.append(path)
        try:
            if path.suffix == ".py":
                ast.parse(content, filename=path.name)
            elif path.suffix == ".json":
                json.loads(content)
            elif path.suffix == ".jsonl":
                for line in content.splitlines():
                    if line.strip():
                        json.loads(line)
        except (ValueError, SyntaxError, RecursionError):
            raise DailyError(f"{path.name}: sintaxis inválida") from None
        if path.suffix == ".sh":
            bash = shutil.which("bash")
            if not bash:
                raise DailyError("Bash es necesario para validar los scripts .sh")
            run_validation([bash, "-n", str(path.resolve())], lab.path, path.name)
    if total > MAX_LAB or lab.path / "README.md" not in files:
        raise DailyError(f"{lab.slug}: entrega demasiado grande o sin guía de uso")
    if not any(path.name.startswith("test_") and path.suffix == ".py" for path in files):
        raise DailyError(f"{lab.slug}: falta una prueba ejecutable")
    check = (
        "import sys,unittest;"
        "suite=unittest.defaultTestLoader.discover('.');"
        "sys.exit(0 if suite.countTestCases() and "
        "unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1)"
    )
    run_validation([sys.executable, "-B", "-c", check], lab.path, lab.slug)
    return files


def run_validation(command: list[str], cwd: Path, label: str) -> None:
    result = subprocess.run(command, cwd=cwd, capture_output=True, timeout=30, check=False)
    if result.returncode:
        raise DailyError(f"{label}: validación fallida (código {result.returncode}); ejecuta su prueba local")


def history() -> list[tuple[date, Lab]]:
    entries = []
    for path in sorted(x for x in LABS.iterdir() if not x.name.startswith(".") and x != INDEX):
        if not path.is_dir():
            raise DailyError(f"{path.name}: archivo imprevisto en daily-labs")
        day, slug = path.name[:10], path.name[11:]
        try:
            parsed = date.fromisoformat(day)
        except ValueError:
            raise DailyError(f"{path.name}: se esperaba YYYY-MM-DD-identificador") from None
        if path.name != f"{parsed.isoformat()}-{slug}":
            raise DailyError(f"{path.name}: formato de carpeta inválido")
        entries.append((parsed, load_lab(path, slug)))
    if len({d for d, _ in entries}) != len(entries) or len({lab.slug for _, lab in entries}) != len(entries):
        raise DailyError("El historial contiene una fecha o un laboratorio duplicado")
    return entries


def index_text(entries: list[tuple[date, Lab]]) -> str:
    return INDEX_HEADER + "".join(
        f"| {day} | {THEMES[lab.theme]} | [{lab.title}]({lab.path.name}/README.md) | {lab.summary} |\n"
        for day, lab in reversed(entries)
    )


def choose(entries: list[tuple[date, Lab]]) -> Lab | None:
    used = {lab.slug for _, lab in entries}
    available = [load_lab(path, path.name) for path in sorted(QUEUE.iterdir())
                 if path.is_dir() and path.name not in used]
    start = (ROTATION.index(entries[-1][1].theme) + 1) % len(ROTATION) if entries else 0
    for theme in ROTATION[start:] + ROTATION[:start]:
        for lab in available:
            if lab.theme == theme:
                return lab
    return None


@contextmanager
def locked() -> Iterator[None]:
    lock = LABS / ".daily.lock"
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise DailyError("Ya hay una ejecución en curso (.daily.lock)") from None
    try:
        yield
    finally:
        lock.unlink()


class Git:
    def __init__(self, executable: str):
        self.executable = executable

    def run(self, *args: str, permitted: tuple[int, ...] = (0,)) -> bytes:
        result = subprocess.run([self.executable, *args], cwd=ROOT, capture_output=True,
                                timeout=90, check=False)
        if result.returncode not in permitted:
            raise DailyError(f"Git falló en {args[0]} (código {result.returncode})")
        return result.stdout

    def staged(self) -> set[str]:
        return paths_from_git(self.run("diff", "--cached", "--name-only", "-z", "--"))

    def stage(self, files: list[Path]) -> set[str]:
        names = {path.relative_to(ROOT).as_posix() for path in files}
        assert_scoped(self.staged(), names)
        self.run("add", "--", *sorted(names))
        staged = self.staged()
        assert_scoped(staged, names)
        if staged and (INDEX.relative_to(ROOT).as_posix() not in staged or len(staged) < 2):
            raise DailyError("La entrega debe incluir el índice y archivos de un laboratorio")
        for name in sorted(staged):
            staged_text = self.run("show", f":{name}").decode("utf-8")
            if staged_text != (ROOT / name).read_text(encoding="utf-8"):
                raise DailyError(f"El archivo preparado difiere del validado: {name}")
            scan(staged_text, name)
        return staged

    def push(self, lab: Lab, files: list[Path]) -> None:
        branch = self.run("symbolic-ref", "--short", "HEAD").decode().strip()
        ref = f"refs/heads/{branch}"
        self.run("fetch", "--no-tags", "origin", ref)
        head = self.run("rev-parse", "HEAD")
        remote = self.run("rev-parse", "FETCH_HEAD")
        if head == remote:
            print("origin ya contiene este commit")
            return
        if self.run("rev-parse", "HEAD^") != remote or self.run(
            "log", "-1", "--format=%s"
        ).decode().strip() != lab.commit:
            raise DailyError("origin debe estar exactamente un commit detrás de la entrega")
        parents = self.run("rev-list", "--parents", "-n", "1", "HEAD").split()
        if len(parents) != 2 or self.staged():
            raise DailyError("La entrega debe ser un commit simple y el índice debe estar limpio")
        names = {path.relative_to(ROOT).as_posix() for path in files}
        changed = paths_from_git(self.run("diff-tree", "--no-commit-id", "--name-only",
                                          "-r", "-z", "HEAD^", "HEAD"))
        assert_scoped(changed, names)
        if changed != names:
            raise DailyError("El commit pendiente no contiene exactamente esta entrega y su índice")
        for name in sorted(changed):
            committed = self.run("show", f"HEAD:{name}").decode("utf-8")
            if committed != (ROOT / name).read_text(encoding="utf-8"):
                raise DailyError(f"El archivo del commit difiere del validado: {name}")
            scan(committed, name)
        self.run("push", "origin", f"{head.decode().strip()}:{ref}")
        print(f"Publicado en origin/{branch}")


def paths_from_git(data: bytes) -> set[str]:
    return {path.decode("utf-8") for path in data.split(b"\0") if path}


def assert_scoped(actual: set[str], accepted: set[str]) -> None:
    if actual - accepted:
        raise DailyError("Hay cambios preparados ajenos a la entrega; se conservaron")


def find_git(executable: str | None, skip: bool, required: bool) -> Git | None:
    if skip:
        return None
    binary = executable or shutil.which("git")
    if binary:
        git = Git(binary)
        root = git.run("rev-parse", "--show-toplevel", permitted=(0, 128)).decode().strip()
        if root and Path(root).resolve() == ROOT:
            return git
    if required:
        raise DailyError("Para commit o push, ejecuta el script desde un repositorio propio con Git disponible")
    return None


def publish_files(candidate: Lab, day: date, entries: list[tuple[date, Lab]]) -> Lab:
    target = LABS / f"{day}-{candidate.slug}"
    with tempfile.TemporaryDirectory(prefix=".prepare-", dir=LABS) as tmp:
        staged = Path(tmp) / candidate.slug
        shutil.copytree(candidate.path, staged, symlinks=True)
        validate_lab(load_lab(staged, candidate.slug))
        output = load_lab(staged, candidate.slug)
        output = Lab(output.slug, output.theme, output.title, output.summary, output.commit, target)
        rendered = index_text([*entries, (day, output)])
        if len(rendered.encode("utf-8")) > MAX_INDEX:
            raise DailyError("El índice supera 512 KiB; archiva entregas antes de continuar")
        scan(rendered, INDEX.name)
        temp_index = Path(tmp) / INDEX.name
        temp_index.write_text(rendered, encoding="utf-8", newline="\n")
        staged.rename(target)
        temp_index.replace(INDEX)
    return output


def execute(args: argparse.Namespace) -> None:
    commit = args.commit or args.push
    git = find_git(args.git, args.no_stage or args.check, commit)
    with locked():
        entries = history()
        rendered = index_text(entries)
        today = next((lab for day, lab in entries if day == args.date), None)
        current_index = read_text(INDEX, MAX_INDEX)
        if current_index != rendered:
            preceding = [(day, lab) for day, lab in entries if day != args.date]
            if args.check or not today or entries[-1][0] != args.date or current_index != index_text(preceding):
                raise DailyError("El índice no coincide con los laboratorios; revisa los cambios manuales")
            validate_lab(today)
            fd, filename = tempfile.mkstemp(prefix=".index-", dir=LABS)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
                out.write(rendered)
            Path(filename).replace(INDEX)
        if args.check:
            for _, lab in entries:
                validate_lab(lab)
            print(f"Índice válido | Entregas verificadas: {len(entries)}")
            return
        if not today:
            if entries and args.date <= entries[-1][0]:
                raise DailyError("La fecha debe ser posterior a la última entrega")
            if git:
                assert_scoped(git.staged(), set())
            candidate = choose(entries)
            if not candidate:
                print("Cola agotada: ninguna entrega ni commit generado")
                return
            today = publish_files(candidate, args.date, entries)
        files = [INDEX, *validate_lab(today)]
        staged = git.stage(files) if git else set()
        print(f"{args.date} | {THEMES[today.theme]} | {today.title}")
        print(f"Entrega: {today.path.relative_to(ROOT).as_posix()}/README.md")
        print(f"Validación correcta | Commit propuesto: {today.commit}")
        if git and staged and commit:
            git.run("commit", "-m", today.commit)
            print("Commit local creado")
        elif staged:
            print("Archivos preparados en Git para revisión")
        elif git:
            print("Sin cambios nuevos en el índice de Git")
        else:
            print("Archivos listos para revisión local")
        if git and args.push:
            git.push(today, files)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--check", action="store_true", help="Valida entregas e índice sin modificarlos")
    parser.add_argument("--no-stage", action="store_true", help="Prepara archivos sin tocar Git")
    parser.add_argument("--commit", action="store_true", help="Crea el commit local tras validar")
    parser.add_argument("--push", action="store_true", help="Cierra el commit y publica sólo esa entrega")
    parser.add_argument("--git", help="Ruta alternativa al ejecutable de Git")
    args = parser.parse_args()
    if (args.check or args.no_stage) and (args.commit or args.push):
        parser.error("--check y --no-stage son incompatibles con --commit y --push")
    try:
        execute(args)
    except (DailyError, OSError, UnicodeError, subprocess.TimeoutExpired) as exc:
        detail = str(exc) if isinstance(exc, DailyError) else type(exc).__name__
        print(f"Error: {detail}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
