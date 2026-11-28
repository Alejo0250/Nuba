# Preparar Nuba para Render y Neon

## Qué ya queda configurado

- Render ejecutará Django con Gunicorn y recopilará los archivos CSS e imágenes con WhiteNoise.
- Cuando exista `DATABASE_URL`, Django usará PostgreSQL (Neon). Sin esa variable, el entorno local seguirá usando `db.sqlite3`.
- Las migraciones de Django se ejecutarán durante la compilación de Render.
- `SECRET_KEY` se generará como variable privada de Render; no debe copiarse a archivos del repositorio.

## Conectar el proyecto local con Neon

1. En Neon, crea un proyecto y copia la cadena PostgreSQL desde **Connect**. Usa la conexión recomendada/pooled y conserva `sslmode=require`.
2. En la carpeta raíz de Nuba, copia `.env.example` como `.env`.
3. Pega la cadena en `DATABASE_URL` dentro de `.env`. No compartas ese archivo ni lo subas a Git; `.gitignore` ya lo excluye.
4. En la terminal, activa el entorno virtual e instala dependencias con `python -m pip install -r requirements.txt`.
5. Ejecuta `python manage.py migrate` para que Django cree sus tablas en Neon y luego `python manage.py runserver`.

No ejecutes el SQL manual de la tabla `USUARIOS` del texto pegado. Django ya incluye usuarios, validación de contraseñas y almacenamiento de hashes; las tablas se crean con migraciones. Podemos definir después un modelo de perfil para nombre, celular y preferencias, y otro de direcciones, relacionados con la cuenta Django.

## Pasos para publicar

1. Crea un proyecto en Neon y usa **Connect** para copiar la cadena PostgreSQL agrupada (host con `-pooler` y `sslmode=require`). No la pegues en el código ni en un archivo que se suba a Git.
2. Sube la carpeta de Nuba a un repositorio de GitHub. Incluye `render.yaml`, `requirements.txt` y `.python-version`.
3. En Render, crea un **Blueprint** y conecta ese repositorio y la rama que vayas a publicar.
4. Cuando Render pida `DATABASE_URL`, pega la cadena de conexión de Neon. Render generará `SECRET_KEY` automáticamente.
5. Espera a que termine el despliegue y abre la dirección `onrender.com` asignada al servicio.

## Datos del proyecto

Los platos siguen definidos en `comidas/views.py` dentro de `MENUS`; todavía no son registros editables en PostgreSQL. El pedido se guarda temporalmente en la sesión de Django. Al conectarlo, las tablas de sesiones de Django estarán en Neon, pero esto no convierte el pedido en un registro permanente ni crea un sistema de pago.

Los favoritos se guardan en el navegador. Para sincronizarlos entre dispositivos más adelante, hará falta una cuenta de usuario y almacenamiento en la base de datos.
