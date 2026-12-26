# Solo el adaptador se incluye en el firmware. Las pruebas usan MSVC.
idf_component_register(SRCS "nas_auth.c"
                       INCLUDE_DIRS "."
                       REQUIRES autenticacion)
