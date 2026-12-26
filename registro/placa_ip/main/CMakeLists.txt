idf_component_register(SRCS "ip_lab.c" "../../placa_nas/main/main.c"
                       INCLUDE_DIRS "."
                       REQUIRES registro esp_netif lwip esp_driver_uart esp_hw_support)
target_compile_definitions(${COMPONENT_LIB} PRIVATE PLACA_IP=1)
