# Acomoda lo que llegó en recibido/ como lo espera Alba. Córrelo parado en la carpeta de datos.
# No edites este archivo: cópialo a solucion/ordenar.sh y arréglalo ahí.
cp recibido respaldo
mkdir publicacion/videos
mkdir publicacion/fotos
mv recibido/*.mp4 publicacion/videos
mv recibido/foto portada.jpg publicacion/fotos
mv recibido/miniatura.jpg publicacion/fotos
mv recibido/meta.json publicacion
rm recibido/borradores
rm recibido/.DS_Store
rmdir recibido
