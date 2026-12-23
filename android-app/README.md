# GoFlex Depósito — App Android (MVP)

App de recepción para el depósito: escanea el QR de Mercado Libre con CameraX +
ML Kit y registra el ingreso contra `POST /api/v1/receptions/scan`.

## Requisitos

- JDK 17+ (probado con el JBR de Android Studio, JDK 25)
- Android SDK con `compileSdk 37`
- Dispositivo o emulador con Android 8.0+ (API 26)

`local.properties` apunta al SDK y está ignorado por Git.

## Configurar la URL y el token

Al abrir la app por primera vez pide:

- **URL de la API**: por defecto `http://192.168.0.96:8000/` (se puede cambiar).
- **Token de acceso**: en local, el token simple `1234`.

El backend acepta ese token solo si arranca con `GOFLEX_DEV_ACCESS_TOKEN=1234`
y `GOFLEX_ENV=local` (o `dev`); en staging y produccion se ignora y se exige
JWT. El token se guarda cifrado con `EncryptedSharedPreferences` (Android
Keystore) y nunca se incluye en el repositorio. El login real llega con SPEC-006.

Para el backend local, levantalo escuchando en la LAN:

```powershell
cd /d E:\GoflexApp
set GOFLEX_JWT_SECRET=dev-secret-cambiar-123456
set GOFLEX_DATABASE_URL=sqlite+aiosqlite:///./backend/goflex.db
set GOFLEX_DEV_ACCESS_TOKEN=1234
backend\.venv\Scripts\uvicorn.exe app.main:create_app --factory --host 0.0.0.0 --port 8000
```

El teléfono y la PC deben estar en la misma red Wi-Fi. El build `debug` permite
HTTP; el build `release` exige HTTPS.

## Compilar e instalar

```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
cd E:\GoflexApp\android-app
.\gradlew.bat :app:assembleDebug
adb install -r app\build\outputs\apk\debug\app-debug.apk
```

## Pruebas

```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
cd E:\GoflexApp\android-app
.\gradlew.bat :app:testDebugUnitTest
```

Cubren el parser de QR (`QrParserTest`), que replica la semántica del panel web.

## Alcance MVP (SPEC-001)

- T-018: escaneo de QR y envío de `id`, `sender_id`, `hash_code`, `security_digit`.
- T-019: confirmación de reingreso duplicado.
- T-020: confirmación con código y cliente, incluido el paquete externo.

Fuera de alcance: login, ruteo, PoD y sincronización offline (SPEC-002+).
