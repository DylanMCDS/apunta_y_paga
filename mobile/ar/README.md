# Mapear local

Abre `mobile/ar` en la versión de Unity indicada en `ProjectSettings/ProjectVersion.txt`. Instala el módulo de compilación de tu plataforma en Unity Hub. Para Android, incluye SDK, NDK y OpenJDK. Para iOS, usa macOS con Xcode y CocoaPods.

1. Habilita ARCore API en el proyecto de Google Cloud. Inicia Unity desde un entorno que ya tenga `ARCORE_API_KEY` para la plataforma de destino.
2. Ejecuta **Apunta y Paga → Configurar Mapear local**. Esto configura ARCore para Android, ARKit y el soporte de ARCore Extensions para iOS, y activa Cloud Anchors. Cambia a Android o iOS en **Build Settings** y espera a que Unity termine de importar y compilar.
3. Ejecuta **Apunta y Paga → Compilar Mapear local**. La salida queda en `Builds/MapearLocal.apk` o `Builds/iOS`. Para iOS, abre el workspace generado en Xcode y configura la firma para instalarlo en un dispositivo.
4. En un dispositivo compatible, abre la app, ingresa la URL HTTPS del backend e inicia sesión con una cuenta de personal. Escribe el ID del lugar, elige **Mapear mesa**, mueve la cámara para que detecte la superficie horizontal y toca la mesa. Si falla el registro después de alojar el ancla, **Reintentar registro** usa el mismo ID alojado y su vencimiento mientras la app sigue abierta.

La compilación lee la clave desde el entorno e incluye la credencial en el paquete móvil para que el SDK se autentique. Los archivos generados que pueden contenerla se excluyen de Git. Restringe la clave a ARCore API y a la aplicación correspondiente.

Las compilaciones con API key alojan anclas por un día. Para alojar anclas de 2 a 365 días, Google requiere autorización sin clave en Android o un token de corta duración en iOS. Ese cambio requiere configurar la autorización del proyecto y usar el TTL correspondiente en el flujo móvil. [Autorización de ARCore](https://developers.google.com/ar/develop/authorization)

Las pruebas .NET cubren el cliente HTTP y el modelo de anclas sin Unity. El alta real requiere que el backend sirva `POST /negocio/anclas` (APY-069).
