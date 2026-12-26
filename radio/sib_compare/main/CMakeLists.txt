# RX only. Include the PHY worker declaration without the lab shell.
idf_component_register(SRCS "app_main.c" "pss.c" "sss.c" "sib1.c"
                       INCLUDE_DIRS "."
                       REQUIRES esp_sdr sdr_os lte_phy)
target_include_directories(${COMPONENT_LIB} PRIVATE ${CMAKE_CURRENT_LIST_DIR}/../../../components/lte_phy)
set_source_files_properties(pss.c sss.c PROPERTIES COMPILE_OPTIONS "-O2;-ffast-math")
