idf_component_register(
    SRCS "app_main.c" "config_client.c"
    INCLUDE_DIRS "."
    EMBED_FILES "reference.xml"
    REQUIRES esp_http_client esp-tls mbedtls esp_netif
)
