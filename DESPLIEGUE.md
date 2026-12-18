# Despliegue de Yakuwise

```
app.tudominio.com  → Cloudflare Pages (frontend Angular)
api.tudominio.com  → Cloudflare Tunnel → AWS Lightsail (Django + PostgreSQL en Docker)
correos            → Amazon SES (SMTP)
fotos              → volumen del servidor, o S3/R2 si se configura un bucket
```

Reemplaza `tudominio.com` por tu dominio en todos los pasos.

## 0. Antes de empezar

- [ ] **Subir las migraciones a git.** Hoy `apps/*/migrations` está en `.gitignore`,
      así que el servidor no las recibe. Quita esa línea del `.gitignore` y
      commitea las migraciones de `security`, `project` y `monitoring`.
      Sin esto, `migrate` no crea las tablas.
- [ ] Cambiar `apiUrl` en `Frontend_Yakuwise/src/environments/environment.ts`
      por `https://api.tudominio.com` y subirlo.
- [ ] Fusionar la rama `deploy` en `main` (frontend y backend).

## 1. Correo con Amazon SES

1. En la consola de AWS abre **SES** en la región que usarás (p. ej. `us-east-1`).
2. *Identities → Create identity → Domain* con `tudominio.com`. SES te da
   registros CNAME (DKIM): agrégalos en Cloudflare, en **DNS**, con la nube
   **gris** (solo DNS). En unos minutos el dominio queda verificado.
3. *SMTP settings → Create SMTP credentials*. Guarda el usuario y la contraseña:
   van a `EMAIL_HOST_USER` y `EMAIL_HOST_PASSWORD`.
4. *Account dashboard → Request production access*. Mientras no lo aprueben
   (1 o 2 días), SES solo envía a correos verificados.

## 2. Servidor en AWS Lightsail

1. **Lightsail → Create instance**: Linux, *OS only* → **Ubuntu 24.04**,
   plan de **2 GB** de RAM (1 GB alcanza, pero queda justo con Postgres).
2. En *Networking* no hace falta abrir puertos: el túnel sale desde el servidor.
   Puedes dejar solo SSH (22).
3. En *Snapshots*, activa las **snapshots automáticas** diarias.
4. Conéctate por SSH (botón *Connect* del navegador o tu llave) e instala Docker:

   ```bash
   curl -fsSL https://get.docker.com | sudo sh
   sudo usermod -aG docker $USER   # luego sal y vuelve a entrar
   ```

5. Clona el backend:

   ```bash
   git clone <URL del repo del backend> yakuwise_backend
   cd yakuwise_backend
   git checkout main
   ```

## 3. Cloudflare Tunnel

1. En Cloudflare: **Zero Trust → Networks → Tunnels → Create a tunnel**,
   tipo *Cloudflared*, nombre `yakuwise`.
2. En el paso de instalación elige **Docker** y copia solo el **token**
   (el texto largo después de `--token`). Va a `TUNNEL_TOKEN` en el `.env`.
3. En *Public hostnames* agrega:
   - Subdominio `api`, dominio `tudominio.com`
   - Servicio **HTTP** → `web:8000`
4. En el panel del dominio: **SSL/TLS → Edge Certificates → Always Use HTTPS** activado.

## 4. Configurar y levantar

```bash
cp .env.produccion.example .env
nano .env        # completa SECRET_KEY, DB_PASSWORD, SES, TUNNEL_TOKEN y dominios
docker compose up -d --build
docker compose logs -f web    # debe mostrar las migraciones y "Booting worker"
```

Datos iniciales (solo la primera vez, en este orden). Los archivos de clientes,
proyectos y plantas son datos de ejemplo: revisa si los quieres en producción.

```bash
for f in rol tipo_documento modulo menus rolemenus cliente contacto proyecto \
         tipos_planta planta unidades_medida tipos_parametro etapa \
         punto_muestreo parametros normas limite_parametro tipos_actividad; do
  docker compose exec web python manage.py loaddata fixtures/$f.json
done
docker compose exec web python manage.py createsuperuser
```

Prueba: `https://api.tudominio.com/admin/` debe abrir el admin con estilos.

## 5. Frontend en Cloudflare Pages

1. **Workers & Pages → Create → Pages → Connect to Git** y elige el repo del frontend.
2. Configuración del build:
   - Framework preset: *None*
   - Build command: `npm run build`
   - Build output directory: `dist/frontendYakuwise/browser`
   - Rama de producción: `main`
3. **Custom domains** → `app.tudominio.com`. Cloudflare crea el DNS solo.
4. Las rutas de Angular (recargar en `/monitoreo`, etc.) funcionan solas:
   sin `404.html`, Pages devuelve `index.html`.

Cada push a `main` vuelve a publicar el frontend.

## 6. Actualizar el backend

```bash
cd yakuwise_backend
git pull
docker compose up -d --build    # aplica migraciones nuevas al arrancar
```

## 7. Respaldos de la base

Además de las snapshots de Lightsail, un volcado diario de PostgreSQL:

```bash
mkdir -p ~/respaldos
crontab -e
# agrega esta línea (todos los días a las 3:00, guarda 14 días):
0 3 * * * cd ~/yakuwise_backend && docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > ~/respaldos/yakuwise_$(date +\%F).sql.gz && find ~/respaldos -mtime +14 -delete
```

Restaurar un respaldo:

```bash
gunzip -c ~/respaldos/yakuwise_AAAA-MM-DD.sql.gz | docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'
```

## 8. Fotos en S3 o R2 (opcional)

Por defecto las fotos quedan en el volumen `media` del servidor (entran en las
snapshots). Para llevarlas a un bucket privado, completa en el `.env`:

- **S3:** `AWS_STORAGE_BUCKET_NAME`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`,
  `AWS_S3_REGION_NAME`. El usuario IAM necesita permisos de lectura, escritura
  y borrado sobre ese bucket.
- **R2:** lo mismo con las claves del token de R2, más
  `AWS_S3_ENDPOINT_URL=https://<ID_DE_CUENTA>.r2.cloudflarestorage.com` y
  `AWS_S3_REGION_NAME=auto`.

El bucket debe ser **privado**: las fotos se siguen viendo solo con los
enlaces firmados de la API. Si ya había fotos en el volumen, cópialas al
bucket antes de cambiar.

## 9. Lista de verificación

- [ ] Login, bloqueo al 3.er intento y restablecer contraseña (llega el correo)
- [ ] Subir una foto de actividad y verla
- [ ] Gráficos de tendencia y exportar a Excel
- [ ] Avisos de anormalidades por correo con enlace a `app.tudominio.com`
- [ ] Recargar el navegador en una ruta interna del frontend
