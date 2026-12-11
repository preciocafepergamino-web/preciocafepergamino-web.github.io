# Precio del Café Pergamino en Colombia

Calculadora del pago del café pergamino seco según el factor de rendimiento, con el boletín diario de la Federación Nacional de Cafeteros.

Autor: Deivid Lorenzo Bolaños Muñoz · Ingeniero Agroindustrial · Universidad del Cauca

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `index.html` | La página |
| `data.json` | Precios del día (se actualiza solo) |
| `scripts/actualizar.py` | Lee el PDF de la Federación y actualiza `data.json` |
| `.github/workflows/actualizar.yml` | Corre la actualización de lunes a viernes, 3:17 p. m. y 5:17 p. m. |
| `manifest.webmanifest`, `sw.js`, `icon-192.png`, `icon-512.png` | Permiten instalar la página como app |

## Guía para publicarla

### 1. Crear la cuenta
Entre a **github.com** y cree una cuenta gratuita (Sign up).

### 2. Crear el repositorio
Botón **New** (o el + de arriba → New repository):
- Repository name: `precio-cafe`
- Marque **Public**
- **Create repository**

### 3. Subir los archivos
En el repositorio nuevo, toque **uploading an existing file**. Arrastre todos los archivos de la carpeta descomprimida: `index.html`, `data.json`, `manifest.webmanifest`, `sw.js`, `icon-192.png`, `icon-512.png`, `README.md` y la carpeta `scripts`. Luego **Commit changes**.

### 4. Crear la actualización automática
La carpeta `.github` a veces no se sube arrastrando, así que se crea a mano:
1. **Add file → Create new file**
2. En el nombre escriba exactamente: `.github/workflows/actualizar.yml`
3. Copie y pegue todo el contenido del archivo `actualizar.yml` que viene en la carpeta `.github/workflows`.
4. **Commit changes**

### 5. Activar la página
**Settings → Pages**:
- Source: **Deploy from a branch**
- Branch: **main** y carpeta **/ (root)** → **Save**

En 1 o 2 minutos la página queda en: `https://SU-USUARIO.github.io/precio-cafe/`

### 6. Dar permiso a la actualización
**Settings → Actions → General → Workflow permissions** → marque **Read and write permissions** → **Save**.

### 7. Probar la actualización
Pestaña **Actions** → **Actualizar precio del café** → **Run workflow**. Si sale en verde, quedó funcionando. Si sale en rojo, GitHub le avisa por correo; mande el error a Claude para revisarlo.

## Dominio propio (opcional, después)
1. Compre el dominio (por ejemplo, `preciocafepergamino.com.co`).
2. En la página donde lo compró, entre a la configuración DNS y cree:
   - Cuatro registros **A** para `@` con: `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`
   - Un registro **CNAME** para `www` con: `SU-USUARIO.github.io`
3. En GitHub: **Settings → Pages → Custom domain**, escriba el dominio, **Save**, y cuando lo permita marque **Enforce HTTPS**.

## Actualizar a mano (si algún día falla)
Abra `data.json` en GitHub, toque el lápiz, cambie la fecha y los precios del boletín, y **Commit changes**.
