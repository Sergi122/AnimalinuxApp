# Publicar AnimaLinux (notas del mantenedor)

## Subir a GitHub

```bash
# 1. Inicializar repositorio (primera vez)
cd AnimalinuxApp
git init
git remote add origin https://github.com/Sergi122/AnimalinuxApp.git

# 2. Commit y push
git add .
git commit -m "descripción del cambio"
git push -u origin main

# 3. Cambios posteriores
git add .
git commit -m "descripción"
git push
```

### Crear release con tag de versión

```bash
git tag v0.2.0
git push origin v0.2.0
```

---

## Publicar en AUR

### Requisitos previos

```bash
# Instalar herramientas AUR
sudo pacman -S base-devel

# Generar clave SSH para AUR (si no tienes)
ssh-keygen -t ed25519 -C "tu@email.com"
# Sube la clave pública en: https://aur.archlinux.org/account/
```

### Subir el paquete

```bash
# 1. Clonar tu repositorio AUR (primera vez)
git clone ssh://aur@aur.archlinux.org/animalinux.git aur-animalinux
cd aur-animalinux

# 2. Copia el PKGBUILD del proyecto
cp ../AnimalinuxApp/PKGBUILD .

# 3. Edita PKGBUILD: pon tu nombre, email y URL de GitHub correcta
#    Calcula el sha256sum cuando tengas el release en GitHub:
#    curl -L https://github.com/Sergi122/AnimalinuxApp/archive/v0.2.0.tar.gz | sha256sum

# 4. Genera el .SRCINFO (obligatorio para AUR)
makepkg --printsrcinfo > .SRCINFO

# 5. Prueba que compila correctamente
makepkg -si

# 6. Sube a AUR
git add PKGBUILD .SRCINFO
git commit -m "Initial release v0.2.0"
git push
```

### Actualizar el paquete en AUR

```bash
cd aur-animalinux
# Edita PKGBUILD: actualiza pkgver y pkgrel
# Recalcula sha256sum con la nueva URL del tarball
makepkg --printsrcinfo > .SRCINFO
makepkg -si   # prueba local
git add PKGBUILD .SRCINFO
git commit -m "Update to v0.X.Y"
git push
```
