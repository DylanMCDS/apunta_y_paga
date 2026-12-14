using System.Net;
using System.Text.Json;
using ApuntaYPaga.Ar;
using Xunit;

namespace ApuntaYPaga.Ar.Tests;

public sealed class HostedAnchorTests
{
    [Fact]
    public async Task anchor_client_posts_hosted_anchor()
    {
        var backend = new RecordingBackend();
        using var httpClient = new HttpClient(backend) { BaseAddress = new Uri("https://example.test/") };
        var client = new AnchorClient(httpClient);

        await client.PostHostedAnchorAsync(new HostedAnchor("cloud-anchor", "mesa-12"), "staff-test-token");

        Assert.Equal(HttpMethod.Post, backend.Method);
        Assert.Equal("/negocio/anclas", backend.Path);
        Assert.Equal("Bearer staff-test-token", backend.Authorization);
        Assert.Equal("application/json", backend.MediaType);
        using var body = JsonDocument.Parse(backend.Body);
        Assert.Equal("cloud-anchor", body.RootElement.GetProperty("anchor_id").GetString());
        Assert.Equal("mesa-12", body.RootElement.GetProperty("lugar_id").GetString());
    }

    [Fact]
    public void mapping_links_anchor_to_lugar()
    {
        var anchor = new HostedAnchor("cloud-anchor", "mesa-12");

        Assert.Equal("cloud-anchor", anchor.AnchorId);
        Assert.Equal("mesa-12", anchor.LugarId);
    }

    [Theory]
    [InlineData(-5, 1)]
    [InlineData(1, 1)]
    [InlineData(60, 60)]
    [InlineData(365, 365)]
    [InlineData(366, 365)]
    public void ttl_is_clamped_to_1_365_days(int requestedDays, int expectedDays)
    {
        Assert.Equal(expectedDays, HostedAnchor.ClampTtlDays(requestedDays));
    }

    [Theory]
    [InlineData(30, true, 1)]
    [InlineData(30, false, 30)]
    [InlineData(400, false, 365)]
    public void hosting_ttl_respects_arcore_authorization(int requestedDays, bool usesApiKey, int expectedDays)
    {
        Assert.Equal(expectedDays, HostedAnchor.GetHostingTtlDays(requestedDays, usesApiKey));
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    [InlineData(365)]
    public void api_key_hosting_ttl_is_one_day(int requestedDays)
    {
        Assert.Equal(1, HostedAnchor.GetHostingTtlDays(requestedDays, usesApiKey: true));
    }

    private sealed class RecordingBackend : HttpMessageHandler
    {
        public HttpMethod Method { get; private set; }
        public string Path { get; private set; }
        public string Authorization { get; private set; }
        public string MediaType { get; private set; }
        public string Body { get; private set; }

        protected override async Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Method = request.Method;
            Path = request.RequestUri.AbsolutePath;
            Authorization = request.Headers.Authorization?.ToString();
            MediaType = request.Content?.Headers.ContentType?.MediaType;
            Body = request.Content == null ? "" : await request.Content.ReadAsStringAsync(cancellationToken);
            return new HttpResponseMessage(HttpStatusCode.Created);
        }
    }
}
