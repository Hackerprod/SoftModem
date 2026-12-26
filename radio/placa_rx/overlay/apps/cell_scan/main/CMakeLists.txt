# Link only the float FFT used by public synchronization.
set(dsp "${CMAKE_CURRENT_LIST_DIR}/../../../third_party/esp-dsp/modules")
set(fft "${dsp}/fft/float/dsps_fft4r_fc32_aes3_.S")
idf_component_register(SRCS "app_main.c" "pss.c" "sss.c" "synth.c"
                       "../../../components/lte_phy/dft_pruned.c" ${fft}
                       INCLUDE_DIRS "."
                       PRIV_INCLUDE_DIRS "${dsp}/fft/include" "${dsp}/common/include"
                       REQUIRES esp_sdr sdr_os)
set_source_files_properties(pss.c sss.c synth.c PROPERTIES COMPILE_OPTIONS "-O2;-ffast-math")
set_source_files_properties(${fft} PROPERTIES COMPILE_DEFINITIONS "CONFIG_DSP_OPTIMIZED=1")
set_source_files_properties("../../../components/lte_phy/dft_pruned.c" PROPERTIES COMPILE_DEFINITIONS "_GNU_SOURCE" COMPILE_OPTIONS "-O3;-fno-strict-aliasing")
