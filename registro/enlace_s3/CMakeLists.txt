# Solo comprueba que el modulo compila y enlaza para la placa. No grabar.
cmake_minimum_required(VERSION 3.16)
get_filename_component(SOFTMODEM_DIR "${CMAKE_CURRENT_LIST_DIR}/../.." ABSOLUTE)
set(EXTRA_COMPONENT_DIRS "${SOFTMODEM_DIR}/autenticacion" "${SOFTMODEM_DIR}/nas" "${SOFTMODEM_DIR}/registro")
set(COMPONENTS main)
set(SDKCONFIG "${CMAKE_BINARY_DIR}/sdkconfig")
include("$ENV{IDF_PATH}/tools/cmake/project.cmake")
project(registro_enlace)
