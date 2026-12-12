# Muestras (no son capturas de ninguna laptop)

Estos archivos los escribió el kit (`hacer_muestras.py` de la solución) para practicar: tienen la **forma exacta** de lo que deja `windows/leer-equipo.ps1` (sus secciones, CRLF de Windows, UTF-8, los formatos viejo y nuevo de la tabla de nvidia-smi, `[N/A]` y `[Not Supported]`, el error de `compute_cap` con un driver viejo), pero **sus números no se midieron en ninguna laptop**. Su cabecera lo dice: «MUESTRA del kit (no es una captura de tu equipo)», y la ficha que sale de ellas lleva `"muestra": true`.

| Muestra | Para practicar |
|---|---|
| `laboratorio-rtx2060.txt` | El caso: RTX 2060 de 6 GB, driver de fábrica (456.71, sin `compute_cap`), Windows 11 23H2, sin batería, 3 actualizaciones pendientes. La misma que trae `entrada/`. |
| `laboratorio-rtx2060-al-dia.txt` | La misma laptop con el driver 581.57 y Windows 11 25H2. |
| `envy-rtx2060-maxq-win10.txt` | Una Max-Q (65 W) con Windows 10 22H2 (sin mirrored) y poco disco. |
| `pavilion-gtx1660ti.txt` | Turing sin Tensor Cores, 8 GB de RAM, sin dato del cargador, Windows Update que no contestó. |
| `victus-gtx1650.txt` | 4 GB de VRAM: solo modelos chicos. |
| `victus15-rtx2050.txt` | Nombre de la serie 20, chip Ampere (cc 8.6), 4 GB. |
| `sin-driver.txt` | Sin driver de NVIDIA: no hay ficha. |

Los modelos de laptop (OMEN, ENVY, Pavilion, Victus) existen; las capturas no. Cuando corras el script en tu laptop, tu `equipo-crudo.txt` reemplaza a la muestra en `entrada/`.
