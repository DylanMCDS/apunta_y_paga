using System;
using System.Collections.Generic;
using System.Globalization;
using System.Net;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;

namespace ApuntaYPaga.Ar
{
    public sealed class StaffAnchorSession
    {
        private const string LoginPath = "/auth/personal/login";
        private const string AnchorsPath = "/negocio/anclas";
        private readonly HttpClient httpClient;
        private readonly Uri anchorsUri;
        private Cookie staffCookie;

        public StaffAnchorSession(HttpClient httpClient)
        {
            this.httpClient = httpClient ?? throw new ArgumentNullException(nameof(httpClient));
            anchorsUri = new Uri(httpClient.BaseAddress, AnchorsPath);
        }

        public async Task<bool> LoginAsync(
            string phone, string pin, CancellationToken cancellationToken = default)
        {
            staffCookie = null;
            using var request = AnchorClient.CreatePost(LoginPath, new Dictionary<string, string>
            {
                ["telefono"] = phone,
                ["pin"] = pin,
            });
            using var response = await httpClient.SendAsync(request, cancellationToken).ConfigureAwait(false);
            if (!response.IsSuccessStatusCode || !response.Headers.TryGetValues("Set-Cookie", out var cookies))
                return false;

            var jar = new CookieContainer();
            var loginUri = new Uri(httpClient.BaseAddress, LoginPath);
            foreach (var cookie in cookies)
                jar.SetCookies(loginUri, cookie);

            staffCookie = jar.GetCookies(anchorsUri)["apy_staff"];
            return staffCookie != null && !string.IsNullOrEmpty(staffCookie.Value);
        }

        public async Task PostAsync(
            HostedAnchor anchor, DateTimeOffset expiresAt, CancellationToken cancellationToken = default)
        {
            if (staffCookie == null || staffCookie.Expired || string.IsNullOrEmpty(staffCookie.Value))
                throw new InvalidOperationException("A staff session is required.");

            using var request = AnchorClient.CreatePost(AnchorsPath, new Dictionary<string, string>
            {
                ["lugar_id"] = anchor.LugarId,
                ["cloud_anchor_id"] = anchor.AnchorId,
                ["expira_en"] = expiresAt.UtcDateTime.ToString("O", CultureInfo.InvariantCulture),
            });
            request.Headers.TryAddWithoutValidation("Cookie", staffCookie.ToString());
            using var response = await httpClient.SendAsync(request, cancellationToken).ConfigureAwait(false);
            if (response.StatusCode == HttpStatusCode.Unauthorized || response.StatusCode == HttpStatusCode.Forbidden)
            {
                staffCookie = null;
                throw new InvalidOperationException("The staff session was rejected.");
            }
            response.EnsureSuccessStatusCode();
        }
    }
}
