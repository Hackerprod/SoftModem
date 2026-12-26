from pathlib import Path
import os
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "main" / "app_main.c"
FRAME_CYCLES = 2_400_000


def extract_clock_fit(source: str) -> str:
    marker = "static bool clock_fit("
    start = source.find(marker)
    if start < 0:
        raise RuntimeError("clock_fit definition not found")
    brace = source.find("{", start)
    depth = 0
    for pos in range(brace, len(source)):
        if source[pos] == "{":
            depth += 1
        elif source[pos] == "}":
            depth -= 1
            if depth == 0:
                return source[start:pos + 1]
    raise RuntimeError("unterminated clock_fit definition")


HARNESS = r'''
#include <stdbool.h>
#include <stdint.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
enum { phases = 6, max_rounds = 16, frame_cycles = 2400000 };
struct group { int pci; };
struct anchor { int pci; uint64_t origin; };
static struct anchor anchor_pool[phases * max_rounds];
static int anchor_used;
__CLOCK_FIT__
static void reset(void) { anchor_used = 0; }
static void add(int pci, uint64_t t) { anchor_pool[anchor_used++] = (struct anchor){pci, t}; }
static uint64_t stamp(int periods, double ppm) {
    return (uint64_t)llround((double)periods * frame_cycles * (1.0 + ppm / 1e6));
}
static void require_fit(const char *name, double expected, const int *periods, int n) {
    reset();
    for (int i = 0; i < n; ++i) add(42, stamp(periods[i], expected));
    /* Interleaved unrelated cell anchors must not affect the requested PCI. */
    for (int i = 0; i < 5; ++i) add(7, stamp(i * 3, -120.0));
    float ppm = 9999.0f, uncertainty = 9999.0f; int used = 0, reason = 0;
    struct group g = {.pci = 42};
    if (!clock_fit(&g, &ppm, &uncertainty, &used, &reason) || used != n || fabs(ppm - expected) > 0.8) {
        fprintf(stderr, "FAIL %s: ok/ppm/uncertainty/used = %d/%.3f/%.3f/%d\n",
                name, clock_fit(&g, &ppm, &uncertainty, &used, &reason), ppm, uncertainty, used);
        exit(1);
    }
}
int main(void) {
    const int uneven[] = {0, 2, 5, 9, 12};
    require_fit("positive 10 ppm uneven", 10.0, uneven, 5);
    require_fit("negative 10 ppm uneven", -10.0, uneven, 5);
    require_fit("zero drift", 0.0, uneven, 5);
    reset(); add(42, 0); add(42, stamp(3, 10));
    { float p = 0, u = 0; int used = 0, reason = 0; struct group g = {.pci = 42};
      if (clock_fit(&g, &p, &u, &used, &reason) || used != 2) { fprintf(stderr, "FAIL insufficient anchors\n"); return 1; } }
    reset();
    add(42, stamp(0, 10)); add(42, stamp(2, 10)); add(42, stamp(5, 10));
    add(42, stamp(9, 10));
    { float base = 0, u = 0; int used = 0, reason = 0; struct group g = {.pci = 42};
      if (!clock_fit(&g, &base, &u, &used, &reason) || used != 4) { fprintf(stderr, "FAIL baseline before holdout\n"); return 1; }
      add(42, stamp(12, 10) + 400);
      float p = 0;
      if (!clock_fit(&g, &p, &u, &used, &reason) || used != 5 || fabs(p - base) > 1e-6) {
          fprintf(stderr, "FAIL accepted holdout affected training ppm: base %.6f final %.6f\n", base, p); return 1;
      }
    }
    reset();
    add(42, stamp(0, 10)); add(42, stamp(2, 10)); add(42, stamp(5, 10));
    add(42, stamp(9, 10)); add(42, stamp(12, 10) + 1000);
    { float p = 0, u = 0; int used = 0, reason = 0; struct group g = {.pci = 42};
      if (clock_fit(&g, &p, &u, &used, &reason)) { fprintf(stderr, "FAIL mildly inconsistent final anchor accepted (ppm %.3f spread %.3f)\n", p, u); return 1; } }
    reset();
    add(42, stamp(0, 10)); add(42, stamp(2, 10)); add(42, stamp(5, 10));
    add(42, stamp(9, 10)); add(42, stamp(12, 3000));
    { float p = 0, u = 0; int used = 0, reason = 0; struct group g = {.pci = 42};
      if (clock_fit(&g, &p, &u, &used, &reason)) { fprintf(stderr, "FAIL inconsistent final anchor accepted (ppm %.3f spread %.3f)\n", p, u); return 1; } }
    puts("PASS host clock_fit regression");
    return 0;
}
'''


def compile_and_run(c_file: Path, out_file: Path) -> None:
    gcc = shutil.which("gcc")
    if gcc:
        subprocess.run([gcc, "-std=c11", "-O2", str(c_file), "-lm", "-o", str(out_file)], check=True)
        subprocess.run([str(out_file)], check=True)
        return

    vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
    if not vswhere.exists():
        raise RuntimeError("gcc and Visual Studio vswhere.exe were not found")
    install = subprocess.check_output([str(vswhere), "-latest", "-products", "*", "-property", "installationPath"], text=True).strip()
    if not install:
        raise RuntimeError("vswhere did not locate a Visual Studio installation")
    vcvars = Path(install) / "VC" / "Auxiliary" / "Build" / "vcvars64.bat"
    if not vcvars.exists():
        raise RuntimeError(f"vcvars64.bat not found: {vcvars}")
    batch = c_file.with_suffix(".cmd")
    batch.write_text(f'@call "{vcvars}" >nul\n@if errorlevel 1 exit /b %errorlevel%\n@cl /nologo /std:c11 /O2 "{c_file}" /Fe:"{out_file}"\n@exit /b %errorlevel%\n', encoding="ascii")
    subprocess.run(["cmd.exe", "/d", "/c", str(batch)], check=True)
    subprocess.run([str(out_file)], check=True)


def main() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    c_text = HARNESS.replace("__CLOCK_FIT__", extract_clock_fit(source))
    with tempfile.TemporaryDirectory(prefix="clock-fit-host-") as temp:
        c_file = Path(temp) / "clock_fit_host.c"
        out_file = Path(temp) / "clock_fit_host.exe"
        c_file.write_text(c_text, encoding="ascii")
        compile_and_run(c_file, out_file)


if __name__ == "__main__":
    main()
