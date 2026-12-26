# RX only. The LTE component owns the FFT and the public PBCH decoder.
idf_component_register(SRCS "app_main.c" "pss.c" "sss.c"
                       INCLUDE_DIRS "."
                       REQUIRES esp_sdr sdr_os lte_phy)
set_source_files_properties(pss.c sss.c PROPERTIES COMPILE_OPTIONS "-O2;-ffast-math")

