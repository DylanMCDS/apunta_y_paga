using System.Net;
using System.Text.Json;
using Xunit;

namespace ApuntaYPaga.Ar.Tests;

public sealed class StaffAnchorSessionTests
{
    [Fact]
    public async Task staff_session_logs_in_and_posts_anchor_with_the_backend_cookie()
    {
        var backend = new StaffBackend();
        using var http = new HttpClient(backend) { BaseAddress = new Uri("https://example.test/") };
        var session = new StaffAnchorSession(http);
        var expiry = new DateTimeOffset(2026, 12, 15, 0, 0, 0, TimeSpan.Zero);

        Assert.True(await session.LoginAsync("staff-test", "test-pin"));
        await session.PostAsync(new HostedAnchor("cloud-anchor", "mesa-12"), expiry);

        Assert.Equal(new[] { "/auth/personal/login", "/negocio/anclas" }, backend.Paths);
        Assert.Equal("staff-test", backend.LoginBody.GetProperty("telefono").GetString());
        Assert.Equal("test-pin", backend.LoginBody.GetProperty("pin").GetString());
        Assert.Equal("apy_staff=local-test-session", backend.AnchorCookie);
        Assert.Equal("cloud-anchor", backend.AnchorBody.GetProperty("cloud_anchor_id").GetString());
        Assert.Equal("mesa-12", backend.AnchorBody.GetProperty("lugar_id").GetString());
        Assert.Equal(expiry, backend.AnchorBody.GetProperty("expira_en").GetDateTimeOffset());
    }

    [Fact]
    public async Task staff_session_refuses_to_post_without_a_staff_cookie()
    {
        var backend = new StaffBackend { IssuesCookie = false };
        using var http = new HttpClient(backend) { BaseAddress = new Uri("https://example.test/") };
        var session = new StaffAnchorSession(http);

        Assert.False(await session.LoginAsync("staff-test", "test-pin"));
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            session.PostAsync(new HostedAnchor("cloud-anchor", "mesa-12"), DateTimeOffset.UtcNow));
        Assert.Equal(new[] { "/auth/personal/login" }, backend.Paths);
    }

    private sealed class StaffBackend : HttpMessageHandler
    {
        public List<string> Paths { get; } = new();
        public bool IssuesCookie { get; init; } = true;
        public JsonElement LoginBody { get; private set; }
        public JsonElement AnchorBody { get; private set; }
        public string AnchorCookie { get; private set; }

        protected override async Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request, CancellationToken cancellationToken)
        {
            var path = request.RequestUri.AbsolutePath;
            Paths.Add(path);
            using var body = JsonDocument.Parse(await request.Content.ReadAsStringAsync(cancellationToken));
            if (path == "/auth/personal/login")
            {
                LoginBody = body.RootElement.Clone();
                var response = new HttpResponseMessage(HttpStatusCode.OK);
                if (IssuesCookie)
                    response.Headers.Add("Set-Cookie", "apy_staff=local-test-session; Path=/; Secure; HttpOnly");
                return response;
            }

            AnchorBody = body.RootElement.Clone();
            AnchorCookie = request.Headers.GetValues("Cookie").Single();
            return new HttpResponseMessage(HttpStatusCode.Created);
        }
    }
}
