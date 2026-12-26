"""Assemble an isolated ESP-IDF application without changing either upstream tree."""
from pathlib import Path
import shutil
import sys

here=Path(__file__).resolve().parent
core=Path(sys.argv[1]).resolve()/"firmware"
out=Path(sys.argv[2]).resolve()
radio=here.parent
base=radio.parents[1]/"NoModem"
overlay=radio/"placa_sss_latencia"/"overlay"
if out.exists() and any(out.iterdir()) and not (out/".mcrx").exists():
    raise SystemExit("Choose a separate empty build directory")
out.mkdir(parents=True,exist_ok=True)
(out/".mcrx").touch()
main=out/"main"
main.mkdir(exist_ok=True)
for folder in ("components/esp_sdr","components/lte_phy","components/sdr_os","third_party/esp-sdr","third_party/esp-dsp","third_party/srsran"):
    for src in (base,overlay):
        if (src/folder).exists():
            shutil.copytree(src/folder,out/folder,dirs_exist_ok=True)
for file in ("pss.c","sss.c","cell_search.h","confirmation.h"):
    shutil.copy2(overlay/"apps/cell_scan/main"/file,main/file)
scan=(overlay/"apps/cell_scan/main/app_main.c").read_text()
cut=scan.index("/* Validate the UART command")
# Forward hardware failures to the calling plugin. No acquisition is still a completed scan.
rx=scan[:cut].rstrip()
assert rx.endswith("}") and rx.count('static void receive(')==1
rx=rx.replace('static void receive(', 'static int receive(').replace('rc); return; }','rc); return rc; }')
(main/"rx_scan.inc").write_text(rx[:-1]+'    return s.errors ? s.last_error : 0;\n}\n')
shutil.copy2(here/"bridge.c",main)
shutil.copy2(core/"main/idf_component.yml",main)
shutil.copy2(core/"dependencies.lock",out)
shutil.copy2(base/"apps/cell_scan/no_tx.cmake",out)
# Start the optional provider once, keeping the core's only serial reader.
source=(core/"main/main.c").read_text()
mark="void app_main(void) {"
assert source.count(mark)==1
(main/"main.c").write_text(source.replace(mark,"void microcore_rx_init(void);\n"+mark+"\n    microcore_rx_init();"))
(main/"CMakeLists.txt").write_text('''idf_component_register(SRCS "main.c" "bridge.c" "pss.c" "sss.c" INCLUDE_DIRS "."
    REQUIRES esp_sdr sdr_os lte_phy elf_loader mbedtls esp_timer esp_driver_uart esp_system esp_hw_support)
set_source_files_properties(pss.c sss.c PROPERTIES COMPILE_OPTIONS "-O2;-ffast-math")
''')
(out/"CMakeLists.txt").write_text('''cmake_minimum_required(VERSION 3.22)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
idf_build_set_property(MINIMAL_BUILD ON)
project(microcore_rx)
add_custom_command(TARGET microcore_rx.elf POST_BUILD COMMAND ${CMAKE_COMMAND}
 -DNM=${CMAKE_NM} -DELF=$<TARGET_FILE:microcore_rx.elf> -P ${CMAKE_CURRENT_LIST_DIR}/no_tx.cmake)
''')
config=(overlay/"components/lte_netif/sdkconfig.lte").read_text()
config=config.replace("CONFIG_ESPTOOLPY_FLASHMODE_QIO=y","CONFIG_ESPTOOLPY_FLASHMODE_QIO=n")
config+="\n"+(core/"sdkconfig.defaults").read_text()+"\nCONFIG_ESP_PHY_CALIBRATION_AND_DATA_STORAGE=n\nCONFIG_LTE_PHY_ANY_CELL=y\n"
(out/"sdkconfig.defaults").write_text(config)
