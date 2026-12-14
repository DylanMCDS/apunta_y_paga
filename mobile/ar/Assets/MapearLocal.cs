using System;
using System.Collections;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using ApuntaYPaga.Ar;
using Google.XR.ARCoreExtensions;
using Unity.XR.CoreUtils;
using UnityEngine;
using UnityEngine.SpatialTracking;
using UnityEngine.XR.ARFoundation;
using UnityEngine.XR.ARSubsystems;

public sealed class MapearLocal : MonoBehaviour
{
    private readonly List<ARRaycastHit> hits = new();
    private readonly CancellationTokenSource lifetime = new();
    private HttpClient http;
    private StaffAnchorSession staff;
    private ARRaycastManager raycasts;
    private ARAnchorManager anchors;
    private ARPlaneManager planes;
    private ARCoreExtensionsConfig cloudConfig;
    private HostCloudAnchorPromise hosting;
    private HostedAnchor pending;
    private DateTimeOffset pendingExpiry;
    private string backend = "";
    private string phone = "";
    private string pin = "";
    private string lugarId = "";
    private string status = "Inicia sesión con tu cuenta de personal.";
    private bool signedIn;
    private bool busy;
    private bool pickingTable;
    private Rect panel;

    private void StartAr()
    {
        if (raycasts != null)
            return;

        var session = new GameObject("Sesión AR").AddComponent<ARSession>();
        session.transform.SetParent(transform);
        session.gameObject.AddComponent<ARInputManager>();

        var rig = new GameObject("Origen XR");
        rig.SetActive(false);
        rig.transform.SetParent(transform);
        var origin = rig.AddComponent<XROrigin>();
        var cameraOffset = new GameObject("Camera Offset");
        cameraOffset.transform.SetParent(rig.transform, false);
        origin.CameraFloorOffsetObject = cameraOffset;
        origin.RequestedTrackingOriginMode = XROrigin.TrackingOriginMode.Device;
        origin.CameraYOffset = 0;
        var arCamera = new GameObject("Cámara AR") { tag = "MainCamera" };
        arCamera.transform.SetParent(cameraOffset.transform, false);
        origin.Camera = arCamera.AddComponent<Camera>();
        origin.Camera.clearFlags = CameraClearFlags.SolidColor;
        origin.Camera.backgroundColor = Color.black;
        var cameraManager = arCamera.AddComponent<ARCameraManager>();
        arCamera.AddComponent<ARCameraBackground>();
        var poseDriver = arCamera.AddComponent<TrackedPoseDriver>();
        poseDriver.SetPoseSource(TrackedPoseDriver.DeviceType.GenericXRDevice,
            TrackedPoseDriver.TrackedPose.Center);
        planes = rig.AddComponent<ARPlaneManager>();
        planes.requestedDetectionMode = PlaneDetectionMode.Horizontal;
        raycasts = rig.AddComponent<ARRaycastManager>();
        anchors = rig.AddComponent<ARAnchorManager>();
        rig.SetActive(true);

        cloudConfig = ScriptableObject.CreateInstance<ARCoreExtensionsConfig>();
        cloudConfig.CloudAnchorMode = CloudAnchorMode.Enabled;
        var cloud = new GameObject("ARCore Extensions");
        cloud.SetActive(false);
        cloud.transform.SetParent(transform);
        var extensions = cloud.AddComponent<ARCoreExtensions>();
        extensions.Session = session;
        extensions.Origin = origin;
        extensions.CameraManager = cameraManager;
        extensions.ARCoreExtensionsConfig = cloudConfig;
        cloud.SetActive(true);
    }

    private void OnGUI()
    {
        var safe = Screen.safeArea;
        var scale = Mathf.Min(safe.width / 360f, safe.height / 420f);
        GUI.matrix = Matrix4x4.TRS(new Vector3(safe.x, Screen.height - safe.yMax, 0),
            Quaternion.identity, new Vector3(scale, scale, 1));
        GUILayout.BeginArea(new Rect(12, 12, 336, 380));
        GUILayout.BeginVertical(GUI.skin.box);
        GUILayout.Label(signedIn ? "Mapear local" : "Acceso de personal");
        if (!signedIn)
        {
            GUI.enabled = !busy && pending == null;
            GUILayout.Label("URL del backend (HTTPS)");
            backend = GUILayout.TextField(backend);
            GUI.enabled = !busy;
            GUILayout.Label("Teléfono");
            phone = GUILayout.TextField(phone);
            GUILayout.Label("PIN");
            pin = GUILayout.PasswordField(pin, '*');
            if (GUILayout.Button("Iniciar sesión", GUILayout.Height(36)))
                SignIn();
        }
        else
        {
            GUI.enabled = !busy && !pickingTable && pending == null;
            GUILayout.Label("ID del lugar");
            lugarId = GUILayout.TextField(lugarId);
            if (GUILayout.Button("Mapear mesa", GUILayout.Height(36)))
                BeginPickingTable();
            GUI.enabled = !busy;
            if (pickingTable && GUILayout.Button("Cancelar selección", GUILayout.Height(36)))
                pickingTable = false;
            if (pending != null && GUILayout.Button("Reintentar registro", GUILayout.Height(36)))
                RegisterAnchor();
        }
        GUI.enabled = true;
        GUILayout.Label(status);
        GUILayout.EndVertical();
        if (Event.current.type == EventType.Repaint)
        {
            var layout = GUILayoutUtility.GetLastRect();
            panel = new Rect(safe.x + 12 * scale, safe.yMax - (12 + layout.height) * scale,
                336 * scale, layout.height * scale);
        }
        GUILayout.EndArea();
    }

