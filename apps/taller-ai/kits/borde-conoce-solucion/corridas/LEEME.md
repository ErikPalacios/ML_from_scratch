# Corridas en la Jetson del dueño

Aquí va `jetson.log` cuando el dueño corra la hoja de la fase B1 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase B1: lo que quedó»). Una sección por comando, con la salida pegada tal cual:

```
### j2 release
(la salida de head -1 /etc/nv_tegra_release)

### m3 grabar
…
```

Secciones que lee `contenido.py`:

- En la Mac: `m3 descarga` (ls -l del zip), `m3 revisar` (`grabar-sd.sh` sin disco: CRC, tamaño, sha256 y discos), `m3 grabar` (la salida de `grabar-sd.sh … diskN`), `m4 puertos` (ls /dev/cu.usbmodem*), `m5 copiar` (el scp), `m5 probar` (`probar-ssh.sh`), `m9 verificar`.
- En la Mac, contra la Jetson antes de grabar: `j2 release` (por SSH a la imagen del JetBot, si arranca).
- En la consola serie: `s4 primera` (lo que se ve al conectar, hasta la configuración inicial) y `s4 ip` (la IP de eth0 y `nv_tegra_release`).
- En la Jetson, por SSH: `j5 usuario` (`usuario.sh`), `j6 antes` (`leer-jetson.py --salida ~/dojo/antes-crudo.txt`), `j6 default` (`systemctl set-default multi-user.target`), `j6 leer` (`leer-jetson.py`), `j7 nvpmodel` (`nvpmodel -q`), `j7 tegrastats` (`tegrastats --interval 1000` unos 5 s), `j7 carga` (`carga.py 5`).

La que falte se queda como «Salida pendiente» en la página.

Las capturas mismas se guardan junto: `a-mano.json`, `antes-crudo.txt`, `jetson-crudo.txt`, `carga-crudo.txt` y `mac-ssh.txt`.

Después:

1. `python3 contenido.py <carpeta de probar.sh>`.
2. Revisar que los textos con supuestos sigan siendo ciertos con la Jetson de verdad: el mapa, los precálculos «sd», «memoria» y «fuente», los tiempos de `CLAUDE.md` y el repaso.
3. Revisar `caso.env`: `MEM_DISPONIBLE_MIN_MB`, `DISCO_LIBRE_MIN_GB`, `VOLTAJE_MIN_MV` y `TEMP_OJO` son supuestos; `SHA256_IMAGEN` se llena con la huella de la descarga real.
