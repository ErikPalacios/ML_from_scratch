/* Una libcudart.so.10.2 de MENTIRA para la Jetson falsa de la solución (no viaja en el zip). La «memoria de la GPU» es la de la
   CPU (malloc/memcpy): así arranque.py y motor.py de la estación 2 corren en un contenedor de la Mac sin tocar una GPU. Nada de lo
   que sale de aquí es una medición. Los nombres y firmas son los del runtime de CUDA 10.2 que usan arranque.py y motor.py. */
#include <stdlib.h>
#include <string.h>

int cudaGetDeviceCount(int *n) { *n = 1; return 0; }
int cudaMalloc(void **p, size_t n) { *p = malloc(n ? n : 1); return *p ? 0 : 2; }
int cudaFree(void *p) { free(p); return 0; }
int cudaMemcpy(void *dst, const void *src, size_t n, int tipo) { (void)tipo; memcpy(dst, src, n); return 0; }
/* cudaDevAttrComputeCapabilityMajor = 75, Minor = 76: «0.0» a propósito, para que nadie la confunda con la Nano (5.3). */
int cudaDeviceGetAttribute(int *v, int attr, int dev) { (void)attr; (void)dev; *v = 0; return 0; }
const char *cudaGetErrorString(int e) { return e ? "error de la cudart FALSA" : "no error (cudart FALSA)"; }
int cudaRuntimeGetVersion(int *v) { *v = 10020; return 0; }
