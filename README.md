# Pon Otra by Mundi

App web que hace de DJ con videos de YouTube. Pides música por texto, voz o botones; la app la pone en la fila sin cortar la que suena y la mezcla con la siguiente. Funciona en el celular y en la computadora.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `index.html` | La app completa: aspecto, pantalla y código. Arriba trae la versión, el historial y lo pendiente de probar |
| `manifest.webmanifest` | Datos para instalarla como app en el celular: nombre, colores e íconos |
| `icons/` | El ícono «Otra» en PNG: 192, 512 y uno de 432 que Android puede recortar. `entrada-768.png` es la imagen «Pon Otra by Mundi» que Android muestra al abrir la app: por ser más grande, Chrome la elige para esa pantalla y deja la de 432 para el ícono |
| `pruebas.py` | Pruebas automáticas con un YouTube simulado. No se publican en la web |
| `netlify.toml` | Publicación en Netlify |

## Clave de Google

La búsqueda en YouTube usa una clave propia, que se escribe en Ajustes y se queda en el navegador. Nunca se guarda en este repositorio.

## Probar

Necesita Python con `playwright` y Chrome o Chromium:

```
python3 pruebas.py index.html
```

## Actualizar

Los cambios se hacen y se prueban primero en Claude. Luego se suben los archivos que cambiaron a `main` y Netlify publica solo.
