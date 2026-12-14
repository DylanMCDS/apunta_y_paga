using System;
using System.Collections.Generic;
using System.IO;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Runtime.Serialization.Json;
using System.Threading;
using System.Threading.Tasks;

namespace ApuntaYPaga.Ar
{
    public sealed class AnchorClient
    {
        private readonly HttpClient httpClient;

        public AnchorClient(HttpClient httpClient)
        {
            this.httpClient = httpClient ?? throw new ArgumentNullException(nameof(httpClient));
        }

        public async Task PostHostedAnchorAsync(
            HostedAnchor anchor, string staffToken, CancellationToken cancellationToken = default)
        {
            if (anchor == null)
                throw new ArgumentNullException(nameof(anchor));
            if (string.IsNullOrWhiteSpace(staffToken))
                throw new ArgumentException("A staff session is required.", nameof(staffToken));

            var payload = new Dictionary<string, string>
            {
                ["anchor_id"] = anchor.AnchorId,
                ["lugar_id"] = anchor.LugarId,
            };
            using var request = CreatePost("/negocio/anclas", payload);
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", staffToken);

            using var response = await httpClient.SendAsync(request, cancellationToken).ConfigureAwait(false);
            response.EnsureSuccessStatusCode();
        }

        internal static HttpRequestMessage CreatePost(string path, Dictionary<string, string> payload)
        {
            var serializer = new DataContractJsonSerializer(
                typeof(Dictionary<string, string>),
                new DataContractJsonSerializerSettings { UseSimpleDictionaryFormat = true });
            using var body = new MemoryStream();
            serializer.WriteObject(body, payload);
            var request = new HttpRequestMessage(HttpMethod.Post, path)
            {
                Content = new ByteArrayContent(body.ToArray()),
            };
            request.Content.Headers.ContentType = new MediaTypeHeaderValue("application/json");
            return request;
        }
    }
}
