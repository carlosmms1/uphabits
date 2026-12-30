#!/bin/bash
# Runs inside the container: /src is the project (read-only), /out the result.
set -euo pipefail
ID=io.github.carlosmms1.uphabits
VERSION=$(cd /src && python3 -c 'import uphabits; print(uphabits.__version__)')
A=/tmp/AppDir; L=usr/lib/x86_64-linux-gnu
mkdir -p $A/usr/{bin,lib/python3,share/uphabits,share/glib-2.0/schemas,share/icons/hicolor/scalable/apps,share/applications} \
         $A/$L/{gio/modules,girepository-1.0,gdk-pixbuf}
cp /usr/bin/python3.12 $A/usr/bin/python3
cp -r /usr/lib/python3.12 $A/usr/lib/
rm -rf $A/usr/lib/python3.12/{test,idlelib,tkinter,lib2to3,ensurepip,pydoc_data,config-3.12-x86_64-linux-gnu,EXTERNALLY-MANAGED}
mkdir -p $A/usr/lib/python3/dist-packages && cp -r /usr/lib/python3/dist-packages/gi $A/usr/lib/python3/dist-packages/
cp -r /src/uphabits $A/usr/share/uphabits/
find $A -name __pycache__ -type d -prune -exec rm -r {} +
cp /$L/girepository-1.0/*.typelib $A/$L/girepository-1.0/
cp /usr/lib/girepository-1.0/*.typelib $A/$L/girepository-1.0/ 2>/dev/null || true
cp /$L/gdk-pixbuf-2.0/2.10.0/loaders/libpixbufloader-svg.so $A/$L/gdk-pixbuf/
/$L/gdk-pixbuf-2.0/gdk-pixbuf-query-loaders /$L/gdk-pixbuf-2.0/2.10.0/loaders/libpixbufloader-svg.so \
  | sed "s|/usr/lib/x86_64-linux-gnu/gdk-pixbuf-2.0/2.10.0/loaders|@LIB@/gdk-pixbuf|" > $A/$L/gdk-pixbuf-loaders.cache
cp /usr/share/glib-2.0/schemas/*.xml $A/usr/share/glib-2.0/schemas/ && glib-compile-schemas $A/usr/share/glib-2.0/schemas
mkdir -p $A/usr/share/icons/Adwaita && cp -r /usr/share/icons/Adwaita/{index.theme,symbolic} $A/usr/share/icons/Adwaita/

# Libraries: everything we need except glibc and whatever the host's graphics
# driver also loads, because a bundled older copy would break the driver.
SKIP='^(ld-linux.*|lib(c|m|dl|rt|pthread|resolv|util|nsl)\.so.*|lib(GL|EGL|GLX|GLdispatch|OpenGL|gbm|drm|glapi)\.so.*|libwayland-(client|egl|server)\.so.*|lib(X11|xcb|X11-xcb)\.so.*|lib(stdc\+\+|gcc_s|z|expat)\.so.*)$'
{ find $A -name '*.so*' -type f; echo /usr/bin/python3.12; echo /$L/libgtk-4.so.1; echo /$L/libadwaita-1.so.0; echo /$L/libgirepository-1.0.so.1; } \
  | { xargs -n1 ldd 2>/dev/null || true; } | awk '$3 ~ /^\// {print $3}' > /tmp/libs
echo /$L/libgtk-4.so.1 >> /tmp/libs; echo /$L/libadwaita-1.so.0 >> /tmp/libs
sort -u /tmp/libs | while read -r f; do
  n=$(basename "$f"); [[ $n =~ $SKIP ]] || cp -Ln "$f" $A/$L/
done
find $A/$L -maxdepth 1 -name '*.so*' -exec strip --strip-unneeded {} + 2>/dev/null || true

install -m755 /src/packaging/AppRun $A/AppRun
cp /src/data/$ID.desktop $A/; cp /src/data/$ID.desktop $A/usr/share/applications/
cp /src/uphabits/assets/$ID.svg $A/; cp /src/uphabits/assets/$ID.svg $A/usr/share/icons/hicolor/scalable/apps/; ln -s $ID.svg $A/.DirIcon
desktop-file-validate $A/$ID.desktop
OUT=/out/uphabits-$VERSION-x86_64.AppImage
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 /opt/appimagetool --no-appstream --runtime-file /opt/runtime $A "$OUT"
cd /out && sha256sum "$(basename "$OUT")" > "$(basename "$OUT").sha256"
