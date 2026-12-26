cmake_minimum_required(VERSION 3.16)

# Resolver ambos componentes desde el proyecto de enlace.
get_filename_component(SOFTMODEM_DIR "${CMAKE_CURRENT_LIST_DIR}/../.." ABSOLUTE)
set(EXTRA_COMPONENT_DIRS "${SOFTMODEM_DIR}/autenticacion" "${SOFTMODEM_DIR}/nas")
set(COMPONENTS main)
set(SDKCONFIG "${CMAKE_BINARY_DIR}/sdkconfig")
include("$ENV{IDF_PATH}/tools/cmake/project.cmake")
project(nas_enlace)
