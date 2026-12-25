// El runtime pide la tabla de variables del depurador y la de variables con memoria. El editor gráfico las genera;
// el compilador de línea de comandos, no. Aquí van vacías: sin ellas no hay depurador, pero el programa corre igual.
#include "debug_table.hpp"

namespace strucpp { namespace debug {
const Entry nada[1] = {{nullptr, 0, 0}};
const Entry *const debug_arrays[1] = {nada};
const uint16_t debug_array_counts[1] = {0};
const uint8_t debug_array_count = 1;
const RetainVar retain_vars[1] = {{0, 0}};
const uint16_t retain_var_count = 0;
const uint32_t retain_layout_hash = 0;
} }
