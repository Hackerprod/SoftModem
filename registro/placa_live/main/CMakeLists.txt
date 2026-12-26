idf_component_register(SRCS "main.c"
                       INCLUDE_DIRS "."
                       REQUIRES registro esp_netif lwip esp_driver_uart esp_hw_support)