    private async void SignIn()
    {
        if (!Uri.TryCreate(backend.Trim(), UriKind.Absolute, out var address) ||
            address.Scheme != Uri.UriSchemeHttps || address.UserInfo.Length != 0 ||
            string.IsNullOrWhiteSpace(phone) || string.IsNullOrWhiteSpace(pin))
        {
            status = "Ingresa la URL HTTPS, tu teléfono y tu PIN.";
            return;
        }

        busy = true;
        status = "Iniciando sesión…";
        try
        {
            http?.Dispose();
            http = new HttpClient(new HttpClientHandler { UseCookies = false, AllowAutoRedirect = false })
                { BaseAddress = address, Timeout = TimeSpan.FromSeconds(20) };
            staff = new StaffAnchorSession(http);
            var login = staff.LoginAsync(phone.Trim(), pin, lifetime.Token);
            pin = "";
            signedIn = await login;
            if (!signedIn)
            {
                status = "No se pudo iniciar sesión. Revisa tus datos.";
                return;
            }
            status = pending == null ? "Ingresa el ID del lugar." : "Reintenta el registro del ancla alojada.";
            StartAr();
        }
        catch (Exception)
        {
            signedIn = false;
            status = "No se pudo iniciar sesión. Revisa la conexión y vuelve a intentar.";
        }
        finally
        {
            busy = false;
        }
    }

    private void BeginPickingTable()
    {
        if (string.IsNullOrWhiteSpace(lugarId))
            status = "Ingresa el ID del lugar.";
        else if (ARSession.state != ARSessionState.SessionTracking)
            status = "La cámara AR aún no está lista.";
        else
        {
            pickingTable = true;
            status = "Mueve la cámara alrededor de la mesa y toca su superficie.";
        }
    }

    private void Update()
    {
        if (!pickingTable || Input.touchCount != 1)
            return;

        var touch = Input.GetTouch(0);
        if (touch.phase != TouchPhase.Began || panel.Contains(touch.position))
            return;

        if (raycasts.Raycast(touch.position, hits, TrackableType.PlaneWithinPolygon))
        {
            foreach (var hit in hits)
            {
                var plane = planes.GetPlane(hit.trackableId);
                if (plane != null && plane.alignment == PlaneAlignment.HorizontalUp)
                {
                    StartCoroutine(HostAnchor(hit.pose, lugarId.Trim()));
                    return;
                }
            }
        }
        status = "Aún no se detecta esa superficie. Mueve la cámara e inténtalo de nuevo.";
    }

    private IEnumerator HostAnchor(Pose pose, string lugar)
    {
        pickingTable = false;
        busy = true;
        status = "Alojando el ancla…";
        var marker = new GameObject("Ancla local");
        marker.transform.SetPositionAndRotation(pose.position, pose.rotation);
        var localAnchor = marker.AddComponent<ARAnchor>();
        var deadline = Time.realtimeSinceStartup + 8;
        while (localAnchor.trackingState != TrackingState.Tracking && Time.realtimeSinceStartup < deadline)
            yield return null;

        if (localAnchor.trackingState == TrackingState.Tracking)
        {
            var ttl = HostedAnchor.GetHostingTtlDays(1, usesApiKey: true);
            var expiry = DateTimeOffset.UtcNow.AddDays(ttl);
            hosting = anchors.HostCloudAnchorAsync(localAnchor, ttl);
            yield return hosting;
            var result = hosting.Result;
            hosting = null;
            if (result.CloudAnchorState == CloudAnchorState.Success &&
                !string.IsNullOrWhiteSpace(result.CloudAnchorId))
            {
                pending = new HostedAnchor(result.CloudAnchorId, lugar);
                pendingExpiry = expiry;
            }
        }
        Destroy(marker);

        if (pending != null)
            RegisterAnchor();
        else
        {
            busy = false;
            status = "No se pudo alojar el ancla. Escanea la mesa de nuevo y vuelve a intentar.";
        }
    }

    private async void RegisterAnchor()
    {
        busy = true;
        status = "Registrando el ancla…";
        try
        {
            await staff.PostAsync(pending, pendingExpiry, lifetime.Token);
            pending = null;
            status = "Ancla registrada.";
        }
        catch (InvalidOperationException)
        {
            signedIn = false;
            status = "Tu sesión venció. Inicia sesión para reintentar el registro.";
        }
        catch (Exception)
        {
            status = "El ancla está alojada. Reintenta registrarla cuando haya conexión.";
        }
        finally
        {
            busy = false;
        }
    }

    private void OnDestroy()
    {
        hosting?.Cancel();
        if (cloudConfig != null)
            Destroy(cloudConfig);
        lifetime.Cancel();
        http?.Dispose();
        lifetime.Dispose();
    }
}
