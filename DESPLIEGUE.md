# Despliegue de Yakuwise

```
yakuwise.mymotcap.app  → Cloudflare Workers (frontend Angular)
api-yakuwise.mymotcap.app  → Cloudflare Tunnel → AWS Lightsail (Django + PostgreSQL en Docker)
correos            → Amazon SES (SMTP)
fotos              → volumen del servidor, o S3/R2 si se configura un bucket
```

Todo el despliegue vive en la rama `deploy` de los forks personales
(`YesseniaEliH/yakuwise_backend` y `YesseniaEliH/Frontend_Yakuwise`), no en el
repositorio de la organización. Región de AWS: **us-east-2 (Ohio)**.

## 0. Cómo se actualiza la rama `deploy`

Los cambios se hacen en `develop`, pasan a `main` del fork y de ahí a `deploy`:

```bash
git switch deploy
git merge main
git push fork deploy
```

Las migraciones solo están en `deploy` (en `develop` siguen en `.gitignore`). Si un
modelo cambia, copia la migración nueva de `apps/*/migrations` y commitéala aquí.
**No ejecutes `makemigrations` en el servidor.**

## 1. Correo con Amazon SES

1. En la consola de AWS abre **SES** en **us-east-2 (Ohio)**.
2. *Identities → Create identity → Domain* con `mymotcap.app`. SES te da
   registros CNAME (DKIM): agrégalos en Cloudflare, en **DNS**, con la nube
   **gris** (solo DNS). En unos minutos el dominio queda verificado.
3. *SMTP settings → Create SMTP credentials*. Guarda el usuario y la contraseña:
   van a `EMAIL_HOST_USER` y `EMAIL_HOST_PASSWORD`.
4. *Account dashboard → Request production access*. Mientras no lo aprueben
   (primera respuesta en hasta 96 horas), SES solo envía a correos verificados.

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
   git clone -b deploy https://github.com/YesseniaEliH/yakuwise_backend.git
   cd yakuwise_backend
   ```

## 3. Cloudflare Tunnel

1. En Cloudflare: **Zero Trust → Networks → Tunnels → Create a tunnel**,
   tipo *Cloudflared*, nombre `yakuwise`.
2. En el paso de instalación elige **Docker** y copia solo el **token**
   (el texto largo después de `--token`). Va a `TUNNEL_TOKEN` en el `.env`.
3. En *Public hostnames* agrega:
   - Subdominio `api-yakuwise`, dominio `mymotcap.app`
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
proyectos y plantas son los datos con los que sale el piloto.

```bash
docker compose exec web python manage.py loaddata \
  fixtures/rol.json fixtures/tipo_documento.json fixtures/modulo.json \
  fixtures/menus.json fixtures/rolemenus.json fixtures/cliente.json \
  fixtures/contacto.json fixtures/proyecto.json fixtures/tipos_planta.json \
  fixtures/planta.json fixtures/unidades_medida.json \
  fixtures/tipos_parametro.json fixtures/etapa.json \
  fixtures/punto_muestreo.json fixtures/parametros.json \
  fixtures/normas.json fixtures/limite_parametro.json \
  fixtures/frecuencias_monitoreo.json fixtures/horarios_monitoreo.json \
  fixtures/parametro_punto_muestreo.json fixtures/tipos_actividad.json
docker compose exec web python manage.py createsuperuser
```

Prueba: `https://api-yakuwise.mymotcap.app/admin/` debe abrir el admin con estilos.

## 5. Frontend en Cloudflare Workers

Cloudflare publica la app como un Worker de archivos estáticos. La configuración
está en `wrangler.jsonc`, en la rama `deploy` del frontend.

1. **Workers & Pages → Create application → From Git repository → Connect GitHub**
   y elige el fork `YesseniaEliH/Frontend_Yakuwise`.
2. Configuración:
   - Project name: `frontend-yakuwise` (igual que `name` en `wrangler.jsonc`)
   - Build command: `npm run build`
   - Deploy command: `npx wrangler deploy`
   - Rama de producción: `deploy`
3. En el Worker, **Settings → Domains & Routes → Add → Custom domain** →
   `yakuwise.mymotcap.app`. Cloudflare crea el DNS solo.

Cada push a `deploy` del fork vuelve a publicar el frontend.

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
# agrega esta línea (a las 08:00 UTC = 3:00 de Lima, guarda 14 días):
0 8 * * * cd ~/yakuwise_backend && docker compose exec -T db sh -c 'pg_dump --clean --if-exists -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > ~/respaldos/yakuwise_$(date +\%F).sql.gz && find ~/respaldos -mtime +14 -delete
```

Restaurar un respaldo (**reemplaza** los datos actuales de la base):

```bash
gunzip -c ~/respaldos/yakuwise_AAAA-MM-DD.sql.gz | docker compose exec -T db sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" "$POSTGRES_DB"'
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
- [ ] Avisos de anormalidades por correo con enlace a `yakuwise.mymotcap.app`
- [ ] Recargar el navegador en una ruta interna del frontend
