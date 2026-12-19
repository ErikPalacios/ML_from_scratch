# Acomoda lo que llegó en recibido/ como lo espera Alba. Córrelo parado en la carpeta de datos.
cp -R recibido respaldo
mkdir -p publicacion/videos
mkdir -p publicacion/fotos
mv recibido/*.mp4 publicacion/videos
mv "recibido/foto portada.jpg" publicacion/fotos
mv recibido/miniatura.jpg publicacion/fotos
mv recibido/meta.json publicacion
rm -r recibido/borradores
rm recibido/.DS_Store
rmdir recibido
