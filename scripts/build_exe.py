"""Build the Windows executable package (specs/005-install-packaging, R8 and R11).

Usage:  uv run python scripts/build_exe.py [--output dist]

1. Tag x version: a release package only from a clean tree on the tag vX.Y.Z equal to
   spdf.__version__; otherwise the name gets "-dev" and a warning ("pacote de teste").
2. A new environment, build/exe-env, made only from uv.lock (uv sync --locked, not editable,
   extras windows-ocr and gui, group build).
3. cx_Freeze with packaging/windows/freeze.py.
4. edition.json next to spdf/shared in the frozen lib: {"name": "executável",
   "engines": ["windows"]}.
5. licenses.py --check --bundle in the package environment: LICENCAS.txt and licencas/.
6. Quick test of what was built: spdf.exe --version, ocr, find -w 2 on a generated folder,
   nothing left in a private Temp; spdf-gui.exe opens hidden and writes its times (013 R15).
7. The package folder, the .zip and the .sha256 ("<sha256>  <zip name>").

Prints the .zip path, its size and its SHA-256. Any failing step: exit code 1 and no .zip.
Runs in the development environment (the quick test builds its PDFs with tests/pdf_factory).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = ROOT / "packaging" / "windows"
EXE_ENV = ROOT / "build" / "exe-env"
STAGING = ROOT / "build" / "package"
EDITION = {"name": "executável", "engines": ["windows"]}
# Parts of Pillow the window never uses (it only writes JPEG): 10 MB. cx_Freeze copies the whole
# library even with them in "excludes"; without the file, Pillow only turns the feature off.
UNUSED = ("lib/PIL/_avif.*.pyd", "lib/PIL/_imagingft.*.pyd")
SCRIPTS = ("instalar.cmd", "remover.cmd", "spdf-path.ps1")


class BuildError(Exception):
    """A step failed; the message says which and why."""


def step(number: int, text: str) -> None:
    print(f"[{number}/7] {text}", flush=True)


def run(command: list[str], *, env: dict[str, str] | None = None, cwd: Path = ROOT,
        timeout: int = 1800) -> subprocess.CompletedProcess:
    proc = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)
    if proc.returncode != 0:
        output = (proc.stdout + proc.stderr).strip()[-3000:]
        raise BuildError(f"{Path(command[0]).name} {' '.join(command[1:3])} falhou "
                         f"(código {proc.returncode}):\n{output}")
    return proc


def project_version() -> str:
    text = (ROOT / "src" / "spdf" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not match:
        raise BuildError("__version__ não encontrado em src/spdf/__init__.py.")
    return match.group(1)


def release_check(version: str) -> tuple[bool, str]:
    """(is a release, reason when not): clean tree on the tag v<version>."""
    git = shutil.which("git")
    if git is None:
        return False, "git não encontrado"
    status = subprocess.run([git, "status", "--porcelain"], cwd=ROOT, capture_output=True,
                            text=True)
    if status.returncode != 0:
        return False, "fora de um repositório git"
    if status.stdout.strip():
        return False, "há mudanças não salvas em commit"
    tags = subprocess.run([git, "tag", "--points-at", "HEAD"], cwd=ROOT, capture_output=True,
                          text=True).stdout.split()
    if f"v{version}" not in tags:
        return False, f"o commit atual não tem a tag v{version}"
    return True, ""


def package_name(version: str, release: bool) -> str:
    return f"spdf-{version}{'' if release else '-dev'}-windows-x64"


def uv_env() -> dict[str, str]:
    env = dict(os.environ, UV_PROJECT_ENVIRONMENT=str(EXE_ENV))
    env.pop("VIRTUAL_ENV", None)  # uv run sets it to .venv; the package has its own environment
    return env


def make_environment() -> Path:
    uv = shutil.which("uv")
    if uv is None:
        raise BuildError("uv não encontrado (veja CONTRIBUTING.md).")
    shutil.rmtree(EXE_ENV, ignore_errors=True)
    # --reinstall-package: uv would otherwise reuse a cached build of spdf with the same version.
    run([uv, "sync", "--locked", "--no-default-groups", "--no-editable", "--extra", "windows-ocr",
         "--extra", "gui", "--group", "build", "--reinstall-package", "spdf"], env=uv_env())
    python = EXE_ENV / "Scripts" / "python.exe"
    if not python.exists():
        raise BuildError(f"ambiente sem Python: {python}")
    return python


def freeze(python: Path, program: Path) -> None:
    run([str(python), str(WINDOWS / "freeze.py"), "build_exe", "--build-exe", str(program),
         "--silent"], env=uv_env())
    for name in ("spdf.exe", "spdf-gui.exe", "lib/spdf/gui/web/index.html"):
        if not (program / name).exists():
            raise BuildError(f"o cx_Freeze não gerou: {name}.")
    for pattern in UNUSED:
        for path in program.glob(pattern):
            path.unlink()


def write_edition(program: Path) -> Path:
    shared = program / "lib" / "spdf" / "shared"
    if not (shared / "__init__.pyc").exists() and not (shared / "__init__.py").exists():
        raise BuildError(f"pacote spdf.shared não encontrado em {shared}.")
    path = shared / "edition.json"
    path.write_text(json.dumps(EDITION, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def write_licenses(python: Path, folder: Path) -> None:
    proc = run([str(python), str(ROOT / "scripts" / "licenses.py"), "--check", "--bundle",
                "--output", str(folder / "LICENCAS.txt"), "--texts", str(folder / "licencas")],
               env=dict(uv_env(), PYTHONIOENCODING="utf-8"))
    print("      " + proc.stdout.strip().replace("\n", "\n      "))


def quick_test(program: Path, scratch: Path) -> None:
    """--version, ocr and find -w 2 on the built spdf.exe, with a private, empty Temp."""
    sys.path.insert(0, str(ROOT))
    from tests.pdf_factory import filler, make_tree, maria

    exe = program / "spdf.exe"
    temp = scratch / "temp"
    temp.mkdir()
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), PYTHONIOENCODING="utf-8",
               COLUMNS="200")
    for name in ("SPDF_CONFIG_DIR", "SPDF_CACHE_DIR", "SPDF_EDITION_FILE"):
        env.pop(name, None)
    env["SPDF_CONFIG_DIR"] = str(scratch / "config")
    env["SPDF_CACHE_DIR"] = str(scratch / "cache")
    env["SPDF_GUI_DIR"] = str(scratch / "janela")  # 014: the terminal converts its old history

    def spdf(*args: str) -> str:
        proc = subprocess.run([str(exe), *args], env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=300)
        if proc.returncode != 0:
            raise BuildError(f"spdf {' '.join(args)}: código {proc.returncode}\n"
                             f"{(proc.stdout + proc.stderr)[-2000:]}")
        return proc.stdout

    version = spdf("--version").strip()
    if not version.endswith("(executável)"):
        raise BuildError(f"--version sem a edição: {version!r}")
    status = spdf("ocr")
    if "windows" not in status:
        raise BuildError(f"spdf ocr não lista o motor windows:\n{status}")
    sample = scratch / "exemplo"
    make_tree(sample, {"2025/03/folha.pdf": ([maria(1), filler(2), maria(3)], [1, 3]),
                       "2025/04/ponto.pdf": ([filler(1)], [])})
    csv = scratch / "lista.csv"
    spdf("find", "-t", "MARIA JOSÉ", "-i", str(sample), "-w", "2", "--csv", str(csv), "-q")
    if csv.read_text(encoding="utf-8-sig").count("folha.pdf") != 2:
        raise BuildError("find -w 2 não achou as 2 páginas do exemplo.")
    left = sorted(p.name for p in temp.iterdir())
    if left:
        raise BuildError(f"o spdf.exe deixou arquivos no Temp: {left}")
    print(f"      {version}; ocr ok; find -w 2 ok; Temp vazio")
    times = window_times(program, scratch, env)
    print("      spdf-gui.exe abriu; tela pronta em "
          f"{times['screen_ready']:.2f} s, busca carregada em {times['search_loaded']:.2f} s")


def window_times(program: Path, scratch: Path, env: dict[str, str]) -> dict[str, float]:
    """Open spdf-gui.exe hidden (SPDF_GUI_SMOKE) and read the times it writes."""
    target = scratch / "tempos.json"
    env = dict(env, SPDF_GUI_SMOKE=str(target), SPDF_GUI_DIR=str(scratch / "janela"))
    proc = subprocess.run([str(program / "spdf-gui.exe")], env=env, timeout=120)
    if proc.returncode != 0 or not target.exists():
        raise BuildError(f"spdf-gui.exe não abriu (código {proc.returncode}).")
    times = json.loads(target.read_text(encoding="utf-8"))
    missing = [name for name, value in times.items() if value is None]
    if missing:
        raise BuildError(f"spdf-gui.exe abriu sem terminar de carregar: {missing}")
    return times


def assemble(folder: Path, version: str, zip_name: str) -> None:
    for name in SCRIPTS:  # cmd.exe and Windows PowerShell expect CRLF, whatever the checkout has
        data = (WINDOWS / name).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        (folder / name).write_bytes(data)
    guide = (WINDOWS / "LEIA-ME.txt").read_text(encoding="utf-8")
    guide = (guide.replace("spdf-<versão>-windows-x64.zip", zip_name)
                  .replace("spdf <versão> (executável)", f"spdf {version} (executável)"))
    (folder / "LEIA-ME.txt").write_text(guide, encoding="utf-8")


def make_zip(folder: Path, target: Path) -> str:
    """Zip folder (as the top folder of the archive) into target; returns the SHA-256."""
    partial = target.with_name(target.name + ".partial")
    with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(folder.rglob("*")):
            archive.write(path, path.relative_to(folder.parent).as_posix())
    digest = hashlib.sha256(partial.read_bytes()).hexdigest()
    partial.replace(target)
    return digest


def build(output: Path) -> Path:
    version = project_version()
    release, reason = release_check(version)
    name = package_name(version, release)
    if not release:
        print(f"⚠ Pacote de teste, não distribuir ({reason}): {name}.zip")

    step(2, "ambiente novo a partir do uv.lock (build/exe-env)")
    python = make_environment()

    folder = STAGING / name
    shutil.rmtree(STAGING, ignore_errors=True)
    folder.mkdir(parents=True)
    program = folder / "programa"
    step(3, "cx_Freeze")
    freeze(python, program)

    step(4, "edição (edition.json)")
    write_edition(program)

    step(5, "licenças (LICENCAS.txt e licencas/)")
    write_licenses(python, folder)

    step(6, "teste rápido do spdf.exe e do spdf-gui.exe")
    with tempfile.TemporaryDirectory(prefix="quick-test-", dir=ROOT / "build") as scratch:
        quick_test(program, Path(scratch))

    step(7, "pacote, .zip e .sha256")
    zip_name = f"{name}.zip"
    assemble(folder, version, zip_name)
    output.mkdir(parents=True, exist_ok=True)
    target = output / zip_name
    checksum = output / f"{zip_name}.sha256"
    target.unlink(missing_ok=True)
    checksum.unlink(missing_ok=True)
    digest = make_zip(folder, target)
    with checksum.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(f"{digest}  {zip_name}\n")

    size = target.stat().st_size / 1024 / 1024
    print(f"✔ {target}\n  {size:.1f} MB · SHA-256 {digest}")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=ROOT / "dist",
                        help="pasta do .zip e do .sha256 (padrão: dist)")
    args = parser.parse_args(argv)
    step(1, "versão e tag")
    try:
        build(args.output.resolve())
    except BuildError as exc:
        print(f"✖ {exc}")
        return 1
    except subprocess.TimeoutExpired as exc:
        print(f"✖ Tempo esgotado: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # ✔/✖ and accents also through a pipe
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
