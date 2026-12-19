cp -R entrega entrega-original
find entrega -type f -name '.DS_Store' -delete
find entrega -type f -name '._*' -delete
find entrega -type d -empty -delete
